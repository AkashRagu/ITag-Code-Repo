"""
Tool 1 — Industrial Land Availability (Mixed real/static)

SOURCES (in order of preference):
  1. Tailte Éireann API (Live)
     - URL: https://www.valoff.ie/api/Property/GetProperties
     - Data: Property listings database (continuously updated)
     - License: Open data
  2. IDA Ireland key industrial parks (Static fallback)
     - Source: data/ida_grant_zones.json (manually curated)
     - Data: Major IDA-managed industrial parks

DATA TYPE: Mixed
  ✅ Tailte Éireann: Live real property data
  ⚠️  IDA parks: Static (2024, needs annual verification)

FRESHNESS:
  - Tailte Éireann: Continuous updates
  - IDA parks: Last updated 2024 (annual review needed)

FALLBACK BEHAVIOR:
  - If Tailte API times out or returns no results
  - Falls back to IDA static data
  - No caching; each request hits live API (performance concern)

⚠️  LIMITATIONS:
  - Tailte Éireann only covers properties listed on their portal
  - Not all zoned land is listed (private holdings excluded)
  - API can be slow or occasionally unavailable
  - "Available" doesn't indicate site readiness (environmental, title issues)
  - Does not integrate Councils' forward planning databases

TO IMPROVE:
  1. Cache Tailte API results with 24-hour TTL
  2. Add IDA's own property database (request direct data)
  3. Integrate Council planning portals for zoned land
  4. Add availability verification (environmental surveys, title status)

Returns: candidate sites with name, county, available acres, and zoning.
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
