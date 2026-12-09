"""Tests for Pydantic validation schemas and edge cases."""

from datetime import date
import pytest
from pydantic import ValidationError

from services.validation_service import TripPreferences, validate_trip_input


def test_valid_trip_preferences_computation():
    prefs = validate_trip_input(
        {
            "destination_preference": "Kyoto, Japan",
            "starting_location": "San Francisco, USA",
            "departure_date": "2027-04-10",
            "return_date": "2027-04-14",
            "travelers": 2,
            "budget": 3200,
            "currency": "usd",
            "interests": "Culture & History, Food, Culture & History",
        }
    )
    assert isinstance(prefs, TripPreferences)
    assert prefs.currency == "USD"
    assert prefs.trip_days == 5
    assert prefs.nights == 4
    assert prefs.date_list == [
        "2027-04-10",
        "2027-04-11",
        "2027-04-12",
        "2027-04-13",
        "2027-04-14",
    ]
    # Deduplicated interests
    assert prefs.interests == ["Culture & History", "Food"]


def test_same_day_trip_has_zero_nights():
    prefs = validate_trip_input(
        {
            "destination_preference": "Boston",
            "starting_location": "New York",
            "departure_date": date(2027, 5, 1),
            "return_date": date(2027, 5, 1),
            "travelers": 1,
            "budget": 250,
            "currency": "USD",
        }
    )
    assert prefs.trip_days == 1
    assert prefs.nights == 0


def test_rejects_return_before_departure():
    with pytest.raises(ValidationError, match="Return date cannot be earlier"):
        validate_trip_input(
            {
                "destination_preference": "Paris",
                "starting_location": "London",
                "departure_date": "2027-05-10",
                "return_date": "2027-05-08",
                "travelers": 2,
                "budget": 1500,
            }
        )


def test_rejects_excessive_trip_duration():
    with pytest.raises(ValidationError, match="exceeding the maximum supported length"):
        validate_trip_input(
            {
                "destination_preference": "Italy",
                "starting_location": "Chicago",
                "departure_date": "2027-05-01",
                "return_date": "2027-06-15",
                "travelers": 2,
                "budget": 5000,
            }
        )


def test_rejects_unsupported_currency_and_zero_budget():
    with pytest.raises(ValidationError):
        validate_trip_input(
            {
                "destination_preference": "Tokyo",
                "starting_location": "Seattle",
                "departure_date": "2027-05-01",
                "return_date": "2027-05-04",
                "travelers": 1,
                "budget": 0,
                "currency": "XYZ",
            }
        )
