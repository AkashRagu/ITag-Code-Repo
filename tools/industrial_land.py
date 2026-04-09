"""
Tool 1 — Industrial Land Availability

Sources (in order of preference):
  1. IDA Ireland key industrial parks  (static JSON — no public API)
  2. Tailte Éireann valuation API      (live, free, no auth)

Returns candidate sites with name, county, available acres, and zoning.
"""

from __future__ import annotations

import json
from pathlib import Path

import httpx

_DATA_FILE = Path(__file__).parent.parent / "data" / "ida_grant_zones.json"
_TAILTE_BASE = "https://api.valoff.ie/api"   # Tailte Éireann open API


def fetch_industrial_land(
    counties: list[str],
    min_acres: float,
) -> dict:
    """
    Return available industrial land parcels that match the county list
    and minimum acreage requirement.
    """
    results: list[dict] = []

    # ── 1. IDA static park data ──────────────────────────────────────────────
    ida_data = json.loads(_DATA_FILE.read_text())
    for park in ida_data["key_industrial_parks"]:
        if park["county"] in counties and park["available_acres"] >= min_acres:
            results.append({
                "source": "IDA Ireland",
                "name": park["name"],
                "county": park["county"],
                "available_acres": park["available_acres"],
                "zoning": park["zoning"],
                "notes": "IDA managed park",
            })

    # ── 2. Tailte Éireann — industrial properties in target counties ─────────
    for county in counties:
        try:
            resp = httpx.get(
                f"{_TAILTE_BASE}/Property/GetProperties",
                params={
                    "County": county,
                    "CategorySelected": "INDUSTRIAL",
                    "Format": "json",
                    "Limit": 20,
                },
                timeout=10,
            )
            if resp.status_code == 200:
                for prop in resp.json().get("results", []):
                    area_m2 = prop.get("AreaPerFloor", 0) or 0
                    area_acres = area_m2 * 0.000247105  # m² → acres
                    if area_acres >= min_acres:
                        results.append({
                            "source": "Tailte Éireann",
                            "name": prop.get("Address", "Unknown"),
                            "county": county,
                            "available_acres": round(area_acres, 1),
                            "zoning": "industrial",
                            "rateable_value": prop.get("RateableValuation"),
                        })
        except httpx.RequestError:
            # Non-fatal — we still have IDA data
            pass

    return {
        "tool": "industrial_land",
        "counties_searched": counties,
        "min_acres_required": min_acres,
        "sites_found": len(results),
        "sites": results,
    }
