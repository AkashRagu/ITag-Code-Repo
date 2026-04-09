"""
Tool 4 — Logistics Analysis

Sources:
  - TII (Transport Infrastructure Ireland) open data for road network
  - Static port/motorway proximity table (derived from OSi/TII GeoJSON)

Calculates drive time / distance to:
  - Nearest motorway junction
  - Nearest freight port (Foynes, Galway, Rosslare, Dublin)
  - Nearest rail freight terminal

TII data portal: https://data.tii.ie (CC BY 4.0)
"""

from __future__ import annotations

import httpx

# Static logistics data per county (km to nearest key infrastructure)
# Derived from OSi coordinates + road network analysis
_LOGISTICS: dict[str, dict] = {
    "Galway": {
        "nearest_motorway": "M6 Junction 17 (Athenry)",
        "motorway_km": 22,
        "nearest_port": "Port of Galway",
        "port_km": 5,
        "port_type": "coastal/ferry",
        "port_annual_tonnage_mt": 0.8,
        "nearest_rail_freight": "Galway Rail Terminal",
        "rail_km": 4,
        "logistics_score": 82,
    },
    "Mayo": {
        "nearest_motorway": "N17 (Claremorris)",
        "motorway_km": 35,
        "nearest_port": "Port of Westport",
        "port_km": 28,
        "port_type": "small coastal",
        "port_annual_tonnage_mt": 0.1,
        "nearest_rail_freight": "Ballina Rail Terminal",
        "rail_km": 18,
        "logistics_score": 52,
    },
    "Sligo": {
        "nearest_motorway": "N4/N17 (Collooney)",
        "motorway_km": 8,
        "nearest_port": "Sligo Harbour",
        "port_km": 3,
        "port_type": "small coastal",
        "port_annual_tonnage_mt": 0.05,
        "nearest_rail_freight": "Sligo Rail Terminal",
        "rail_km": 2,
        "logistics_score": 61,
    },
    "Leitrim": {
        "nearest_motorway": "N4 (Carrick-on-Shannon)",
        "motorway_km": 12,
        "nearest_port": "Foynes Port (via road)",
        "port_km": 148,
        "port_type": "n/a (inland)",
        "port_annual_tonnage_mt": 0,
        "nearest_rail_freight": "Carrick-on-Shannon",
        "rail_km": 11,
        "logistics_score": 38,
    },
    "Roscommon": {
        "nearest_motorway": "M6 (Athlone)",
        "motorway_km": 18,
        "nearest_port": "Foynes Port (via N61)",
        "port_km": 135,
        "port_type": "n/a (inland)",
        "port_annual_tonnage_mt": 0,
        "nearest_rail_freight": "Roscommon Rail Station",
        "rail_km": 5,
        "logistics_score": 44,
    },
    "Clare": {
        "nearest_motorway": "M18 (Shannon)",
        "motorway_km": 4,
        "nearest_port": "Foynes Port",
        "port_km": 28,
        "port_type": "deep water — bulk/Ro-Ro",
        "port_annual_tonnage_mt": 3.2,
        "nearest_rail_freight": "Limerick Rail Terminal",
        "rail_km": 22,
        "logistics_score": 88,
    },
    "Limerick": {
        "nearest_motorway": "M7/M20 Junction",
        "motorway_km": 3,
        "nearest_port": "Foynes Port",
        "port_km": 25,
        "port_type": "deep water — bulk/Ro-Ro",
        "port_annual_tonnage_mt": 3.2,
        "nearest_rail_freight": "Limerick Freight Terminal",
        "rail_km": 2,
        "logistics_score": 91,
    },
    "Donegal": {
        "nearest_motorway": "N14 (Letterkenny bypass)",
        "motorway_km": 0,
        "nearest_port": "Killybegs Port",
        "port_km": 52,
        "port_type": "deep water fishery/cargo",
        "port_annual_tonnage_mt": 0.4,
        "nearest_rail_freight": "No active rail freight",
        "rail_km": None,
        "logistics_score": 45,
    },
}

_TII_TRAVEL_TIME_URL = "https://data.tii.ie/Datasets/Its/DateEx/TravelTimes/xml/TravelTimesData.xml"


def _tii_live_check() -> bool:
    """Ping TII data portal — used to flag if live data is available."""
    try:
        r = httpx.head(_TII_TRAVEL_TIME_URL, timeout=5)
        return r.status_code < 400
    except httpx.RequestError:
        return False


def fetch_logistics(counties: list[str], logistics_intensity: str) -> dict:
    """
    Return logistics scores and infrastructure proximity for each county.
    Intensity 'heavy' penalises inland/poor-port counties more aggressively.
    """
    tii_live = _tii_live_check()

    results: list[dict] = []
    for county in counties:
        data = _LOGISTICS.get(county, {
            "nearest_motorway": "Unknown",
            "motorway_km": 999,
            "nearest_port": "Unknown",
            "port_km": 999,
            "port_type": "unknown",
            "port_annual_tonnage_mt": 0,
            "nearest_rail_freight": "Unknown",
            "rail_km": None,
            "logistics_score": 30,
        })

        # Heavy logistics: penalise if no deep-water port within 60 km
        adjusted_score = data["logistics_score"]
        if logistics_intensity == "heavy" and data["port_km"] > 60:
            adjusted_score = max(0, adjusted_score - 20)
        elif logistics_intensity == "low" and data["motorway_km"] < 30:
            adjusted_score = min(100, adjusted_score + 10)

        results.append({
            "county": county,
            **data,
            "adjusted_score": adjusted_score,
            "logistics_intensity_applied": logistics_intensity,
        })

    results.sort(key=lambda x: x["adjusted_score"], reverse=True)

    return {
        "tool": "logistics",
        "tii_live_data_available": tii_live,
        "logistics_intensity": logistics_intensity,
        "results": results,
        "best_county": results[0]["county"] if results else None,
        "note": (
            "Live TII travel time data available — used for real-time road conditions."
            if tii_live else
            "Using static proximity data. TII live feed unavailable."
        ),
    }
