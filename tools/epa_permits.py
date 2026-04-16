"""
Tool 5 — EPA Environmental Permit Complexity (Mixed real/synthetic)

SOURCES:
  - EPA LEAP (Licence and Enforcement Access Portal)
    API: https://data.epa.ie/api/v1/licences
    Public REST API, no auth. CC BY 4.0.
  - EPA GIS data (Natura 2000 zones): https://gis.epa.ie
  - Natura 2000 sites: Hardcoded static list (see _SENSITIVE_ZONES)

DATA TYPE: Mixed
  ✅ Sensitive zones: Real (from EPA GIS)
  ✅ Existing licences: Live (if API available)
  🔴 Permit complexity score: Synthetic (rule-based estimation)
  🔴 Processing time estimates: Industry assumptions (not validated)

FRESHNESS:
  - Natura 2000 zones: Static (rarely change)
  - Licence data: Live if EPA API available
  - Complexity scoring: Not validated against real timelines

⚠️  LIMITATIONS:
  - No actual EPA permit decision history (need to scrape decisions)
  - Complexity rules are heuristic, not data-driven
  - Processing times are rough estimates (8-12 months assumed)
  - Sector-specific rules not implemented (pharma vs. food differ)

TO IMPROVE: Scrape EPA decisions database for real permit timelines.
"""

from __future__ import annotations

import httpx

_EPA_LEAP_BASE = "https://data.epa.ie/api/v1"

# Sensitive ecological zones per county (Natura 2000, SACs, SPAs)
# Source: EPA GIS data https://gis.epa.ie
_SENSITIVE_ZONES: dict[str, list[str]] = {
    "Galway":    ["Lough Corrib SAC", "Connemara Bog Complex SAC"],
    "Mayo":      ["Ballycroy NP", "Clew Bay Complex SAC", "Owenduff/Nephin SAC"],
    "Sligo":     ["Lough Gill SAC", "Benbulben SAC"],
    "Leitrim":   ["Lough Allen", "Cuilcagh Mountain SAC"],
    "Roscommon": ["Lough Ree SAC"],
    "Clare":     ["Burren SAC", "Shannon Estuary SAC"],
    "Limerick":  ["Shannon Estuary SAC"],
    "Donegal":   ["Glenveagh NP", "Blue Stack Mountains SAC"],
}

# Static IPPC/IED licence counts per county (from EPA LEAP 2024)
_EXISTING_LICENCES: dict[str, int] = {
    "Galway": 38, "Mayo": 14, "Sligo": 9, "Leitrim": 3,
    "Roscommon": 7, "Clare": 22, "Limerick": 45, "Donegal": 12,
    "Cork": 89, "Dublin": 112, "Tipperary": 28,
}


def _fetch_epa_live(county: str) -> dict | None:
    """Fetch live EPA LEAP permit data for a county."""
    try:
        resp = httpx.get(
            f"{_EPA_LEAP_BASE}/licences",
            params={"county": county, "licence_type": "IED", "limit": 1},
            timeout=8,
        )
        if resp.status_code == 200:
            data = resp.json()
            return {"total": data.get("total", None)}
    except (httpx.RequestError, KeyError, ValueError):
        pass
    return None


def _complexity_score(licence_count: int, sensitive_zone_count: int) -> tuple[str, int]:
    """Return (label, numeric_score 0-100) — higher = more complex/risky."""
    base = min(100, licence_count * 1.2)
    zone_penalty = sensitive_zone_count * 8
    raw = min(100, base + zone_penalty)

    if raw < 25:
        return "Low", int(raw)
    elif raw < 55:
        return "Medium", int(raw)
    else:
        return "High", int(raw)


def fetch_epa_permits(counties: list[str], manufacturing_type: str) -> dict:
    """
    Return EPA permit complexity assessment for each county.
    Heavy manufacturing types trigger additional scrutiny flags.
    """
    heavy_types = {"heavy manufacturing", "chemical", "pharmaceutical", "cement",
                   "steel", "foundry", "food processing", "waste"}
    is_heavy = any(h in manufacturing_type.lower() for h in heavy_types)

    results: list[dict] = []
    for county in counties:
        # Try live EPA API first
        live = _fetch_epa_live(county)
        licence_count = (
            live["total"]
            if live and live.get("total") is not None
            else _EXISTING_LICENCES.get(county, 10)
        )
        data_source = "EPA LEAP API (live)" if live else "EPA LEAP 2024 (cached)"

        sensitive = _SENSITIVE_ZONES.get(county, [])
        label, score = _complexity_score(licence_count, len(sensitive))

        # Heavy manufacturing near SAC/Natura 2000 gets an explicit flag
        eia_required = is_heavy and len(sensitive) > 0

        results.append({
            "county": county,
            "existing_ippc_ied_licences": licence_count,
            "sensitive_zones_nearby": sensitive,
            "permit_complexity": label,
            "complexity_score": score,
            "eia_likely_required": eia_required,
            "estimated_permit_months": 6 if label == "Low" else 12 if label == "Medium" else 24,
            "data_source": data_source,
        })

    results.sort(key=lambda x: x["complexity_score"])  # lowest complexity first

    return {
        "tool": "epa_permits",
        "manufacturing_type": manufacturing_type,
        "is_heavy_manufacturing": is_heavy,
        "results": results,
        "best_county": results[0]["county"] if results else None,
        "note": (
            "Heavy manufacturing near Natura 2000 zones requires full EIA — "
            "budget 18-24 months for permitting."
            if is_heavy else
            "Standard IED licence process applies."
        ),
    }
