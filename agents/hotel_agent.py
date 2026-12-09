"""Agent 3: Hotel Agent — Recommends accommodations with strict estimate-only integrity disclaimers."""

from __future__ import annotations

import math

from prompts.agent_prompts import HOTEL_SYSTEM_PROMPT, build_hotel_prompt
from services.gemini_service import GeminiService
from services.validation_service import (
    HotelAIResponse,
    HotelAgentOutput,
    HotelRecommendation,
    TripPreferences,
)


class HotelAgent:
    """Agent 3: Recommends stay profiles and neighborhoods without inventing live availability or ratings."""

    agent_key = "hotel"
    agent_name = "Hotel Agent"
    responsibility = "Recommends tailored neighborhoods and stay categories with transparent price estimates."

    GENERAL_DISCLAIMER = (
        "Important Integrity Notice: All accommodation prices are unverified seasonal planning estimates. "
        "TravelMind AI does not fabricate real-time room availability, star ratings, guest review scores, or booking confirmations."
    )

    def __init__(self, gemini_service: GeminiService | None = None) -> None:
        self.gemini = gemini_service or GeminiService()

    def run(
        self,
        preferences: TripPreferences,
        destination_name: str | None = None,
    ) -> HotelAgentOutput:
        """Return validated accommodation recommendations for the selected destination."""
        target = destination_name or preferences.destination_preference
        if self.gemini.is_demo_mode:
            return self._generate_demo_output(preferences, target)

        user_prompt = build_hotel_prompt(preferences, target)
        ai_result = self.gemini.generate_structured_json(
            system_prompt=HOTEL_SYSTEM_PROMPT,
            user_prompt=user_prompt,
            response_schema=HotelAIResponse,
            temperature=0.35,
        )
        return HotelAgentOutput(
            destination=target,
            currency=preferences.currency,
            recommendations=ai_result.recommendations,
            general_disclaimer=self.GENERAL_DISCLAIMER,
            booking_guidance=ai_result.booking_guidance,
            mode="live",
        )

    def _generate_demo_output(self, prefs: TripPreferences, destination: str) -> HotelAgentOutput:
        """Create realistic Demo Mode accommodation tiers calibrated around the traveler budget."""
        sym = prefs.currency_symbol
        nights = max(1, prefs.nights)
        rooms = max(1, math.ceil(prefs.travelers / 2))
        nightly_target = max(40.0, (prefs.budget * 0.34) / nights)

        value_min = round(nightly_target * 0.65, 2)
        value_max = round(nightly_target * 0.88, 2)
        mid_min = round(nightly_target * 0.9, 2)
        mid_max = round(nightly_target * 1.15, 2)
        comfort_min = round(nightly_target * 1.18, 2)
        comfort_max = round(nightly_target * 1.5, 2)

        disclaimer = "Unverified sample estimate only — check live booking platforms for real-time rates and availability."

        recommendations = [
            HotelRecommendation(
                name=f"The Quarter Guesthouse & Courtyard ({destination})",
                location=f"Transit-Connected Historic Neighborhood, {destination}",
                estimated_price_range=f"Est. {sym}{value_min:,.0f}–{sym}{value_max:,.0f} / night ({rooms} room(s))",
                estimated_min_nightly=value_min,
                estimated_max_nightly=value_max,
                accommodation_type="Value Boutique Guesthouse",
                key_features=[
                    "Walkable neighborhood cafes and transit links",
                    "Quiet courtyard rooms suited to restful evenings",
                    "Flexible luggage storage on arrival/departure days",
                ],
                reason_for_recommendation=(
                    f"[Demo Sample] Preserves room in your {prefs.currency} {prefs.budget:,.0f} budget for dining and activities "
                    f"while keeping {prefs.travelers} traveler(s) close to core sights."
                ),
                verification_disclaimer=disclaimer,
            ),
            HotelRecommendation(
                name=f"Maison Horizon Central Suites ({destination})",
                location=f"Central Cultural District, {destination}",
                estimated_price_range=f"Est. {sym}{mid_min:,.0f}–{sym}{mid_max:,.0f} / night ({rooms} room(s))",
                estimated_min_nightly=mid_min,
                estimated_max_nightly=mid_max,
                accommodation_type="Central Boutique Hotel",
                key_features=[
                    "Direct walking proximity to signature landmarks",
                    "Thoughtful local design and complimentary breakfast option",
                    "24-hour front desk support for itinerary logistics",
                ],
                reason_for_recommendation=(
                    f"[Demo Sample] Balanced midpoint for {', '.join(prefs.interests[:2])}, minimizing daily commute time."
                ),
                verification_disclaimer=disclaimer,
            ),
            HotelRecommendation(
                name=f"Grand Terrace Residence ({destination})",
                location=f"Scenic Promenade / Heritage Quarter, {destination}",
                estimated_price_range=f"Est. {sym}{comfort_min:,.0f}–{sym}{comfort_max:,.0f} / night ({rooms} room(s))",
                estimated_min_nightly=comfort_min,
                estimated_max_nightly=comfort_max,
                accommodation_type="Comfort Heritage Stay / Residence",
                key_features=[
                    "Spacious multi-traveler suite layout",
                    "Panoramic terrace lounge for evening relaxation",
                    "Concierge-style local dining recommendations",
                ],
                reason_for_recommendation=(
                    "[Demo Sample] Ideal if you prioritize spacious comfort and serene evening atmosphere over lower nightly cost."
                ),
                verification_disclaimer=disclaimer,
            ),
        ]

        return HotelAgentOutput(
            destination=destination,
            currency=prefs.currency,
            recommendations=recommendations,
            general_disclaimer=f"[DEMO MODE] {self.GENERAL_DISCLAIMER}",
            booking_guidance=(
                f"[DEMO MODE] For {prefs.travelers} traveler(s) ({rooms} room(s) assumed) from "
                f"{prefs.departure_date.isoformat()} to {prefs.return_date.isoformat()}, compare refundable vs. "
                "advance-purchase rates across the historic and central transit zones."
            ),
            mode="demo",
        )
