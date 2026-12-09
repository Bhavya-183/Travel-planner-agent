"""Agent 4: Itinerary Agent — Builds balanced, geographically logical day-wise itineraries."""

from __future__ import annotations

from prompts.agent_prompts import ITINERARY_SYSTEM_PROMPT, build_itinerary_prompt
from services.gemini_service import GeminiService
from services.validation_service import (
    DayPlan,
    ItineraryAIResponse,
    ItineraryAgentOutput,
    TripPreferences,
)


class ItineraryAgent:
    """Agent 4: Crafts unhurried morning/afternoon/evening plans matched to exact trip dates."""

    agent_key = "itinerary"
    agent_name = "Itinerary Agent"
    responsibility = "Designs balanced day-by-day itineraries with morning, afternoon, evening, and meal pacing."

    def __init__(self, gemini_service: GeminiService | None = None) -> None:
        self.gemini = gemini_service or GeminiService()

    def run(
        self,
        preferences: TripPreferences,
        destination_name: str | None = None,
        attractions: list[str] | None = None,
    ) -> ItineraryAgentOutput:
        """Generate and normalize a day-by-day itinerary covering every date in the trip."""
        target = destination_name or preferences.destination_preference
        sight_list = attractions or [
            f"{target} Historic Quarter",
            f"{target} Central Cultural Museum",
            f"{target} Artisan Market & Promenade",
        ]

        if self.gemini.is_demo_mode:
            return self._generate_demo_output(preferences, target, sight_list)

        user_prompt = build_itinerary_prompt(preferences, target, sight_list)
        ai_result = self.gemini.generate_structured_json(
            system_prompt=ITINERARY_SYSTEM_PROMPT,
            user_prompt=user_prompt,
            response_schema=ItineraryAIResponse,
            temperature=0.45,
        )

        normalized_days = self._align_days_with_dates(ai_result.days, preferences, target)
        return ItineraryAgentOutput(
            destination=target,
            total_days=preferences.trip_days,
            pacing_summary=ai_result.pacing_summary,
            days=normalized_days,
            general_travel_tips=ai_result.general_travel_tips,
            mode="live",
        )

    @staticmethod
    def _align_days_with_dates(
        days: list[DayPlan],
        preferences: TripPreferences,
        destination: str,
    ) -> list[DayPlan]:
        """Ensure returned days match exact day_number 1..N and exact ISO date strings."""
        expected_dates = preferences.date_list
        aligned: list[DayPlan] = []
        for idx, iso_date in enumerate(expected_dates):
            if idx < len(days):
                day = days[idx].model_copy(update={"day_number": idx + 1, "date": iso_date})
            else:
                day = DayPlan(
                    day_number=idx + 1,
                    date=iso_date,
                    theme=f"Flexible Exploration & Departure Prep in {destination}",
                    morning_activities=[f"Unhurried neighborhood stroll and local coffee in {destination}"],
                    afternoon_activities=["Revisit a favorite district, gallery, or souvenir atelier"],
                    evening_activities=["Final scenic promenade walk and farewell dinner"],
                    food_suggestions=["Local bakery breakfast", "Regional seasonal tasting dinner"],
                    travel_tips=["Verify check-out times and airport/rail transfer schedules ahead of time."],
                    relaxation_note="Keep the schedule open so departure logistics stay stress-free.",
                )
            aligned.append(day)
        return aligned

    def _generate_demo_output(
        self,
        prefs: TripPreferences,
        destination: str,
        attractions: list[str],
    ) -> ItineraryAgentOutput:
        """Create a tailored Demo Mode itinerary covering exact trip dates without overcrowding."""
        days: list[DayPlan] = []
        date_list = prefs.date_list
        total = len(date_list)
        primary_interest = prefs.interests[0] if prefs.interests else "Culture & Sightseeing"
        secondary_interest = prefs.interests[1] if len(prefs.interests) > 1 else "Local Food"

        for idx, iso_date in enumerate(date_list):
            day_num = idx + 1
            sight_a = attractions[idx % len(attractions)]
            sight_b = attractions[(idx + 1) % len(attractions)]

            if day_num == 1:
                theme = f"Arrival from {prefs.starting_location} & Gentle Orientation"
                morning = [
                    f"Arrive in {destination}, settle into your accommodation, and refresh.",
                    "Take an easy orientation stroll through the surrounding neighborhood.",
                ]
                afternoon = [
                    f"Visit {sight_a} at a relaxed pace without tight timed entry pressure.",
                    f"Stop at a nearby café to soak in local street life ({primary_interest}).",
                ]
                evening = [
                    "Sunset viewpoint stroll along the main promenade or historic square.",
                    "Early welcoming dinner featuring signature regional dishes.",
                ]
                tips = [
                    "Keep Day 1 intentionally light to absorb transit time from " + prefs.starting_location + ".",
                    "Pick up local transit cards or eSIM connectivity near your stay.",
                ]
                relaxation = "Pause mid-afternoon for coffee or tea before evening dining."
            elif day_num == total and total > 1:
                theme = f"Slow Morning, Market Finds & Return to {prefs.starting_location}"
                morning = [
                    "Enjoy an unhurried breakfast at a neighborhood bakery.",
                    f"Browse local artisan shops or revisit {sight_b} for morning light photos.",
                ]
                afternoon = [
                    "Collect luggage from accommodation and head comfortably to departure station/airport.",
                    f"Begin return journey toward {prefs.starting_location}.",
                ]
                evening = [
                    "Arrive home / complete evening transit smoothly.",
                ]
                tips = [
                    "Leave a 90-minute buffer before intercity departures.",
                    "Pack fragile local crafts in carry-on luggage.",
                ]
                relaxation = "Avoid booking timed museums on departure day to eliminate rush."
            else:
                theme = f"{primary_interest} & {secondary_interest} Discovery — Cluster {day_num - 1}"
                morning = [
                    f"Early start at {sight_a} while crowds and morning temperatures are mildest.",
                    f"Explore adjacent heritage lanes focused on {primary_interest.lower()}.",
                ]
                afternoon = [
                    f"Short local transit hop to {sight_b} within the same geographic quadrant.",
                    "Mid-afternoon gallery, garden, or waterfront bench break.",
                ]
                evening = [
                    f"Golden-hour walk followed by neighborhood dining tailored to {secondary_interest.lower()}.",
                ]
                tips = [
                    "Group morning and afternoon stops in the same district to minimize cross-city transit.",
                    "Check weekday opening hours or advance timed-entry windows the night before.",
                ]
                relaxation = "Reserve 1.5 hours between lunch and afternoon sightseeing to recharge."

            days.append(
                DayPlan(
                    day_number=day_num,
                    date=iso_date,
                    theme=f"[Demo Sample] {theme}",
                    morning_activities=morning,
                    afternoon_activities=afternoon,
                    evening_activities=evening,
                    food_suggestions=[
                        f"Regional breakfast pastry & coffee near {destination} center",
                        f"Midday neighborhood bistro or market stall tasting",
                        f"Evening specialty restaurant highlighting {destination} cuisine",
                    ],
                    travel_tips=tips,
                    relaxation_note=relaxation,
                )
            )

        return ItineraryAgentOutput(
            destination=destination,
            total_days=total,
            pacing_summary=(
                f"[DEMO MODE] Balanced {total}-day itinerary for {prefs.travelers} traveler(s) in {destination}, "
                "clustered by district with lighter arrival/departure buffers."
            ),
            days=days,
            general_travel_tips=[
                f"Carry comfortable walking shoes and a light weather layer for {destination}.",
                "Confirm landmark opening days (many museums close Mondays or Tuesdays).",
                "Keep digital + offline copies of transport tickets and lodging addresses.",
            ],
            mode="demo",
        )
