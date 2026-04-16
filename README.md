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

Weights are now **dynamically parsed** from your query based on what you emphasize. Default weights (used if factors aren't emphasized):

| Factor | Default Weight |
| --- | --- |
| Land availability | 25% |
| IDA incentives | 20% |
| Labour market | 20% |
| Logistics | 20% |
| EPA complexity | 10% |
| Energy costs | 5% |

**Dynamic weighting examples:**

- Query mentions "cheap land is critical" → Land weight increases
- Query emphasizes "excellent logistics are essential" → Logistics weight increases
- All weights auto-normalize to sum to 100%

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

## Data Quality & Limitations

⚠️ **Important:** This tool uses a **mix of real and mock data**. Use for research and prototyping only. **Do not rely on for actual investment decisions** without validation.

### Data Freshness

| Data Source | Freshness | Status | Notes |
| --- | --- | --- | --- |
| Industrial Land | Live | ✅ Real | Tailte Éireann API updated continuously |
| IDA Incentives | 2024 | ⚠️ Stale | Grant rates updated annually; verify Q1 2025 rates |
| Labour Market | 2023 | 🔴 Mock | Synthetic generation; CSO data recommended |
| **Logistics** | **Real-time** | **✅ Real** | **Google Maps Distance Matrix API** |
| EPA Permits | Static | 🔴 Mock | Estimated complexity; real timelines vary 6-18 months |
| Energy Costs | Q1 2025 | ⚠️ Stale | 6+ months old; volatile market; update recommended |

### Before Using for Real Projects

1. **Verify IDA grant rates** — Confirm 2025 rates with IDA Ireland directly
2. **Cross-check labour data** — Use CSO StatBank for actual county workforce numbers
3. **Validate logistics** — Confirm port access and motorway proximity with local contacts
4. **Get EPA timelines** — Call EPA or hire permit consultant for realistic timelines
5. **Request energy quotes** — Get supplier quotes; SEAI regional data is approximate
6. **Site visit required** — Physical inspection trumps any scoring algorithm

### Production Roadmap

See [DATA_SOURCES.md](DATA_SOURCES.md) for detailed data source documentation and a roadmap to integrate real-time data sources.

### Key Limitations

- **Labour market** — Synthetic estimates; needs CSO labour force survey integration
- **EPA permits** — Estimated timelines (not data-driven); actual permits vary 6-18 months
- **Logistics** — Rule-based scoring; ignores congestion, tolls, and seasonal factors
- **Energy costs** — Q1 2025 regional averages; per-county pricing requires supplier quotes
- **Industrial land** — Only covers Tailte Éireann listed properties; private land excluded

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
