"""Independent tests for all five AI agents, Python math determinism, and error propagation."""

from unittest.mock import MagicMock

from agents.budget_agent import BudgetAgent
from agents.coordinator_agent import CoordinatorAgent
from agents.destination_agent import DestinationAgent
from agents.hotel_agent import HotelAgent
from agents.itinerary_agent import ItineraryAgent
from services.gemini_service import GeminiService, GeminiServiceError
from services.validation_service import BudgetAIUnitRates, ItineraryAIResponse, validate_trip_input


def _sample_prefs(budget: float = 2500.0):
    return validate_trip_input(
        {
            "destination_preference": "Lisbon, Portugal",
            "starting_location": "London, UK",
            "departure_date": "2027-06-10",
            "return_date": "2027-06-13",
            "travelers": 2,
            "budget": budget,
            "currency": "EUR",
            "interests": ["Coastal", "Local Cuisine"],
        }
    )


def test_destination_agent_independent_demo():
    gemini = GeminiService(api_key="")
    agent = DestinationAgent(gemini)
    result = agent.run(_sample_prefs())
    assert result.mode == "demo"
    assert len(result.destinations) >= 2
    assert "Lisbon" in result.primary_destination.name


def test_budget_agent_uses_exact_python_arithmetic():
    prefs = _sample_prefs(budget=2000.0)  # 4 days, 3 nights, 2 travelers
    rates = BudgetAIUnitRates(
        transport_per_traveler=200.0,       # * 2 = 400.0
        accommodation_per_night=150.0,      # * 3 = 450.0
        food_per_traveler_per_day=50.0,     # * 2 * 4 = 400.0
        activities_per_traveler_per_day=25.0,  # * 2 * 4 = 200.0
        miscellaneous_per_traveler=75.0,    # * 2 = 150.0
        cost_saving_suggestions=["Book rail early", "Use city pass"],
        budget_friendly_alternatives=["Walking tours"],
        assumptions_note="Test deterministic unit rates.",
    )
    output = BudgetAgent.calculate_totals(unit_rates=rates, preferences=prefs, mode="live")
    assert output.transportation_estimate == 400.0
    assert output.accommodation_estimate == 450.0
    assert output.food_estimate == 400.0
    assert output.activities_estimate == 200.0
    assert output.miscellaneous_estimate == 150.0
    assert output.total_estimated_cost == 1600.0
    assert output.remaining_budget == 400.0
    assert output.budget_status == "under_budget"
    assert output.per_person_cost == 800.0
    assert output.daily_average_cost == 400.0


def test_hotel_agent_always_includes_estimate_disclaimer():
    gemini = GeminiService(api_key="")
    agent = HotelAgent(gemini)
    result = agent.run(_sample_prefs(), destination_name="Lisbon, Portugal")
    assert len(result.recommendations) == 3
    assert "estimate" in result.general_disclaimer.lower()
    for rec in result.recommendations:
        assert "estimate" in rec.verification_disclaimer.lower()


def test_itinerary_agent_matches_exact_dates():
    prefs = _sample_prefs()
    gemini = GeminiService(api_key="")
    agent = ItineraryAgent(gemini)
    result = agent.run(prefs, destination_name="Lisbon, Portugal", attractions=["Alfama", "Belém"])
    assert result.total_days == 4
    assert [d.date for d in result.days] == prefs.date_list
    assert [d.day_number for d in result.days] == [1, 2, 3, 4]


def test_coordinator_agent_orchestrates_and_emits_live_callbacks():
    prefs = _sample_prefs(budget=1800.0)
    gemini = GeminiService(api_key="")
    coordinator = CoordinatorAgent(gemini)
    snapshots = []
    plan = coordinator.run(prefs, status_callback=lambda s: snapshots.append(s))

    assert plan.mode == "demo"
    assert plan.plan_status == "completed"
    assert plan.failed_agents == []
    assert len(snapshots) >= 4
    final_statuses = {st.agent_key: st.status for st in plan.agent_statuses}
    assert all(status == "completed" for status in final_statuses.values())


def test_coordinator_surfaces_partial_failure_honestly_when_one_agent_fails():
    prefs = _sample_prefs(budget=2500.0)
    gemini = GeminiService(api_key="")
    coordinator = CoordinatorAgent(gemini)

    # Simulate Hotel Agent raising a Gemini error while others succeed
    coordinator.hotel_agent.run = MagicMock(side_effect=GeminiServiceError("Simulated API timeout"))
    plan = coordinator.run(prefs)

    assert plan.plan_status == "partial"
    assert "Hotel Agent" in plan.failed_agents
    hotel_status = next(st for st in plan.agent_statuses if st.agent_key == "hotel")
    assert hotel_status.status == "failed"
    assert "Simulated API timeout" in (hotel_status.error or "")
    assert any(c.area == "Hotel Agent" and c.severity == "critical" for c in plan.conflicts_detected)


def test_gemini_json_extractor_strips_markdown_fences():
    raw = 'Here is the JSON:\n```json\n{"hello": "world"}\n```'
    extracted = GeminiService.extract_json_text(raw)
    assert extracted == '{"hello": "world"}'


def test_live_mode_does_not_mask_api_failure_with_demo_data():
    service = GeminiService(api_key="AIzaFakeRealLookingTestKey123456")
    assert service.is_demo_mode is False

    # Mock the internal client so no external network call occurs
    mock_client = MagicMock()
    mock_client.models.generate_content.side_effect = RuntimeError("Network unreachable")
    service._client = mock_client

    coordinator = CoordinatorAgent(service)
    plan = coordinator.run(_sample_prefs())

    assert plan.mode == "live"
    assert plan.plan_status == "failed"
    assert len(plan.failed_agents) == 4
    assert all(
        st.status == "failed"
        for st in plan.agent_statuses
        if st.agent_key in {"destination", "budget", "hotel", "itinerary"}
    )


def test_live_mode_parses_structured_json_from_gemini_client():
    service = GeminiService(api_key="AIzaFakeRealLookingTestKey123456")
    mock_response = MagicMock()
    mock_response.text = """```json
    {
      "destinations": [
        {
          "name": "Kyoto, Japan",
          "country_or_region": "Kansai, Japan",
          "climate_tag": "Heritage",
          "description": "Historic temples, bamboo paths, and seasonal kaiseki dining.",
          "recommended_attractions": ["Fushimi Inari", "Arashiyama Bamboo Grove"],
          "best_time_to_visit": "Spring and autumn offer mild temperatures.",
          "reason_for_recommendation": "Matches cultural heritage and culinary interests."
        }
      ],
      "seasonal_notes": "Spring blossoms typically peak around late March to early April."
    }
    ```"""
    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = mock_response
    service._client = mock_client

    agent = DestinationAgent(service)
    result = agent.run(_sample_prefs())
    assert result.mode == "live"
    assert result.primary_destination.name == "Kyoto, Japan"


def test_clean_json_schema_removes_complex_constraints():
    schema = GeminiService.build_clean_json_schema(ItineraryAIResponse)
    serialized = str(schema)
    for forbidden in ("$defs", "$ref", "minLength", "maxLength", "minimum", "maximum", "minItems", "maxItems"):
        assert forbidden not in serialized
    assert "days" in schema["properties"]
    assert "morning_activities" in schema["properties"]["days"]["items"]["properties"]


def test_daily_quota_detection_distinguishes_short_rpm_bursts():
    rpm_burst_err = "429 RESOURCE_EXHAUSTED quotaMetric: generate_content_free_tier_requests retryDelay: '8s'"
    daily_err = "429 RESOURCE_EXHAUSTED quotaId: GenerateRequestsPerDayPerProjectPerModel-FreeTier retryDelay: '7699s'"
    assert GeminiService._is_daily_quota_exhausted(rpm_burst_err) is False
    assert GeminiService._is_daily_quota_exhausted(daily_err) is True


def test_gemini_fallback_model_used_on_429_primary():
    from google.genai import errors as genai_errors

    service = GeminiService(
        api_key="AIzaFakeRealLookingTestKey123456",
        model_name="gemini-3.5-flash-lite",
        fallback_model="gemini-3.1-flash-lite",
    )
    mock_ok_response = MagicMock()
    mock_ok_response.text = """{
      "destinations": [
        {
          "name": "Lisbon, Portugal",
          "country_or_region": "Portugal",
          "climate_tag": "Coastal",
          "description": "Hilltop viewpoints, historic trams, and Atlantic seafood.",
          "recommended_attractions": ["Alfama", "Belém Tower"],
          "best_time_to_visit": "Spring and autumn.",
          "reason_for_recommendation": "Fits coastal and culinary preferences."
        }
      ],
      "seasonal_notes": "Mild Atlantic weather expected."
    }"""

    def fake_generate_content(*, model, contents, config):
        if model == "gemini-3.5-flash-lite":
            raise genai_errors.ClientError(
                429,
                {"error": {"code": 429, "message": "GenerateRequestsPerDay limit exceeded retryDelay: 7000s"}},
            )
        return mock_ok_response

    mock_client = MagicMock()
    mock_client.models.generate_content.side_effect = fake_generate_content
    service._client = mock_client

    result = DestinationAgent(service).run(_sample_prefs())
    assert result.mode == "live"
    assert service.last_model_used == "gemini-3.1-flash-lite"
    assert result.primary_destination.name == "Lisbon, Portugal"


