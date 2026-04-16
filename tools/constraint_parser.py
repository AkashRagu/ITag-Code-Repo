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


class ScoringWeights(BaseModel):
    """Dynamic scoring weights based on user priorities."""

    land: float = Field(
        default=0.25,
        description="Weight for land availability (0.0-1.0)"
    )
    incentive: float = Field(
        default=0.20,
        description="Weight for IDA incentives (0.0-1.0)"
    )
    labour: float = Field(
        default=0.20,
        description="Weight for labour market (0.0-1.0)"
    )
    logistics: float = Field(
        default=0.20,
        description="Weight for logistics infrastructure (0.0-1.0)"
    )
    epa: float = Field(
        default=0.10,
        description="Weight for EPA/environmental complexity (0.0-1.0)"
    )
    energy: float = Field(
        default=0.05,
        description="Weight for energy costs (0.0-1.0)"
    )

    def normalize(self) -> "ScoringWeights":
        """Normalize weights to sum to 1.0."""
        total = self.land + self.incentive + self.labour + self.logistics + self.epa + self.energy
        if total == 0:
            return ScoringWeights()
        return ScoringWeights(
            land=self.land / total,
            incentive=self.incentive / total,
            labour=self.labour / total,
            logistics=self.logistics / total,
            epa=self.epa / total,
            energy=self.energy / total,
        )

    def to_dict(self) -> dict[str, float]:
        """Convert to dictionary for use in scoring engine."""
        return {
            "land": self.land,
            "incentive": self.incentive,
            "labour": self.labour,
            "logistics": self.logistics,
            "epa": self.epa,
            "energy": self.energy,
        }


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


def parse_scoring_weights(user_input: str, client: anthropic.Anthropic) -> ScoringWeights:
    """
    Extract scoring weight preferences from user input using Claude.
    Identifies which factors the user emphasizes (land, labour, logistics, etc.)
    and adjusts weights accordingly. Returns normalized weights that sum to 1.0.
    """
    response = client.messages.parse(
        model="claude-opus-4-6",
        max_tokens=512,
        thinking={"type": "adaptive"},
        system=(
            "You are a site selection scoring expert. Analyze the user's request to identify "
            "which factors they prioritize. Extract relative importance weights for:\n"
            "- land: availability and size of industrial sites\n"
            "- incentive: IDA grants and government support\n"
            "- labour: workforce size and skills\n"
            "- logistics: transport infrastructure (ports, motorways, rail)\n"
            "- epa: environmental permitting complexity\n"
            "- energy: electricity and gas costs\n\n"
            "If the user emphasizes a factor, increase its weight (default 0.20). "
            "If they downplay it, decrease it. Other factors stay near default. "
            "Return normalized weights that reflect relative importance."
        ),
        messages=[{"role": "user", "content": user_input}],
        output_format=ScoringWeights,
    )
    weights = response.parsed_output
    return weights.normalize()
