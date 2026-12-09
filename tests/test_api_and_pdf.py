"""Tests for SQLite persistence, CRUD lifecycle, ReportLab PDF export, and Flask endpoints."""

from pathlib import Path
import pytest

from agents.coordinator_agent import CoordinatorAgent
from app import create_app
from services.gemini_service import GeminiService
from services.pdf_service import generate_trip_pdf
from services.validation_service import validate_trip_input


@pytest.fixture()
def client(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("DEMO_MODE", "true")
    db_file = tmp_path / "test_travelmind.db"
    app = create_app(database_uri=f"sqlite:///{db_file.as_posix()}")
    app.config["TESTING"] = True
    with app.test_client() as test_client:
        yield test_client


def test_all_eight_website_pages_return_200(client):
    for route in ["/", "/plan", "/dashboard", "/destinations", "/budget", "/itinerary", "/passport", "/about"]:
        resp = client.get(route)
        assert resp.status_code == 200, f"Route {route} returned {resp.status_code}"


def test_health_endpoint(client):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["status"] == "healthy"
    assert data["database"] == "connected"


def test_plan_trip_sync_validation_and_full_crud_and_pdf(client, tmp_path: Path):
    # Invalid dates -> HTTP 400
    bad_resp = client.post(
        "/api/plan-trip",
        json={
            "destination_preference": "Kyoto",
            "starting_location": "Chicago",
            "departure_date": "2027-07-10",
            "return_date": "2027-07-05",
            "travelers": 2,
            "budget": 3000,
            "currency": "USD",
        },
    )
    assert bad_resp.status_code == 400

    # Valid synchronous planning request
    plan_resp = client.post(
        "/api/plan-trip",
        json={
            "destination_preference": "Kyoto, Japan",
            "starting_location": "Chicago, USA",
            "departure_date": "2027-07-10",
            "return_date": "2027-07-12",
            "travelers": 2,
            "budget": 3000,
            "currency": "USD",
            "interests": ["Culture & History", "Local Cuisine"],
        },
    )
    assert plan_resp.status_code == 200
    plan_data = plan_resp.get_json()
    assert plan_data["plan_status"] == "completed"
    assert len(plan_data["itinerary"]["days"]) == 3

    # Save trip to SQLite
    save_resp = client.post("/api/trips", json=plan_data)
    assert save_resp.status_code == 201
    saved = save_resp.get_json()
    trip_id = saved["id"]

    # List trips
    list_resp = client.get("/api/trips")
    assert list_resp.status_code == 200
    assert any(item["id"] == trip_id for item in list_resp.get_json()["trips"])

    # Fetch single trip
    get_resp = client.get(f"/api/trip/{trip_id}")
    assert get_resp.status_code == 200
    assert get_resp.get_json()["id"] == trip_id

    # Download generated PDF
    pdf_resp = client.get(f"/api/download-pdf/{trip_id}")
    assert pdf_resp.status_code == 200
    assert pdf_resp.mimetype == "application/pdf"
    assert pdf_resp.data.startswith(b"%PDF")

    # Delete trip
    del_resp = client.delete(f"/api/trip/{trip_id}")
    assert del_resp.status_code == 200
    assert client.get(f"/api/trip/{trip_id}").status_code == 404


def test_async_job_endpoint_completes_with_all_agent_statuses(client):
    import time

    start_resp = client.post(
        "/api/plan-trip/async",
        json={
            "destination_preference": "Paris, France",
            "starting_location": "London, UK",
            "departure_date": "2027-09-10",
            "return_date": "2027-09-12",
            "travelers": 2,
            "budget": 2200,
            "currency": "EUR",
            "interests": ["Art & Museums", "Local Cuisine"],
        },
    )
    assert start_resp.status_code == 202
    job_id = start_resp.get_json()["job_id"]

    job_payload = None
    for _ in range(30):
        status_resp = client.get(f"/api/plan-status/{job_id}")
        assert status_resp.status_code == 200
        job_payload = status_resp.get_json()
        if job_payload.get("plan") is not None:
            break
        time.sleep(0.05)

    assert job_payload is not None
    assert job_payload["status"] == "completed"
    assert job_payload["plan"]["selected_destination"] == "Paris, France"
    assert len(job_payload["agent_statuses"]) == 5



def test_pdf_generator_handles_special_xml_characters(tmp_path: Path):
    prefs = validate_trip_input(
        {
            "destination_preference": "Udaipur & Lake Pichola <Heritage>",
            "starting_location": "Delhi & NCR",
            "departure_date": "2027-08-01",
            "return_date": "2027-08-03",
            "travelers": 2,
            "budget": 45000,
            "currency": "INR",
            "interests": ["Art & Culture", "Food & Markets"],
        }
    )
    plan = CoordinatorAgent(GeminiService(api_key="")).run(prefs).model_dump()
    out_pdf = tmp_path / "special_chars.pdf"
    generated = generate_trip_pdf(plan, output_path=out_pdf)
    assert generated.exists()
    assert generated.read_bytes().startswith(b"%PDF")
