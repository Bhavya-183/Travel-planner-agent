"""Agent 2: Budget Agent — Estimates category unit rates and computes all totals strictly in Python."""

from __future__ import annotations

import math

from prompts.agent_prompts import BUDGET_SYSTEM_PROMPT, build_budget_prompt
from services.gemini_service import GeminiService
from services.validation_service import (
    BudgetAIUnitRates,
    BudgetAgentOutput,
    BudgetCategoryItem,
    TripPreferences,
)

# Approximate relative exchange multipliers from 1 USD for realistic Demo Mode scaling
_DEMO_CURRENCY_RATES: dict[str, float] = {
    "USD": 1.0,
    "EUR": 0.92,
    "GBP": 0.79,
    "INR": 84.0,
    "JPY": 152.0,
    "AUD": 1.54,
    "CAD": 1.38,
    "SGD": 1.34,
}


class BudgetAgent:
    """Agent 2: Estimates expenses and performs all arithmetic deterministically in Python."""

    agent_key = "budget"
    agent_name = "Budget Agent"
    responsibility = "Calculates transportation, lodging, food, and activity budgets using deterministic math."

    def __init__(self, gemini_service: GeminiService | None = None) -> None:
        self.gemini = gemini_service or GeminiService()

    def run(
        self,
        preferences: TripPreferences,
        destination_name: str | None = None,
    ) -> BudgetAgentOutput:
        """Generate unit estimates (via Gemini or Demo Mode) and compute all totals in Python."""
        target = destination_name or preferences.destination_preference
        if self.gemini.is_demo_mode:
            unit_rates = self._generate_demo_unit_rates(preferences, target)
            mode = "demo"
        else:
            user_prompt = build_budget_prompt(preferences, target)
            unit_rates = self.gemini.generate_structured_json(
                system_prompt=BUDGET_SYSTEM_PROMPT,
                user_prompt=user_prompt,
                response_schema=BudgetAIUnitRates,
                temperature=0.25,
            )
            mode = "live"

        return self.calculate_totals(unit_rates=unit_rates, preferences=preferences, mode=mode)

    @staticmethod
    def calculate_totals(
        *,
        unit_rates: BudgetAIUnitRates,
        preferences: TripPreferences,
        mode: str = "live",
    ) -> BudgetAgentOutput:
        """Pure Python deterministic arithmetic for every budget category and comparison metric."""
        travelers = preferences.travelers
        trip_days = preferences.trip_days
        nights = preferences.nights
        sym = preferences.currency_symbol

        transportation_estimate = round(unit_rates.transport_per_traveler * travelers, 2)
        accommodation_estimate = round(unit_rates.accommodation_per_night * nights, 2) if nights > 0 else 0.0
        food_estimate = round(unit_rates.food_per_traveler_per_day * travelers * trip_days, 2)
        activities_estimate = round(unit_rates.activities_per_traveler_per_day * travelers * trip_days, 2)
        miscellaneous_estimate = round(unit_rates.miscellaneous_per_traveler * travelers, 2)

        total_estimated_cost = round(
            transportation_estimate
            + accommodation_estimate
            + food_estimate
            + activities_estimate
            + miscellaneous_estimate,
            2,
        )
        remaining_budget = round(preferences.budget - total_estimated_cost, 2)

        tolerance = max(1.0, preferences.budget * 0.03)
        if remaining_budget > tolerance:
            budget_status = "under_budget"
        elif remaining_budget < -tolerance:
            budget_status = "over_budget"
        else:
            budget_status = "on_budget"

        per_person_cost = round(total_estimated_cost / travelers, 2)
        daily_average_cost = round(total_estimated_cost / trip_days, 2)

        denom = total_estimated_cost if total_estimated_cost > 0 else 1.0
        category_breakdown = [
            BudgetCategoryItem(
                category="Transportation",
                amount=transportation_estimate,
                percentage=round((transportation_estimate / denom) * 100, 1),
                formula_explanation=(
                    f"{sym}{unit_rates.transport_per_traveler:,.2f}/traveler × {travelers} traveler(s)"
                ),
            ),
            BudgetCategoryItem(
                category="Accommodation",
                amount=accommodation_estimate,
                percentage=round((accommodation_estimate / denom) * 100, 1),
                formula_explanation=(
                    f"{sym}{unit_rates.accommodation_per_night:,.2f}/night × {nights} night(s)"
                ),
            ),
            BudgetCategoryItem(
                category="Food & Dining",
                amount=food_estimate,
                percentage=round((food_estimate / denom) * 100, 1),
                formula_explanation=(
                    f"{sym}{unit_rates.food_per_traveler_per_day:,.2f}/day × {travelers} traveler(s) × {trip_days} day(s)"
                ),
            ),
            BudgetCategoryItem(
                category="Activities & Sightseeing",
                amount=activities_estimate,
                percentage=round((activities_estimate / denom) * 100, 1),
                formula_explanation=(
                    f"{sym}{unit_rates.activities_per_traveler_per_day:,.2f}/day × {travelers} traveler(s) × {trip_days} day(s)"
                ),
            ),
            BudgetCategoryItem(
                category="Miscellaneous & Buffer",
                amount=miscellaneous_estimate,
                percentage=round((miscellaneous_estimate / denom) * 100, 1),
                formula_explanation=(
                    f"{sym}{unit_rates.miscellaneous_per_traveler:,.2f}/traveler × {travelers} traveler(s)"
                ),
            ),
        ]

        return BudgetAgentOutput(
            currency=preferences.currency,
            currency_symbol=sym,
            user_budget=round(preferences.budget, 2),
            trip_days=trip_days,
            nights=nights,
            travelers=travelers,
            unit_rates=unit_rates,
            transportation_estimate=transportation_estimate,
            accommodation_estimate=accommodation_estimate,
            food_estimate=food_estimate,
            activities_estimate=activities_estimate,
            miscellaneous_estimate=miscellaneous_estimate,
            total_estimated_cost=total_estimated_cost,
            remaining_budget=remaining_budget,
            budget_status=budget_status,
            per_person_cost=per_person_cost,
            daily_average_cost=daily_average_cost,
            category_breakdown=category_breakdown,
            cost_saving_suggestions=unit_rates.cost_saving_suggestions,
            budget_friendly_alternatives=unit_rates.budget_friendly_alternatives,
            assumptions_note=unit_rates.assumptions_note,
            mode="demo" if mode == "demo" else "live",
        )

    def _generate_demo_unit_rates(self, prefs: TripPreferences, destination: str) -> BudgetAIUnitRates:
        """Produce realistic Demo Mode unit rates in the chosen currency."""
        fx = _DEMO_CURRENCY_RATES.get(prefs.currency, 1.0)
        rooms = max(1, math.ceil(prefs.travelers / 2))

        # Baseline realistic mid-tier USD rates adapted gently toward budget tier without faking affordability
        budget_usd = prefs.budget / fx
        per_person_day_usd = budget_usd / max(1, prefs.travelers * prefs.trip_days)

        if per_person_day_usd < 120:
            tier_factor = 0.72
        elif per_person_day_usd > 380:
            tier_factor = 1.35
        else:
            tier_factor = 1.0

        transport_per_traveler = round(260.0 * tier_factor * fx, 2)
        accommodation_per_night = round(145.0 * tier_factor * rooms * fx, 2) if prefs.nights > 0 else 0.0
        food_per_traveler_per_day = round(55.0 * tier_factor * fx, 2)
        activities_per_traveler_per_day = round(38.0 * tier_factor * fx, 2)
        miscellaneous_per_traveler = round(65.0 * tier_factor * fx, 2)

        return BudgetAIUnitRates(
            transport_per_traveler=transport_per_traveler,
            accommodation_per_night=accommodation_per_night,
            food_per_traveler_per_day=food_per_traveler_per_day,
            activities_per_traveler_per_day=activities_per_traveler_per_day,
            miscellaneous_per_traveler=miscellaneous_per_traveler,
            cost_saving_suggestions=[
                f"Book intercity rail or flights from {prefs.starting_location} to {destination} mid-week to reduce transit fares.",
                "Choose neighborhood breakfast bakeries and lunch set menus rather than sit-down tourist-corridor dinners.",
                "Use multi-day municipal transit passes and bundled museum cards instead of single rides and tickets.",
                "Stay one transit stop outside the busiest landmark plaza to lower nightly lodging rates by 15–25%.",
            ],
            budget_friendly_alternatives=[
                "Replace private guided half-day tours with curated self-guided walking routes and audio guides.",
                "Consider a boutique guesthouse or serviced apartment with kitchenette access for longer stays.",
            ],
            assumptions_note=(
                f"[DEMO MODE] Sample planning unit rates in {prefs.currency} assuming {rooms} room(s) for "
                f"{prefs.travelers} traveler(s) over {prefs.trip_days} days / {prefs.nights} nights. "
                "All totals below are computed deterministically in Python."
            ),
        )
