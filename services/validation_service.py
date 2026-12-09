"""Pydantic schemas and validation utilities for inputs and all five AI agents."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from config import Config

ALLOWED_CURRENCIES = {"USD", "EUR", "GBP", "INR", "JPY", "AUD", "CAD", "SGD"}

CURRENCY_SYMBOLS: dict[str, str] = {
    "USD": "$",
    "EUR": "€",
    "GBP": "£",
    "INR": "₹",
    "JPY": "¥",
    "AUD": "A$",
    "CAD": "C$",
    "SGD": "S$",
}


class TripPreferences(BaseModel):
    """Validated user travel input collected from the TravelMind AI planner."""

    model_config = ConfigDict(str_strip_whitespace=True)

    destination_preference: str = Field(
        ...,
        min_length=2,
        max_length=200,
        description="Desired destination, region, or travel style preference.",
    )
    starting_location: str = Field(
        ...,
        min_length=2,
        max_length=150,
        description="Departure city or country.",
    )
    departure_date: date
    return_date: date
    travelers: int = Field(..., ge=1, le=20)
    budget: float = Field(..., gt=0, le=1_000_000)
    currency: str = Field(default="USD", min_length=3, max_length=5)
    interests: list[str] = Field(default_factory=list, max_length=12)

    @field_validator("currency")
    @classmethod
    def validate_currency(cls, value: str) -> str:
        code = value.upper()
        if code not in ALLOWED_CURRENCIES:
            allowed = ", ".join(sorted(ALLOWED_CURRENCIES))
            raise ValueError(f"Unsupported currency '{value}'. Choose one of: {allowed}.")
        return code

    @field_validator("interests", mode="before")
    @classmethod
    def normalize_interests(cls, value: Any) -> list[str]:
        if value is None:
            return ["Cultural Sightseeing", "Local Cuisine"]
        if isinstance(value, str):
            items = [item.strip() for item in value.split(",") if item.strip()]
        elif isinstance(value, list):
            items = [str(item).strip() for item in value if str(item).strip()]
        else:
            raise ValueError("Interests must be a list or comma-separated string.")
        if not items:
            return ["Cultural Sightseeing", "Local Cuisine"]
        # Deduplicate preserving order
        seen: set[str] = set()
        unique: list[str] = []
        for item in items:
            low = item.lower()
            if low not in seen:
                seen.add(low)
                unique.append(item[:60])
        return unique[:12]

    @model_validator(mode="after")
    def validate_dates(self) -> "TripPreferences":
        if self.return_date < self.departure_date:
            raise ValueError("Return date cannot be earlier than departure date.")
        days = (self.return_date - self.departure_date).days + 1
        if days > Config.MAX_TRIP_DAYS:
            raise ValueError(
                f"Trip duration is {days} days, exceeding the maximum supported length of {Config.MAX_TRIP_DAYS} days."
            )
        return self

    @property
    def trip_days(self) -> int:
        return (self.return_date - self.departure_date).days + 1

    @property
    def nights(self) -> int:
        return max(0, (self.return_date - self.departure_date).days)

    @property
    def date_list(self) -> list[str]:
        return [
            (self.departure_date + timedelta(days=offset)).isoformat()
            for offset in range(self.trip_days)
        ]

    @property
    def currency_symbol(self) -> str:
        return CURRENCY_SYMBOLS.get(self.currency, f"{self.currency} ")

    def to_serializable_dict(self) -> dict[str, Any]:
        """Return JSON-friendly dictionary including computed trip_days and nights."""
        data = self.model_dump()
        data["departure_date"] = self.departure_date.isoformat()
        data["return_date"] = self.return_date.isoformat()
        data["trip_days"] = self.trip_days
        data["nights"] = self.nights
        data["date_list"] = self.date_list
        data["currency_symbol"] = self.currency_symbol
        return data


# ---------------------------------------------------------------------------
# Agent 1: Destination Agent Schemas
# ---------------------------------------------------------------------------

class DestinationRecommendation(BaseModel):
    name: str = Field(..., min_length=2, max_length=150)
    country_or_region: str = Field(..., min_length=2, max_length=120)
    climate_tag: str = Field(
        default="Cultural",
        max_length=60,
        description="Short visual category such as Coastal, Alpine, Cultural, Tropical, Heritage, or Urban.",
    )
    description: str = Field(..., min_length=15, max_length=1200)
    recommended_attractions: list[str] = Field(..., min_length=2, max_length=10)
    best_time_to_visit: str = Field(..., min_length=4, max_length=300)
    reason_for_recommendation: str = Field(..., min_length=10, max_length=800)


class DestinationAIResponse(BaseModel):
    """Schema requested directly from Gemini for Agent 1."""

    destinations: list[DestinationRecommendation] = Field(..., min_length=1, max_length=4)
    seasonal_notes: str = Field(..., min_length=5, max_length=800)


class DestinationAgentOutput(BaseModel):
    primary_destination: DestinationRecommendation
    destinations: list[DestinationRecommendation]
    seasonal_notes: str
    mode: Literal["live", "demo"] = "live"


# ---------------------------------------------------------------------------
# Agent 2: Budget Agent Schemas
# ---------------------------------------------------------------------------

class BudgetAIUnitRates(BaseModel):
    """Unit cost assumptions returned by AI; totals are strictly computed in Python."""

    transport_per_traveler: float = Field(..., ge=0)
    accommodation_per_night: float = Field(..., ge=0)
    food_per_traveler_per_day: float = Field(..., ge=0)
    activities_per_traveler_per_day: float = Field(..., ge=0)
    miscellaneous_per_traveler: float = Field(..., ge=0)
    cost_saving_suggestions: list[str] = Field(..., min_length=2, max_length=8)
    budget_friendly_alternatives: list[str] = Field(..., min_length=1, max_length=6)
    assumptions_note: str = Field(..., min_length=10, max_length=800)


class BudgetCategoryItem(BaseModel):
    category: str
    amount: float
    percentage: float
    formula_explanation: str


class BudgetAgentOutput(BaseModel):
    currency: str
    currency_symbol: str
    user_budget: float
    trip_days: int
    nights: int
    travelers: int
    unit_rates: BudgetAIUnitRates
    transportation_estimate: float
    accommodation_estimate: float
    food_estimate: float
    activities_estimate: float
    miscellaneous_estimate: float
    total_estimated_cost: float
    remaining_budget: float
    budget_status: Literal["under_budget", "on_budget", "over_budget"]
    per_person_cost: float
    daily_average_cost: float
    category_breakdown: list[BudgetCategoryItem]
    cost_saving_suggestions: list[str]
    budget_friendly_alternatives: list[str]
    assumptions_note: str
    mode: Literal["live", "demo"] = "live"


# ---------------------------------------------------------------------------
# Agent 3: Hotel Agent Schemas
# ---------------------------------------------------------------------------

class HotelRecommendation(BaseModel):
    name: str = Field(..., min_length=2, max_length=150)
    location: str = Field(..., min_length=2, max_length=180)
    estimated_price_range: str = Field(..., min_length=3, max_length=120)
    estimated_min_nightly: float = Field(..., ge=0)
    estimated_max_nightly: float = Field(..., ge=0)
    accommodation_type: str = Field(..., min_length=2, max_length=80)
    key_features: list[str] = Field(..., min_length=2, max_length=8)
    reason_for_recommendation: str = Field(..., min_length=10, max_length=700)
    verification_disclaimer: str = Field(
        default="Estimate only — live room availability, pricing, and ratings are not verified in real time.",
        max_length=300,
    )

    @model_validator(mode="after")
    def validate_price_bounds(self) -> "HotelRecommendation":
        if self.estimated_max_nightly < self.estimated_min_nightly:
            self.estimated_max_nightly = self.estimated_min_nightly
        return self


class HotelAIResponse(BaseModel):
    """Schema requested directly from Gemini for Agent 3."""

    recommendations: list[HotelRecommendation] = Field(..., min_length=2, max_length=5)
    booking_guidance: str = Field(..., min_length=10, max_length=600)


class HotelAgentOutput(BaseModel):
    destination: str
    currency: str
    recommendations: list[HotelRecommendation]
    general_disclaimer: str
    booking_guidance: str
    mode: Literal["live", "demo"] = "live"


# ---------------------------------------------------------------------------
# Agent 4: Itinerary Agent Schemas
# ---------------------------------------------------------------------------

class DayPlan(BaseModel):
    day_number: int = Field(..., ge=1, le=30)
    date: str = Field(..., min_length=4, max_length=30)
    theme: str = Field(..., min_length=3, max_length=160)
    morning_activities: list[str] = Field(..., min_length=1, max_length=5)
    afternoon_activities: list[str] = Field(..., min_length=1, max_length=5)
    evening_activities: list[str] = Field(..., min_length=1, max_length=5)
    food_suggestions: list[str] = Field(..., min_length=1, max_length=5)
    travel_tips: list[str] = Field(..., min_length=1, max_length=5)
    relaxation_note: str = Field(
        default="Leave buffer time between stops for unhurried strolling or cafe rest.",
        max_length=300,
    )


class ItineraryAIResponse(BaseModel):
    """Schema requested directly from Gemini for Agent 4."""

    pacing_summary: str = Field(..., min_length=10, max_length=600)
    days: list[DayPlan] = Field(..., min_length=1, max_length=21)
    general_travel_tips: list[str] = Field(..., min_length=2, max_length=8)


class ItineraryAgentOutput(BaseModel):
    destination: str
    total_days: int
    pacing_summary: str
    days: list[DayPlan]
    general_travel_tips: list[str]
    mode: Literal["live", "demo"] = "live"


# ---------------------------------------------------------------------------
# Agent 5: Coordinator Agent & Complete Plan Schemas
# ---------------------------------------------------------------------------

class AgentExecutionStatus(BaseModel):
    agent_key: Literal["coordinator", "destination", "budget", "hotel", "itinerary"]
    agent_name: str
    responsibility: str
    status: Literal["waiting", "processing", "completed", "failed"]
    preview: str = ""
    error: str | None = None
    started_at: str | None = None
    completed_at: str | None = None
    duration_ms: int | None = None


class ConflictItem(BaseModel):
    severity: Literal["info", "warning", "critical"]
    area: str
    message: str
    resolution: str


class CompleteTravelPlan(BaseModel):
    plan_status: Literal["completed", "partial", "failed"]
    mode: Literal["live", "demo"]
    mode_notice: str
    selected_destination: str
    executive_summary: str
    preferences: dict[str, Any]
    destinations: DestinationAgentOutput | None = None
    budget: BudgetAgentOutput | None = None
    hotels: HotelAgentOutput | None = None
    itinerary: ItineraryAgentOutput | None = None
    conflicts_detected: list[ConflictItem] = Field(default_factory=list)
    coordinator_notes: list[str] = Field(default_factory=list)
    agent_statuses: list[AgentExecutionStatus] = Field(default_factory=list)
    failed_agents: list[str] = Field(default_factory=list)
    generated_at: str


def validate_trip_input(payload: dict[str, Any]) -> TripPreferences:
    """Validate raw JSON or form input into a clean TripPreferences model."""
    return TripPreferences.model_validate(payload)
