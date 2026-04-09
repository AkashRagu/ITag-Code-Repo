"""
Constraint Parser — extracts structured site requirements from natural language.
Uses Claude with structured output (Pydantic) so the rest of the pipeline
gets typed, validated data regardless of how the user phrased their request.
"""

from __future__ import annotations

import anthropic
from pydantic import BaseModel, Field


CONNACHT_COUNTIES = ["Galway", "Mayo", "Sligo", "Leitrim", "Roscommon"]
MUNSTER_COUNTIES  = ["Clare", "Limerick", "Tipperary", "Cork", "Kerry", "Waterford"]
ALL_IRELAND_COUNTIES = CONNACHT_COUNTIES + MUNSTER_COUNTIES + [
    "Dublin", "Kildare", "Wicklow", "Wexford", "Meath", "Louth",
    "Donegal", "Cavan", "Monaghan", "Westmeath", "Offaly", "Laois",
    "Longford", "Carlow", "Kilkenny",
]

REGION_TO_COUNTIES: dict[str, list[str]] = {
    "connacht":        CONNACHT_COUNTIES,
    "western ireland": CONNACHT_COUNTIES,
    "west":            CONNACHT_COUNTIES,
    "munster":         MUNSTER_COUNTIES,
    "leinster":        ["Dublin", "Kildare", "Wicklow", "Wexford", "Meath", "Louth",
                        "Westmeath", "Offaly", "Laois", "Longford", "Carlow", "Kilkenny"],
    "ulster":          ["Donegal", "Cavan", "Monaghan"],
    "ireland":         ALL_IRELAND_COUNTIES,
}


class SiteRequirements(BaseModel):
    """Structured site requirements extracted from user input."""

    manufacturing_type: str = Field(
        description="E.g. 'heavy manufacturing', 'pharma', 'food processing', 'light assembly'"
    )
    land_area_acres: float = Field(
        description="Minimum land area required in acres"
    )
    workforce_size: int = Field(
        description="Approximate number of employees at full operation"
    )
    logistics_intensity: str = Field(
        description="'low', 'medium', or 'heavy' — how critical are port/road links?"
    )
    preferred_region: str = Field(
        description="Free-text region or county preference, e.g. 'western Ireland', 'Connacht', 'Galway'"
    )
    counties_of_interest: list[str] = Field(
        description="Resolved list of Irish county names to search"
    )
    special_requirements: list[str] = Field(
        default_factory=list,
        description="Any other constraints: rail access, water rights, clean room, etc."
    )


def parse_constraints(user_input: str, client: anthropic.Anthropic) -> SiteRequirements:
    """
    Extract structured SiteRequirements from free-text user input using Claude.
    Falls back to region→county expansion for the counties_of_interest field.
    """
    response = client.messages.parse(
        model="claude-opus-4-6",
        max_tokens=1024,
        thinking={"type": "adaptive"},
        system=(
            "You are a site selection assistant for industrial real estate in Ireland. "
            "Extract structured requirements from the user's request. "
            "For counties_of_interest, resolve the preferred region to the relevant "
            "Irish county names. If the user says 'western Ireland' or 'Connacht', "
            "use: Galway, Mayo, Sligo, Leitrim, Roscommon. "
            "If a specific county is named, include only that county plus neighbours. "
            "If no region is stated, default to all of Ireland."
        ),
        messages=[{"role": "user", "content": user_input}],
        output_format=SiteRequirements,
    )
    return response.parsed_output
