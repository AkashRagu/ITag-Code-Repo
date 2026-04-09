# Ireland Manufacturing Site Selection Agent

An AI-powered agent that helps identify the best Irish counties and industrial sites for a new manufacturing facility. Describe your requirements in plain English and receive ranked, data-backed recommendations.

## How it works

1. **Constraint parsing** — Claude extracts structured requirements (acreage, workforce, logistics needs, preferred counties) from your natural-language query.
2. **Parallel data gathering** — Six tools run concurrently to pull real data across key decision factors.
3. **Scoring** — A weighted composite score is computed per county.
4. **Synthesis** — Claude merges quantitative scores with qualitative analysis to produce final ranked recommendations.

## Data tools

| Tool | Data source | What it provides |
| --- | --- | --- |
| `fetch_industrial_land` | IDA / Tailte Éireann | Available zoned land parcels and acreage |
| `fetch_ida_incentives` | IDA Ireland grant zones | Regional aid rate %, tier, enterprise supports |
| `fetch_labour_market` | CSO | Workforce size, manufacturing pool, wages, unemployment |
| `fetch_logistics` | Infrastructure data | Motorway proximity, port distance/capacity, rail freight |
| `fetch_epa_permits` | EPA | Permit complexity, Natura 2000 proximity, EIA flag, timeline |
| `fetch_energy_costs` | SEAI quarterly data | Industrial electricity/gas costs, grid risk, renewable potential |

## Scoring weights

| Factor | Weight |
| --- | --- |
| Land availability | 25% |
| IDA incentives | 20% |
| Labour market | 20% |
| Logistics | 20% |
| EPA complexity | 10% |
| Energy costs | 5% |

## Installation

```bash
pip install -r requirements.txt
```

Set your Anthropic API key in a `.env` file:

```text
ANTHROPIC_API_KEY=sk-ant-...
```

## Usage

**Interactive mode** (prompts for requirements):

```bash
python main.py
```

**Pass requirements directly:**

```bash
python main.py --query "We're building a pharma plant, need 15 acres, 300 employees, heavy logistics needs, western Ireland preferred"
```

**Export report to a text file:**

```bash
python main.py --query "..." --export report.txt
```

**Suppress verbose agent output:**

```bash
python main.py --quiet
```

## Output

The agent returns the top 5 ranked sites with:

- Composite score and per-factor breakdown
- Key strengths and risks
- Recommended next steps

Results are printed to the terminal and optionally exported to a `.txt` report.

## Project structure

```text
ireland-site-selector/
├── main.py               # CLI entry point
├── agent.py              # Agentic loop orchestrator (Claude API)
├── scoring.py            # Weighted composite scoring engine
├── report.py             # Report formatter and text export
├── tools/
│   ├── constraint_parser.py   # Parses user query → SiteRequirements
│   ├── industrial_land.py
│   ├── ida_incentives.py
│   ├── labour_market.py
│   ├── logistics.py
│   ├── epa_permits.py
│   └── energy_costs.py
└── data/
    ├── ida_grant_zones.json
    └── seai_energy_costs.json
```
