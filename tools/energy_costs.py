"""
Tool 6 — Energy Cost Comparison (Real but outdated)

SOURCE: SEAI (Sustainable Energy Authority of Ireland)
  - Quarterly energy price data (cached in data/seai_energy_costs.json)
  - Published as quarterly Excel files: https://www.seai.ie/data-and-insights/seai-research/
  - SEAI has no public REST API; manual ingestion required

DATA TYPE: Real (but stale)

FRESHNESS: Q1 2025 (⚠️6+ months old; quarterly updates available)

LAST UPDATED: April 2026 data file

NEXT UPDATE NEEDED: Q4 2025 data release (usually late Nov/early Dec)

⚠️  LIMITATIONS:
  - Regional aggregates only (not per-county breakdown)
  - Does not include grid connection costs or lead times
  - Renewable energy % mix not detailed
  - Gas prices more volatile than electricity (stale data risky)
  - Long-term PPAs (power purchase agreements) not captured
  - Transmission losses and network costs not included

TO IMPROVE:
  1. Set up quarterly scraper for SEAI price updates
  2. Add per-county breakdown (request from energy suppliers)
  3. Track grid connection timelines with ESB Networks
  4. Include renewable energy capacity and curtailment risk

Returns: electricity cost, gas cost, grid risk, renewable potential per county.
"""

from __future__ import annotations

import json
from pathlib import Path

_DATA_FILE = Path(__file__).parent.parent / "data" / "seai_energy_costs.json"


def fetch_energy_costs(counties: list[str]) -> dict:
    """
    Return energy cost and grid connectivity data for each county.
    """
    seai = json.loads(_DATA_FILE.read_text())
    region_map = seai["county_region_map"]
    elec_costs  = seai["industrial_electricity_cent_per_kwh"]
    gas_costs   = seai["natural_gas_cent_per_kwh"]
    grid_risk   = seai["grid_connection_risk"]
    renewables  = seai["renewable_energy_potential"]

    results: list[dict] = []
    for county in counties:
        region = region_map.get(county, "Connacht")
        elec   = elec_costs.get(region, 22.0)
        gas    = gas_costs.get(region, 8.5)

        risk     = grid_risk.get(county, "medium")
        renew    = renewables.get(county, "medium")

        # Score: lower cost + lower risk + higher renewables = better
        cost_score = max(0, 100 - int((elec - 20) * 10))  # 20c/kWh = 100, 22c = 80
        risk_penalty = {"low": 0, "medium": 10, "high": 25}.get(risk, 10)
        renew_bonus  = {"very_high": 10, "high": 5, "medium": 0, "low": -5}.get(renew, 0)
        energy_score = max(0, min(100, cost_score - risk_penalty + renew_bonus))

        results.append({
            "county": county,
            "region": region,
            "industrial_electricity_cent_per_kwh": elec,
            "natural_gas_cent_per_kwh": gas,
            "grid_connection_risk": risk,
            "renewable_energy_potential": renew,
            "energy_score": energy_score,
            "data_source": f"SEAI {seai['last_updated']}",
        })

    results.sort(key=lambda x: x["energy_score"], reverse=True)

    cheapest = min(results, key=lambda x: x["industrial_electricity_cent_per_kwh"])

    return {
        "tool": "energy_costs",
        "results": results,
        "cheapest_electricity_county": cheapest["county"],
        "cheapest_electricity_rate": cheapest["industrial_electricity_cent_per_kwh"],
        "data_source": f"SEAI {seai['last_updated']}",
        "note": (
            "SEAI publishes quarterly updates. Rates shown are regional averages. "
            "Actual tariffs depend on ESB Networks connection agreement."
        ),
    }
