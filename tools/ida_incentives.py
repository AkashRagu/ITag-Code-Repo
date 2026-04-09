"""
Tool 2 — IDA Grant Zones & Incentives

Source: Static JSON (data/ida_grant_zones.json).
IDA Ireland does not publish a public API; incentive rates are embedded
from the IDA Regional Aid Map (updated annually).

Returns grant tier, aid rate, and available supports per county.
"""

from __future__ import annotations

import json
from pathlib import Path

_DATA_FILE = Path(__file__).parent.parent / "data" / "ida_grant_zones.json"


def fetch_ida_incentives(counties: list[str]) -> dict:
    """
    Return IDA grant zone data for each county in the target list.
    """
    ida_data = json.loads(_DATA_FILE.read_text())
    zones = ida_data["grant_zones"]

    county_results: list[dict] = []
    for county in counties:
        if county in zones:
            z = zones[county]
            county_results.append({
                "county": county,
                "tier": z["tier"],
                "regional_aid_rate_pct": z["regional_aid_rate_pct"],
                "designation": z["designation"],
                "enterprise_ireland_support": z["enterprise_ireland_support"],
                "ida_advance_factory_available": z["ida_advance_factory"],
                "notes": z.get("notes", ""),
            })
        else:
            county_results.append({
                "county": county,
                "tier": None,
                "regional_aid_rate_pct": 0,
                "designation": "Non-Assisted Area",
                "enterprise_ireland_support": False,
                "ida_advance_factory_available": False,
                "notes": "No IDA data available for this county",
            })

    # Sort — highest aid rate first
    county_results.sort(key=lambda x: x["regional_aid_rate_pct"], reverse=True)

    return {
        "tool": "ida_incentives",
        "counties_searched": counties,
        "results": county_results,
        "summary": (
            f"Best grant rate: {county_results[0]['regional_aid_rate_pct']}% "
            f"in {county_results[0]['county']}"
            if county_results else "No data"
        ),
    }
