"""
Scoring Engine

Combines raw tool data into a single weighted composite score per county,
then merges with Claude's synthesis to produce final ranked recommendations.

Weights (sum to 100):
  land_availability   25%   — does the county have a matching site?
  ida_incentives      20%   — grant rate + supports
  labour_market       20%   — manufacturing pool vs need
  logistics           20%   — port/motorway proximity, adjusted for intensity
  epa_complexity      10%   — lower complexity = higher score
  energy_costs         5%   — lower cost + lower grid risk
"""

from __future__ import annotations

from tools.constraint_parser import SiteRequirements

WEIGHTS = {
    "land":      0.25,
    "incentive": 0.20,
    "labour":    0.20,
    "logistics": 0.20,
    "epa":       0.10,
    "energy":    0.05,
}


def _land_score(county: str, tool_data: dict, min_acres: float) -> float:
    land_data = tool_data.get("fetch_industrial_land", {})
    sites = [s for s in land_data.get("sites", []) if s.get("county") == county]
    if not sites:
        return 0.0
    best = max(s["available_acres"] for s in sites)
    # Score: having exactly what's needed = 70; 2x needed = 100
    ratio = best / max(min_acres, 1)
    return min(100.0, 70.0 * ratio)


def _incentive_score(county: str, tool_data: dict) -> float:
    incentive_data = tool_data.get("fetch_ida_incentives", {})
    for r in incentive_data.get("results", []):
        if r["county"] == county:
            rate = r.get("regional_aid_rate_pct", 0)
            bonus = 5 if r.get("ida_advance_factory_available") else 0
            return min(100.0, rate * 1.6 + bonus)  # 55% → 93, 45% → 77
    return 0.0


def _labour_score(county: str, tool_data: dict, workforce_needed: int) -> float:
    labour_data = tool_data.get("fetch_labour_market", {})
    for r in labour_data.get("results", []):
        if r["county"] == county:
            pool = r.get("manufacturing_workforce_pool", 0)
            ratio = pool / max(workforce_needed, 1)
            base = min(100.0, ratio * 50)  # 2x need = 100
            # Bonus for lower unemployment (larger latent pool)
            unemp = r.get("unemployment_rate_pct", 5)
            return min(100.0, base + unemp * 1.5)
    return 0.0


def _logistics_score_for(county: str, tool_data: dict) -> float:
    logistics_data = tool_data.get("fetch_logistics", {})
    for r in logistics_data.get("results", []):
        if r["county"] == county:
            return float(r.get("adjusted_score", 50))
    return 50.0


def _epa_score(county: str, tool_data: dict) -> float:
    epa_data = tool_data.get("fetch_epa_permits", {})
    for r in epa_data.get("results", []):
        if r["county"] == county:
            complexity = r.get("complexity_score", 50)
            return max(0.0, 100.0 - complexity)  # invert: lower complexity = higher score
    return 50.0


def _energy_score_for(county: str, tool_data: dict) -> float:
    energy_data = tool_data.get("fetch_energy_costs", {})
    for r in energy_data.get("results", []):
        if r["county"] == county:
            return float(r.get("energy_score", 50))
    return 50.0


def score_sites(
    requirements: SiteRequirements,
    tool_data: dict,
    claude_output: dict,
    weights: dict[str, float] | None = None,
) -> list[dict]:
    """
    Score each county and return a ranked list of recommendations.
    Merges programmatic scoring with Claude's qualitative synthesis.

    Args:
        requirements: Parsed site requirements
        tool_data: Raw data from all tools
        claude_output: Claude's synthesis and qualitative analysis
        weights: Optional dynamic weights dict. If None, uses default WEIGHTS.
    """
    if weights is None:
        weights = WEIGHTS

    counties = requirements.counties_of_interest
    scored: list[dict] = []

    for county in counties:
        land      = _land_score(county, tool_data, requirements.land_area_acres)
        incentive = _incentive_score(county, tool_data)
        labour    = _labour_score(county, tool_data, requirements.workforce_size)
        logistics = _logistics_score_for(county, tool_data)
        epa       = _epa_score(county, tool_data)
        energy    = _energy_score_for(county, tool_data)

        composite = (
            land      * weights["land"]
            + incentive * weights["incentive"]
            + labour    * weights["labour"]
            + logistics * weights["logistics"]
            + epa       * weights["epa"]
            + energy    * weights["energy"]
        )

        # Find best matching site name for this county
        land_data  = tool_data.get("fetch_industrial_land", {})
        sites      = [s for s in land_data.get("sites", []) if s.get("county") == county]
        site_name  = sites[0]["name"] if sites else f"{county} (site TBC)"
        site_acres = sites[0]["available_acres"] if sites else 0

        scored.append({
            "county":          county,
            "site_name":       site_name,
            "available_acres": site_acres,
            "composite_score": round(composite, 1),
            "breakdown": {
                "land_score":      round(land, 1),
                "incentive_score": round(incentive, 1),
                "labour_score":    round(labour, 1),
                "logistics_score": round(logistics, 1),
                "epa_score":       round(epa, 1),
                "energy_score":    round(energy, 1),
            },
        })

    # Sort by composite score descending
    scored.sort(key=lambda x: x["composite_score"], reverse=True)

    # Attach rank
    for i, s in enumerate(scored):
        s["rank"] = i + 1

    # Merge in Claude's qualitative strengths/risks/next-steps if available
    claude_recs = {
        r.get("county", ""): r
        for r in claude_output.get("recommendations", [])
    }
    for s in scored:
        cr = claude_recs.get(s["county"], {})
        s["key_strengths"]        = cr.get("key_strengths", [])
        s["key_risks"]            = cr.get("key_risks", [])
        s["recommended_next_steps"] = cr.get("recommended_next_steps", [])

    return scored[:5]  # return top 5
