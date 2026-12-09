"""Agent 1: Destination Agent — Recommends tailored destinations, attractions, and seasonal fit."""

from __future__ import annotations

from prompts.agent_prompts import DESTINATION_SYSTEM_PROMPT, build_destination_prompt
from services.gemini_service import GeminiService
from services.validation_service import (
    DestinationAIResponse,
    DestinationAgentOutput,
    DestinationRecommendation,
    TripPreferences,
)

# Curated fallback sample destinations used strictly in clearly labelled Demo Mode
_DEMO_CATALOG: list[dict] = [
    {
        "keywords": ["japan", "kyoto", "tokyo", "osaka", "temple", "culture", "heritage", "asia"],
        "name": "Kyoto, Japan",
        "country_or_region": "Kansai Region, Japan",
        "climate_tag": "Heritage",
        "description": (
            "Japan's cultural heartland pairs centuries-old wooden shrines, bamboo groves, and lantern-lit "
            "machiyas with refined seasonal cuisine and tranquil moss gardens."
        ),
        "recommended_attractions": [
            "Fushimi Inari Taisha (early morning trail)",
            "Arashiyama Bamboo Grove & Tenryu-ji",
            "Gion Historic District & Shirakawa Canal",
            "Kiyomizu-dera & Higashiyama Lanes",
            "Nishiki Market Culinary Arcade",
        ],
        "best_time_to_visit": "March–May (cherry blossoms) and October–November (autumn foliage); pleasant year-round cultural access.",
    },
    {
        "keywords": ["europe", "portugal", "lisbon", "coastal", "sea", "food", "gastronomy", "wine"],
        "name": "Lisbon, Portugal",
        "country_or_region": "Lisboa Region, Portugal",
        "climate_tag": "Coastal",
        "description": (
            "Sun-drenched limestone hills overlooking the Tagus River, celebrated for vintage trams, "
            "tiled facades, Atlantic breezes, and approachable world-class seafood."
        ),
        "recommended_attractions": [
            "Alfama Quarter & Castelo de São Jorge",
            "Belém Tower & Jerónimos Monastery",
            "Miradouro de Santa Catarina Sunset Overlook",
            "LX Factory Creative Market",
            "Day trip to Sintra's Pena Palace",
        ],
        "best_time_to_visit": "April–June and September–October offer mild sun and lighter crowds; winter stays mild compared with northern Europe.",
    },
    {
        "keywords": ["india", "goa", "kerala", "jaipur", "udaipur", "beach", "relax", "tropical"],
        "name": "Udaipur & Lake Pichola, India",
        "country_or_region": "Rajasthan, India",
        "climate_tag": "Heritage",
        "description": (
            "Known as the City of Lakes, Udaipur blends shimmering waterfront palaces, marble courtyards, "
            "and Aravalli hillside views with vibrant Rajasthani craft and cuisine."
        ),
        "recommended_attractions": [
            "City Palace Museum Complex",
            "Sunset Boat Ride on Lake Pichola",
            "Jagdish Temple & Old City Bazaars",
            "Saheliyon-ki-Bari Gardens",
            "Sajjangarh Monsoon Palace Panorama",
        ],
        "best_time_to_visit": "October–March provides crisp, dry weather; summer months (April–June) can be very hot.",
    },
    {
        "keywords": ["mountain", "alps", "swiss", "switzerland", "hiking", "nature", "alpine", "adventure"],
        "name": "Interlaken & Lauterbrunnen, Switzerland",
        "country_or_region": "Bernese Oberland, Switzerland",
        "climate_tag": "Alpine",
        "description": (
            "Framed by twin turquoise glacial lakes and towering 4,000-meter peaks, this valley is an "
            "effortless base for scenic mountain railways, waterfall walks, and alpine serenity."
        ),
        "recommended_attractions": [
            "Lauterbrunnen Valley & Staubbach Falls",
            "Harder Kulm Panoramic Ridge",
            "Lake Brienz Ferry Cruise",
            "Grindelwald First Cliff Walk",
            "Wengen Car-Free Alpine Village",
        ],
        "best_time_to_visit": "June–September for high mountain trails; December–March for snow sports and winter scenery.",
    },
    {
        "keywords": ["paris", "france", "art", "museum", "romance", "architecture", "city", "urban"],
        "name": "Paris, France",
        "country_or_region": "Île-de-France, France",
        "climate_tag": "Urban",
        "description": (
            "Walkable boulevards, riverside bookstalls, world-renowned art collections, and neighborhood "
            "boulangeries make Paris endlessly rewarding for thoughtful slow travel."
        ),
        "recommended_attractions": [
            "Musée d'Orsay & Seine River Promenade",
            "Le Marais & Place des Vosges",
            "Louvre Courtyards & Tuileries Garden",
            "Montmartre Hilltop & Sacré-Cœur",
            "Canal Saint-Martin Evening Walk",
        ],
        "best_time_to_visit": "April–June and September–October balance pleasant café weather with moderate museum queues.",
    },
    {
        "keywords": ["bali", "island", "indonesia", "wellness", "spa", "tropical", "nature", "yoga"],
        "name": "Ubud & Coastal Bali, Indonesia",
        "country_or_region": "Bali, Indonesia",
        "climate_tag": "Tropical",
        "description": (
            "Lush terraced rice paddies, volcanic highlands, artisan craft villages, and tranquil wellness "
            "sanctuaries paired with easy access to warm Indian Ocean cliffs."
        ),
        "recommended_attractions": [
            "Tegallalang Rice Terraces at Dawn",
            "Campuhan Ridge Walk",
            "Tirta Empul Water Temple",
            "Ubud Art Market & Sacred Monkey Forest",
            "Uluwatu Cliffside Sunset",
        ],
        "best_time_to_visit": "May–September is the dry season with lower humidity; November–March brings tropical afternoon showers.",
    },
]


class DestinationAgent:
    """Agent 1: Understands traveler preferences and proposes matched destinations."""

    agent_key = "destination"
    agent_name = "Destination Agent"
    responsibility = "Matches traveler interests and dates to ideal destinations and signature sights."

    def __init__(self, gemini_service: GeminiService | None = None) -> None:
        self.gemini = gemini_service or GeminiService()

    def run(self, preferences: TripPreferences) -> DestinationAgentOutput:
        """Analyze preferences and return validated destination recommendations."""
        if self.gemini.is_demo_mode:
            return self._generate_demo_output(preferences)

        user_prompt = build_destination_prompt(preferences)
        ai_result = self.gemini.generate_structured_json(
            system_prompt=DESTINATION_SYSTEM_PROMPT,
            user_prompt=user_prompt,
            response_schema=DestinationAIResponse,
            temperature=0.4,
        )
        return DestinationAgentOutput(
            primary_destination=ai_result.destinations[0],
            destinations=ai_result.destinations,
            seasonal_notes=ai_result.seasonal_notes,
            mode="live",
        )

    def _generate_demo_output(self, prefs: TripPreferences) -> DestinationAgentOutput:
        """Generate deterministic, clearly labelled Demo Mode recommendations matched to user inputs."""
        query_text = f"{prefs.destination_preference} {' '.join(prefs.interests)}".lower()

        scored: list[tuple[int, dict]] = []
        for entry in _DEMO_CATALOG:
            score = sum(2 if kw in prefs.destination_preference.lower() else 1 for kw in entry["keywords"] if kw in query_text)
            scored.append((score, entry))
        scored.sort(key=lambda item: item[0], reverse=True)

        top_score = scored[0][0]
        picks = [item[1] for item in scored[:3]]

        interests_str = ", ".join(prefs.interests[:3])
        recommendations: list[DestinationRecommendation] = []

        # If the user entered a specific destination not matching catalog keywords strongly, honor their exact input cleanly!
        if top_score < 2 and len(prefs.destination_preference.strip()) >= 3:
            user_dest = prefs.destination_preference.strip().title()
            recommendations.append(
                DestinationRecommendation(
                    name=user_dest,
                    country_or_region="User-Specified Destination",
                    climate_tag="Cultural",
                    description=(
                        f"[Demo Sample] {user_dest} offers an engaging mix of local neighborhoods, culinary spots, "
                        f"and landmark districts tailored to a {prefs.trip_days}-day journey from {prefs.starting_location}."
                    ),
                    recommended_attractions=[
                        f"{user_dest} Historic Center & Walking Quarter",
                        f"Signature Museum & Cultural Pavilion in {user_dest}",
                        "Central Artisan Food Market",
                        "Scenic Waterfront or Panoramic Overlook",
                        "Local Botanical Park & Heritage Promenade",
                    ],
                    best_time_to_visit="Seasonal suitability varies by region; confirm local climate forecasts closer to your departure date.",
                    reason_for_recommendation=(
                        f"Directly matches your chosen destination '{prefs.destination_preference}' and supports "
                        f"your interests ({interests_str}) for {prefs.travelers} traveler(s)."
                    ),
                )
            )
            picks = picks[:2]

        for entry in picks:
            recommendations.append(
                DestinationRecommendation(
                    name=entry["name"],
                    country_or_region=entry["country_or_region"],
                    climate_tag=entry["climate_tag"],
                    description=f"[Demo Sample] {entry['description']}",
                    recommended_attractions=entry["recommended_attractions"],
                    best_time_to_visit=entry["best_time_to_visit"],
                    reason_for_recommendation=(
                        f"Aligns strongly with {interests_str} over {prefs.trip_days} days from {prefs.starting_location} "
                        f"within a planned {prefs.currency} {prefs.budget:,.0f} budget."
                    ),
                )
            )

        recommendations = recommendations[:3]
        month_label = prefs.departure_date.strftime("%B %Y")
        return DestinationAgentOutput(
            primary_destination=recommendations[0],
            destinations=recommendations,
            seasonal_notes=(
                f"[DEMO MODE] Travel window {prefs.departure_date.isoformat()} to {prefs.return_date.isoformat()} "
                f"({month_label}) evaluated with sample seasonal guidance. Connect a Gemini API key for live climate analysis."
            ),
            mode="demo",
        )
