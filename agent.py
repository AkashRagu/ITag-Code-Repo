"""
Site Selection Agent — Orchestrator

Architecture:
  1. Parse user constraints → SiteRequirements (Claude structured output)
  2. Fan out to 6 data tools in parallel (asyncio)
  3. Feed all results to Claude for synthesis + scoring
  4. Return ranked recommendations

Uses the Claude API manual agentic loop with tool_use.
Tool definitions tell Claude what tools are available; the orchestrator
executes them and feeds results back.
"""

from __future__ import annotations

import asyncio
import json
import os
from typing import Any

import anthropic
from dotenv import load_dotenv

from tools.constraint_parser import parse_constraints, parse_scoring_weights, SiteRequirements, ScoringWeights
from tools.industrial_land import fetch_industrial_land
from tools.ida_incentives import fetch_ida_incentives
from tools.labour_market import fetch_labour_market
from tools.logistics import fetch_logistics
from tools.epa_permits import fetch_epa_permits
from tools.energy_costs import fetch_energy_costs
from scoring import score_sites
from report import generate_report

load_dotenv()

# ── Tool definitions (sent to Claude so it knows what to call) ───────────────

TOOL_DEFINITIONS: list[dict] = [
    {
        "name": "fetch_industrial_land",
        "description": (
            "Fetch available industrial-zoned land parcels in the target counties. "
            "Returns site names, acreage, zoning, and source (IDA / Tailte Éireann)."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "counties": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "List of Irish county names to search",
                },
                "min_acres": {
                    "type": "number",
                    "description": "Minimum land area required in acres",
                },
            },
            "required": ["counties", "min_acres"],
        },
    },
    {
        "name": "fetch_ida_incentives",
        "description": (
            "Return IDA Ireland grant zone data for each county: "
            "aid rate %, tier classification, and available enterprise supports."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "counties": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "List of Irish county names",
                },
            },
            "required": ["counties"],
        },
    },
    {
        "name": "fetch_labour_market",
        "description": (
            "Pull CSO labour market data for shortlisted counties: "
            "total workforce, manufacturing pool size, unemployment rate, average wages."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "counties": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "List of Irish county names",
                },
                "workforce_needed": {
                    "type": "integer",
                    "description": "Number of employees required at full operation",
                },
            },
            "required": ["counties", "workforce_needed"],
        },
    },
    {
        "name": "fetch_logistics",
        "description": (
            "Analyse logistics infrastructure: motorway proximity, "
            "port distance and capacity, rail freight access. "
            "Returns a logistics score per county."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "counties": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "List of Irish county names",
                },
                "logistics_intensity": {
                    "type": "string",
                    "enum": ["low", "medium", "heavy"],
                    "description": "How critical are port/road links for this operation?",
                },
            },
            "required": ["counties", "logistics_intensity"],
        },
    },
    {
        "name": "fetch_epa_permits",
        "description": (
            "Check EPA environmental permit complexity for each county: "
            "existing licence congestion, Natura 2000 / SAC proximity, "
            "EIA requirement flag, estimated permit timeline."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "counties": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "List of Irish county names",
                },
                "manufacturing_type": {
                    "type": "string",
                    "description": "Type of manufacturing, e.g. 'heavy manufacturing'",
                },
            },
            "required": ["counties", "manufacturing_type"],
        },
    },
    {
        "name": "fetch_energy_costs",
        "description": (
            "Compare industrial electricity and gas costs across counties using "
            "SEAI quarterly data. Includes grid connection risk and renewable potential."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "counties": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "List of Irish county names",
                },
            },
            "required": ["counties"],
        },
    },
]

# ── Tool dispatcher ──────────────────────────────────────────────────────────

_TOOL_FN_MAP = {
    "fetch_industrial_land": fetch_industrial_land,
    "fetch_ida_incentives":  fetch_ida_incentives,
    "fetch_labour_market":   fetch_labour_market,
    "fetch_logistics":       fetch_logistics,
    "fetch_epa_permits":     fetch_epa_permits,
    "fetch_energy_costs":    fetch_energy_costs,
}


def _execute_tool(name: str, tool_input: dict) -> str:
    """Execute a tool by name and return its JSON result."""
    fn = _TOOL_FN_MAP.get(name)
    if fn is None:
        return json.dumps({"error": f"Unknown tool: {name}"})
    try:
        result = fn(**tool_input)
        return json.dumps(result, default=str)
    except Exception as exc:  # noqa: BLE001
        return json.dumps({"error": str(exc), "tool": name})


# ── Main agentic loop ────────────────────────────────────────────────────────

SYSTEM_PROMPT = """You are an expert industrial site selection agent for Ireland.

Your job:
1. You will be given structured site requirements (already parsed from the user's request).
2. You MUST call ALL six data tools in your first response — call them all at once
   (parallel tool use is allowed and preferred).
3. After receiving all tool results, synthesise the data and identify the top 3
   candidate sites/counties with clear justification.
4. Return your final answer as a JSON object with this structure:
   {
     "recommendations": [
       {
         "rank": 1,
         "county": "...",
         "site_name": "...",
         "composite_score": 85,
         "land_score": 90,
         "incentive_score": 88,
         "labour_score": 76,
         "logistics_score": 82,
         "epa_score": 91,
         "energy_score": 79,
         "key_strengths": ["...", "..."],
         "key_risks": ["...", "..."],
         "recommended_next_steps": ["...", "..."]
       }
     ],
     "summary": "One paragraph executive summary"
   }

Be precise — cite specific numbers from the tool results (acres, km, grant %, wage, etc.).
"""


def run_agent(user_input: str, verbose: bool = True) -> dict:
    """
    Run the full site selection agent.

    Steps:
      1. Parse constraints from user_input → SiteRequirements
      2. Feed requirements + tool definitions to Claude
      3. Execute tool calls as Claude requests them
      4. Return scored recommendations
    """
    client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])

    # Step 1: Parse constraints and scoring weights
    if verbose:
        print("\n[1/4] Parsing site requirements and scoring weights...")
    requirements: SiteRequirements = parse_constraints(user_input, client)
    scoring_weights: ScoringWeights = parse_scoring_weights(user_input, client)
    if verbose:
        print(f"      Requirements: {requirements.model_dump_json(indent=2)}")
        print(f"      Weights: {scoring_weights.model_dump_json(indent=2)}")

    # Step 2: Build initial message for the orchestrator
    requirements_summary = (
        f"Site Requirements:\n"
        f"  - Manufacturing type: {requirements.manufacturing_type}\n"
        f"  - Land needed: {requirements.land_area_acres} acres\n"
        f"  - Workforce: {requirements.workforce_size} employees\n"
        f"  - Logistics intensity: {requirements.logistics_intensity}\n"
        f"  - Counties of interest: {', '.join(requirements.counties_of_interest)}\n"
        f"  - Special requirements: {requirements.special_requirements or 'None'}\n"
        "\nPlease call all six data tools now to gather the information needed "
        "to recommend the top 3 sites."
    )

    messages: list[dict[str, Any]] = [
        {"role": "user", "content": requirements_summary}
    ]

    if verbose:
        print("\n[2/4] Running agentic data-gathering loop...")

    all_tool_results: dict[str, Any] = {}

    # Step 3: Agentic loop
    while True:
        response = client.messages.create(
            model="claude-opus-4-6",
            max_tokens=8192,
            thinking={"type": "adaptive"},
            system=SYSTEM_PROMPT,
            tools=TOOL_DEFINITIONS,
            messages=messages,
        )

        # Append assistant turn (preserves thinking + tool_use blocks)
        messages.append({"role": "assistant", "content": response.content})

        if response.stop_reason == "end_turn":
            # Claude is done — extract final JSON answer
            break

        if response.stop_reason != "tool_use":
            # Unexpected stop reason
            break

        # Execute all requested tool calls
        tool_results: list[dict] = []
        for block in response.content:
            if block.type != "tool_use":
                continue

            if verbose:
                print(f"      → Calling {block.name}({list(block.input.keys())})")

            result_json = _execute_tool(block.name, block.input)
            all_tool_results[block.name] = json.loads(result_json)

            tool_results.append({
                "type": "tool_result",
                "tool_use_id": block.id,
                "content": result_json,
            })

        messages.append({"role": "user", "content": tool_results})

    if verbose:
        print("\n[3/4] Synthesising recommendations...")

    # Extract the final JSON from the last assistant text block
    final_text = ""
    for block in response.content:
        if hasattr(block, "text"):
            final_text += block.text

    # Parse the JSON recommendations block
    try:
        # Claude wraps JSON in a code fence — strip it
        json_str = final_text
        if "```json" in json_str:
            json_str = json_str.split("```json")[1].split("```")[0].strip()
        elif "```" in json_str:
            json_str = json_str.split("```")[1].split("```")[0].strip()
        claude_output = json.loads(json_str)
    except (json.JSONDecodeError, IndexError):
        # Fall back: pass raw text to report generator
        claude_output = {"raw_text": final_text}

    # Step 4: Run scoring engine with raw tool data + Claude's synthesis + dynamic weights
    if verbose:
        print("\n[4/4] Scoring sites with dynamic weights...")
    scored = score_sites(requirements, all_tool_results, claude_output, weights=scoring_weights.to_dict())

    return {
        "requirements": requirements.model_dump(),
        "scoring_weights": scoring_weights.model_dump(),
        "tool_data": all_tool_results,
        "scored_recommendations": scored,
        "claude_synthesis": claude_output,
    }
