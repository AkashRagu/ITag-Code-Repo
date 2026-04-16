"""
Tool 4 — Logistics Analysis (Real distances via Google Maps API)

DATA TYPE: ✅ Live (Google Maps Distance Matrix API)

SOURCES:
  - Google Maps Distance Matrix API — Real driving distances
  - Fallback: Static hardcoded values (if API key missing or API fails)

FRESHNESS: Real-time (Google Maps provides current road network)

SETUP:
  Set GOOGLE_MAPS_API_KEY in .env file. Get key from:
  https://developers.google.com/maps/documentation/distance-matrix

GRACEFUL FALLBACK:
  - If no API key in .env: silently uses static data
  - If API call fails: silently falls back to static data
  - Each result includes 'distance_source' field: 'google_maps' or 'static_fallback'

COST:
  - Free tier: 40,000 elements/month (~$200 credit from Google)
  - Per run: ~104 elements (~$0.52 after free tier)
  - Free tier supports ~380 full agent runs/month
"""

from __future__ import annotations

import os
from typing import Optional

# County centroids (lat, lon) — used as routing origins for distance calculation
_COUNTY_CENTROIDS: dict[str, tuple[float, float]] = {
    "Donegal": (54.9549, -7.7678),
    "Mayo": (53.8008, -9.1853),
    "Sligo": (54.2766, -8.4761),
    "Leitrim": (54.0833, -8.1667),
    "Roscommon": (53.6258, -8.1942),
    "Galway": (53.2707, -9.0568),
    "Clare": (52.8407, -8.8945),
    "Limerick": (52.6638, -8.6302),
    "Cork": (52.0000, -8.5000),
    "Kerry": (52.0000, -9.5000),
    "Waterford": (52.2593, -7.5598),
    "Tipperary": (52.5039, -7.8110),
    "Wicklow": (53.0000, -6.2000),
    "Wexford": (52.3369, -6.4612),
    "Carlow": (52.4239, -6.9289),
    "Kilkenny": (52.5436, -7.2674),
    "Laois": (53.0333, -7.3000),
    "Offaly": (53.1167, -7.9000),
    "Westmeath": (53.5333, -7.6333),
    "Longford": (53.7333, -7.7833),
    "Cavan": (54.0000, -7.3667),
    "Monaghan": (54.2500, -6.7167),
    "Meath": (53.6542, -6.5788),
    "Louth": (54.0000, -6.4167),
    "Dublin": (53.3498, -6.2603),
    "Kildare": (53.3640, -6.9117),
}

# Key Irish ports and freight terminals (lat, lon)
_KEY_PORTS: dict[str, tuple[float, float]] = {
    "Foynes": (52.6108, -9.1044),
    "Shannon": (52.7000, -8.9175),
    "Port of Galway": (53.2706, -9.0489),
    "Port of Westport": (53.8000, -9.5306),
    "Sligo Harbour": (54.2766, -8.4761),
    "Port of Waterford": (52.2593, -7.1101),
    "Port of Cork": (51.9000, -8.4700),
    "Dublin Port": (53.3498, -6.2603),
    "Killybegs Port": (54.6328, -8.4462),
    "Rosslare Port": (52.1419, -6.3372),
}

# Key motorway junctions and access points (lat, lon)
_KEY_MOTORWAY_JUNCTIONS: dict[str, tuple[float, float]] = {
    "M6-J17 (Athenry)": (53.3072, -8.7500),
    "M4-J7 (Maynooth)": (53.3833, -6.5833),
    "M1-J6 (Dublin Airport)": (53.3722, -6.2431),
    "M7-M8 Junction (Cashel)": (52.5124, -7.8903),
    "M9 (Waterford)": (52.2593, -7.5598),
    "M20 (Kerry)": (52.0000, -9.5000),
    "M18 (Shannon)": (52.7000, -8.9175),
    "M17 (Tuam)": (53.5154, -8.8661),
    "N4 (Carrick-on-Shannon)": (54.0000, -8.3000),
    "N17 (Charlestown)": (53.9180, -8.7333),
}

# Static fallback data (used if API key missing or fails)
_LOGISTICS_STATIC: dict[str, dict] = {
    "Galway": {
        "nearest_motorway": "M6 Junction 17 (Athenry)",
        "motorway_km": 22,
        "nearest_port": "Port of Galway",
        "port_km": 5,
        "port_type": "coastal/ferry",
        "port_annual_tonnage_mt": 0.8,
    },
    "Mayo": {
        "nearest_motorway": "N17 (Claremorris)",
        "motorway_km": 35,
        "nearest_port": "Port of Westport",
        "port_km": 28,
        "port_type": "small coastal",
        "port_annual_tonnage_mt": 0.1,
    },
    "Sligo": {
        "nearest_motorway": "N4/N17 (Collooney)",
        "motorway_km": 8,
        "nearest_port": "Sligo Harbour",
        "port_km": 3,
        "port_type": "small coastal",
        "port_annual_tonnage_mt": 0.05,
    },
    "Leitrim": {
        "nearest_motorway": "N4 (Carrick-on-Shannon)",
        "motorway_km": 12,
        "nearest_port": "Foynes Port (via road)",
        "port_km": 148,
        "port_type": "inland",
        "port_annual_tonnage_mt": 0,
    },
    "Roscommon": {
        "nearest_motorway": "M6 (Athlone)",
        "motorway_km": 18,
        "nearest_port": "Foynes Port (via N61)",
        "port_km": 135,
        "port_type": "inland",
        "port_annual_tonnage_mt": 0,
    },
    "Clare": {
        "nearest_motorway": "M18 (Shannon)",
        "motorway_km": 4,
        "nearest_port": "Foynes Port",
        "port_km": 28,
        "port_type": "deep water",
        "port_annual_tonnage_mt": 3.2,
    },
    "Limerick": {
        "nearest_motorway": "M7/M20 Junction",
        "motorway_km": 3,
        "nearest_port": "Foynes Port",
        "port_km": 25,
        "port_type": "deep water",
        "port_annual_tonnage_mt": 3.2,
    },
    "Donegal": {
        "nearest_motorway": "N14 (Letterkenny bypass)",
        "motorway_km": 0,
        "nearest_port": "Killybegs Port",
        "port_km": 52,
        "port_type": "coastal cargo",
        "port_annual_tonnage_mt": 0.4,
    },
}


def _score_from_distances(port_km: float, motorway_km: float) -> float:
    """
    Compute logistics score from real distances.

    Scoring:
      - Port: Linear decay. 0 km = 100, 200 km = 0. (70% weight)
      - Motorway: Steeper decay. 0 km = 100, 50 km = 0. (30% weight)
    """
    port_score = max(0.0, 100 - (port_km / 2))
    motorway_score = max(0.0, 100 - (motorway_km * 2))
    return round((port_score * 0.7 + motorway_score * 0.3), 1)


def _fetch_gmaps_distances(
    origin: tuple[float, float],
    destinations: dict[str, tuple[float, float]],
    api_key: str,
) -> dict[str, Optional[float]]:
    """
    Fetch real driving distances from origin to all destinations via Google Maps API.

    Returns:
      dict mapping destination name → distance in km (or None if lookup failed)
    """
    try:
        import googlemaps
    except ImportError:
        # googlemaps not installed; return None for all
        return {name: None for name in destinations}

    try:
        gmaps = googlemaps.Client(key=api_key, timeout=10)
        dest_list = list(destinations.values())
        dest_names = list(destinations.keys())

        result = gmaps.distance_matrix(
            origins=[origin],
            destinations=dest_list,
            mode="driving",
            units="metric",
        )

        distances: dict[str, Optional[float]] = {}
        for i, name in enumerate(dest_names):
            element = result["rows"][0]["elements"][i]
            if element["status"] == "OK":
                distances[name] = element["distance"]["value"] / 1000  # metres → km
            else:
                distances[name] = None
        return distances

    except Exception:
        # API call failed; return None for all
        return {name: None for name in destinations}


def fetch_logistics(counties: list[str], logistics_intensity: str) -> dict:
    """
    Return logistics scores and infrastructure proximity for each county.

    Uses Google Maps API for real distances if API key available.
    Falls back to static data if key missing or API fails.

    Intensity 'heavy' penalises inland/poor-port counties more aggressively.
    """
    api_key = os.environ.get("GOOGLE_MAPS_API_KEY", "").strip()
    use_gmaps = bool(api_key)

    results: list[dict] = []

    for county in counties:
        distance_source = "static_fallback"

        # Try Google Maps first if API key available
        if use_gmaps and county in _COUNTY_CENTROIDS:
            try:
                origin = _COUNTY_CENTROIDS[county]

                # Fetch distances to all ports
                port_distances = _fetch_gmaps_distances(origin, _KEY_PORTS, api_key)
                # Fetch distances to all motorway junctions
                motorway_distances = _fetch_gmaps_distances(
                    origin, _KEY_MOTORWAY_JUNCTIONS, api_key
                )

                # Find nearest port and nearest motorway junction
                valid_ports = {k: v for k, v in port_distances.items() if v is not None}
                valid_motorways = {
                    k: v for k, v in motorway_distances.items() if v is not None
                }

                if valid_ports and valid_motorways:
                    nearest_port_name = min(valid_ports, key=valid_ports.get)
                    nearest_motorway_name = min(valid_motorways, key=valid_motorways.get)

                    port_km = valid_ports[nearest_port_name]
                    motorway_km = valid_motorways[nearest_motorway_name]

                    logistics_score = _score_from_distances(port_km, motorway_km)

                    data = {
                        "nearest_motorway": nearest_motorway_name,
                        "motorway_km": round(motorway_km, 1),
                        "nearest_port": nearest_port_name,
                        "port_km": round(port_km, 1),
                        "port_type": "calculated via Google Maps",
                        "port_annual_tonnage_mt": None,
                    }
                    distance_source = "google_maps"
                else:
                    raise ValueError("Incomplete distance data from API")

            except Exception:
                # API call failed; fall back to static
                data = _LOGISTICS_STATIC.get(county, {
                    "nearest_motorway": "Unknown",
                    "motorway_km": 999,
                    "nearest_port": "Unknown",
                    "port_km": 999,
                    "port_type": "unknown",
                    "port_annual_tonnage_mt": 0,
                })
                logistics_score = _score_from_distances(
                    data["port_km"], data["motorway_km"]
                )
                distance_source = "static_fallback"
        else:
            # No API key or county not in centroids; use static data
            data = _LOGISTICS_STATIC.get(county, {
                "nearest_motorway": "Unknown",
                "motorway_km": 999,
                "nearest_port": "Unknown",
                "port_km": 999,
                "port_type": "unknown",
                "port_annual_tonnage_mt": 0,
            })
            logistics_score = _score_from_distances(data["port_km"], data["motorway_km"])

        # Apply logistics intensity adjustment
        adjusted_score = logistics_score
        if logistics_intensity == "heavy" and data["port_km"] > 60:
            adjusted_score = max(0, adjusted_score - 20)
        elif logistics_intensity == "low" and data["motorway_km"] < 30:
            adjusted_score = min(100, adjusted_score + 10)

        results.append({
            "county": county,
            **data,
            "logistics_score": round(logistics_score, 1),
            "adjusted_score": round(adjusted_score, 1),
            "logistics_intensity_applied": logistics_intensity,
            "distance_source": distance_source,
        })

    results.sort(key=lambda x: x["adjusted_score"], reverse=True)

    distance_sources = set(r["distance_source"] for r in results)
    using_gmaps = "google_maps" in distance_sources
    gmaps_note = (
        f"Using Google Maps API for real distances. "
        if using_gmaps else
        "Google Maps API key not configured; using static fallback data. "
        "Set GOOGLE_MAPS_API_KEY in .env to enable real distance calculations."
    )

    return {
        "tool": "logistics",
        "distance_sources_used": list(distance_sources),
        "using_google_maps_api": using_gmaps,
        "logistics_intensity": logistics_intensity,
        "results": results,
        "best_county": results[0]["county"] if results else None,
        "note": gmaps_note,
    }
