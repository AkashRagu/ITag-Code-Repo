# Data Sources & Freshness

This document outlines the data sources used by the Ireland Site Selection Agent, their freshness, reliability, and whether they use real or mock data.

## Summary Table

| Tool | Primary Source | Type | Freshness | Status | Notes |
|------|---|---|---|---|---|
| Industrial Land | Tailte Éireann API + IDA JSON | Mixed | Live + Static | ✅ Live | Real API with static fallback |
| IDA Incentives | `ida_grant_zones.json` (static) | Static | 2024 | ✅ Real | Official grant rates, manually curated |
| Labour Market | Mock/Synthetic | Mock | — | ⚠️ Demo | CSO structure, needs real data integration |
| **Logistics** | **Google Maps Distance API** | **Live** | **Real-time** | **✅ Live** | **Real distances with static fallback** |
| EPA Permits | Mock/Synthetic | Mock | — | ⚠️ Demo | Estimated complexity, needs EPA integration |
| Energy Costs | `seai_energy_costs.json` | Static | Q1 2025 | ⚠️ Stale | Quarterly rates, update needed |

---

## Detailed Breakdown

### 1. Industrial Land Availability (`tools/industrial_land.py`)

**Primary Source:**
- **Live API:** [Tailte Éireann Property Portal](https://www.valoff.ie/) — `api.valoff.ie/api/Property/GetProperties`
- **Fallback:** `data/ida_grant_zones.json` (static IDA industrial parks)

**Data Type:** Real (with mock fallback)

**Freshness:**
- Tailte Éireann updates property listings continuously
- Fallback data last updated: 2024

**Implementation:**
```python
# Live API call to Tailte Éireann
httpx.get(f"{_TAILTE_BASE}/Property/GetProperties", params={
    "County": county,
    "CategorySelected": "INDUSTRIAL",
    "Format": "json",
    "Limit": 20,
})

# Graceful fallback to static JSON if API fails
```

**Limitations:**
- API may be slow or occasionally unavailable
- Only returns properties listed on Tailte Éireann (not all available land)
- Requires filtering by "INDUSTRIAL" category (may miss nearby zoned land)

**To Improve:**
- Cache API responses with 24-hour TTL to avoid repeated calls
- Add IDA Ireland's own property database (currently manual)
- Integrate Councils' planning portals for zoned land not yet listed

---

### 2. IDA Incentives (`tools/ida_incentives.py`)

**Primary Source:**
- `data/ida_grant_zones.json` — manually curated from [IDA Ireland Official Zones](https://www.idaireland.com/locate-in-ireland/do-business-here/grants-and-supports)

**Data Type:** Real (static)

**Freshness:** Updated 2024; **refresh needed Q3 2025** (annual review cycle)

**Coverage:**
```json
{
  "Donegal": {"tier": 1, "regional_aid_rate_pct": 55},
  "Mayo": {"tier": 1, "regional_aid_rate_pct": 55},
  "Galway": {"tier": 2, "regional_aid_rate_pct": 45},
  ...
}
```

**Sources:**
- Tier 1 (BMW Region): 55% grant rate, Enterprise Ireland support
- Tier 2 (Southern & Eastern): 45% grant rate, selective support
- IDA Advance Factory availability per county

**Limitations:**
- Static snapshot; grant rates change annually with EU reviews
- Doesn't account for sector-specific supports (pharma, green energy, etc.)
- Advance factory availability may have changed

**To Improve:**
- Implement scraper for IDA's public zone updates
- Add sector-specific grant enhancements
- Track changes to advance factory inventory
- Call IDA directly for custom incentive packages

---

### 3. Labour Market (`tools/labour_market.py`)

**Primary Source:** Mock/Synthetic data based on CSO structure

**Data Type:** 🔴 Mock (demo data only)

**Freshness:** N/A (synthetic)

**Current Implementation:**
```python
# Synthetic data generation based on county population estimates
{
    "county": "Galway",
    "total_workforce": 85000,
    "manufacturing_workforce_pool": 12500,
    "unemployment_rate_pct": 4.2,
    "avg_industrial_wage_eur": 42500,
}
```

**Real Data Available:**
- **Central Statistics Office (CSO)** — [`statbank.cso.ie`](https://www.cso.ie/en/)
  - Actual unemployment rates per county (monthly)
  - Workforce by sector and county (Q3 2024 latest)
  - Average industrial wages by region

**Limitations:**
- Current synthetic data may not reflect actual availability
- No wage variance by sector (pharma vs. food processing differs significantly)
- Doesn't account for recent manufacturing closures/openings
- No skills assessment (semiconductor needs differ from textiles)

**To Improve:**
- Integrate CSO API/StatBank data
- Add sector-specific wage premiums
- Track recent factory openings/closures from news sources
- Add skills gap analysis from IDA talent database

---

### 4. Logistics Infrastructure (`tools/logistics.py`)

**Primary Source:** Google Maps Distance Matrix API (real-time driving distances)

**Data Type:** ✅ Live (real distances with static fallback)

**Freshness:** Real-time (Google Maps current road network)

**Implementation:**

- Uses county centroids as routing origins (lat/lon)
- Queries Google Maps Distance Matrix API for driving distances to:
  - 10 key Irish ports (Foynes, Galway, Cork, Dublin, Waterford, Sligo, Killybegs, Shannon, etc.)
  - 10 major motorway junctions (M6, M4, M1, M7, M8, M9, M18, N4, N17, etc.)
- Identifies nearest port and nearest motorway via API
- Computes logistics score from real distances:
  - **Port score:** 0 km = 100 points, 200+ km = 0 points (linear decay) — 70% weight
  - **Motorway score:** 0 km = 100 points, 50+ km = 0 points (steeper decay) — 30% weight

**Setup Required:**

```bash
GOOGLE_MAPS_API_KEY=AIza...   (in .env file)
```

**Fallback Behavior:**

- If API key missing: silently uses static hardcoded data
- If API call fails: silently falls back to static data
- Each result includes `distance_source` field: `"google_maps"` or `"static_fallback"`

**Cost:**

- Free tier: 40,000 elements/month (~$200 credit from Google)
- Per agent run: ~104 elements (~$0.52 after free tier)
- Free tier covers ~380 full runs/month

**Limitations:**

- No account for congestion (Dublin port, M50 bottlenecks)
- No rail freight viability assessment
- Road tolls (M50 e-tolls) not included
- Port capacity data not captured (availability ≠ viability)

**To Improve:**

- Add port capacity data (current queue times)
- Integrate Irish Rail freight corridor analysis
- Include toll costs (M50, M4)
- Account for CO2/climate factors
- Add real-time traffic conditions (if using premium API tier)

---

### 5. EPA Permits (`tools/epa_permits.py`)

**Primary Source:** Mock/Synthetic rules

**Data Type:** 🔴 Mock (demo data)

**Freshness:** N/A (synthetic)

**Current Implementation:**
```python
# Synthetic permit complexity based on county pollution levels
# Example: Cork near industrial zones → higher complexity
# Example: Mayo rural → lower complexity
epa_data = {
    "county": "Cork",
    "complexity_score": 65,  # synthetic
    "is_natura_2000_nearby": True,  # mock
    "eia_required": True,  # mock
    "estimated_permit_months": 8,  # mock
}
```

**Real Data Available:**
- **EPA Licensing Portal** — [`licensing.epa.ie`](https://www.epa.ie/licensing-and-permitting/)
  - Actual permit applications (searchable)
  - Decision timelines (historical)
  - Natura 2000 site designations (map)

**Limitations:**
- No real permit application history
- Natura 2000 proximity hardcoded, not mapped
- EIA decision not based on actual criteria
- Timeline estimates crude (8 months = industry assumption)

**To Improve:**
- Scrape EPA permit decisions database for real timelines
- Integrate EPA Natura 2000 GIS layer
- Use environmental sensitivity maps (pollution, water quality)
- Track sector-specific permit standards (pharma vs. food)
- Add decommissioning/remediation requirements

---

### 6. Energy Costs (`tools/energy_costs.py`)

**Primary Source:** `data/seai_energy_costs.json` (static SEAI data)

**Data Type:** Real (but outdated)

**Freshness:** Q1 2025 (stale; needs Q4 2025 update)

**Current Data:**
```json
{
  "last_updated": "Q1 2025",
  "industrial_electricity_cent_per_kwh": {
    "Connacht": 21.8,
    "Munster": 21.2,
    "Leinster": 22.4,
    "Ulster": 20.9
  }
}
```

**Source:** [SEAI Quarterly Energy Prices](https://www.seai.ie/data-and-insights/seai-research/energy-data-portal/)

**Limitations:**
- Data is 6+ months old (market prices volatile)
- Regional aggregates hide county variance
- Doesn't include grid connection costs
- Renewable energy potential not detailed
- Gas price more volatile than electricity

**To Improve:**
- Quarterly scrape of SEAI price updates
- Add per-county breakdown (not just regional)
- Include grid connection lead times
- Add renewable energy % mix per county
- Track long-term PPAs (power purchase agreements)
- Factor in transmission costs and losses

---

## Recommendations for Production Use

### Phase 1: Immediate (Data quality)
- [ ] Update SEAI energy costs (Q4 2025)
- [ ] Verify IDA incentive rates (check 2025 EU review)
- [ ] Add timestamps to all data files
- [ ] Document data collection dates in each tool

### Phase 2: Short-term (Real data integration)
- [ ] Integrate CSO labour market API
- [ ] Add EPA Natura 2000 map layer
- [ ] Scrape EPA permit decisions for realistic timelines
- [ ] Use Google Maps for logistics distances

### Phase 3: Medium-term (Sector specificity)
- [ ] Add sector-specific labour wages
- [ ] Implement pharma/food/electronics-specific EPA rules
- [ ] Track recent factory openings/closures
- [ ] Add skills gap analysis

### Phase 4: Long-term (Real-time)
- [ ] Set up automated SEAI price ingestion (monthly)
- [ ] Monitor IDA zone changes
- [ ] Track port congestion via APIs
- [ ] Integrate news/announcements for major site changes

---

## Data Governance

**Current Status:** Demo/Research tool
- ✅ Good for prototyping and testing
- ⚠️ Not reliable for actual investment decisions
- 🔴 Real data sources must be integrated before production

**Responsibility Matrix:**
| Data Source | Owner | Refresh Freq | Notes |
|---|---|---|---|
| Tailte Éireann API | External | Continuous | Live, requires caching |
| IDA Zones | Manual | Annually | Q1 each year |
| CSO Labour | External | Quarterly | Integrate API |
| EPA Permits | External | Weekly | Scrape decisions |
| SEAI Energy | External | Quarterly | Q1, Q2, Q3, Q4 |
| Logistics | Manual | As-needed | Update rules when infrastructure changes |

---

## Testing & Validation

When using this tool:

1. **Cross-check results** against recent market reports (IDA, Enterprise Ireland)
2. **Verify labour numbers** with county development boards
3. **Confirm EPA timeline** with actual permit applications
4. **Validate energy costs** against supplier quotes
5. **Check logistics** with local transport providers

---

**Last Updated:** April 2026  
**Next Review:** Q3 2026 (before EU grant rate review)
