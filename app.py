"""Flask web application and REST API for TravelMind AI."""

from __future__ import annotations

from datetime import datetime, timezone
import threading
import uuid
from typing import Any

from flask import Flask, jsonify, render_template, request, send_file
from pydantic import ValidationError
from sqlalchemy import desc, text

from agents.coordinator_agent import CoordinatorAgent
from config import Config
from database.db import get_db_session, init_db
from models.trip import Trip
from services.gemini_service import GeminiService
from services.pdf_service import generate_trip_pdf
from services.validation_service import (
    AgentExecutionStatus,
    CompleteTravelPlan,
    validate_trip_input,
)


class PlanningJobManager:
    """Thread-safe registry tracking real-time multi-agent orchestration jobs."""

    def __init__(self, max_jobs: int = 50) -> None:
        self._lock = threading.Lock()
        self._jobs: dict[str, dict[str, Any]] = {}
        self._max_jobs = max_jobs

    def create_job(self, preferences_dict: dict[str, Any]) -> str:
        job_id = uuid.uuid4().hex[:12]
        initial_statuses = [
            s.model_dump() for s in CoordinatorAgent._initial_statuses().values()
        ]
        # Order: destination, budget, hotel, itinerary, coordinator
        order = {"destination": 0, "budget": 1, "hotel": 2, "itinerary": 3, "coordinator": 4}
        initial_statuses.sort(key=lambda item: order.get(item["agent_key"], 99))

        with self._lock:
            if len(self._jobs) >= self._max_jobs:
                oldest_key = next(iter(self._jobs))
                self._jobs.pop(oldest_key, None)
            self._jobs[job_id] = {
                "job_id": job_id,
                "status": "processing",
                "preferences": preferences_dict,
                "agent_statuses": initial_statuses,
                "plan": None,
                "error": None,
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
        return job_id

    def update_statuses(self, job_id: str, statuses: list[AgentExecutionStatus]) -> None:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is not None:
                job["agent_statuses"] = [item.model_dump() for item in statuses]

    def complete_job(self, job_id: str, plan: CompleteTravelPlan) -> None:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is not None:
                job["status"] = plan.plan_status
                job["agent_statuses"] = [item.model_dump() for item in plan.agent_statuses]
                job["plan"] = plan.model_dump()

    def fail_job(self, job_id: str, error_message: str) -> None:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is not None:
                job["status"] = "failed"
                job["error"] = error_message

    def get_job(self, job_id: str) -> dict[str, Any] | None:
        with self._lock:
            job = self._jobs.get(job_id)
            return dict(job) if job is not None else None


def create_app(database_uri: str | None = None) -> Flask:
    """Application factory creating configured Flask instance with initialized SQLite database."""
    app = Flask(__name__, template_folder="templates", static_folder="static")
    app.config["SECRET_KEY"] = Config.SECRET_KEY
    app.config["JSON_SORT_KEYS"] = False

    init_db(database_uri)
    job_manager = PlanningJobManager()
    app.extensions["job_manager"] = job_manager

    @app.context_processor
    def inject_global_context() -> dict[str, Any]:
        return {
            "app_name": "TravelMind AI",
            "tagline": "Five Intelligent Agents. One Perfect Journey.",
            "is_demo_mode": Config.is_demo_mode(),
        }

    # ------------------------------------------------------------------
    # Website Page Routes (8 Pages)
    # ------------------------------------------------------------------

    @app.route("/")
    def home_page():
        return render_template("index.html", active_page="home")

    @app.route("/plan")
    def plan_page():
        return render_template("plan_trip.html", active_page="plan")

    @app.route("/dashboard")
    def dashboard_page():
        return render_template("dashboard.html", active_page="dashboard")

    @app.route("/destinations")
    def destinations_page():
        return render_template("destinations.html", active_page="destinations")

    @app.route("/budget")
    def budget_page():
        return render_template("budget.html", active_page="budget")

    @app.route("/itinerary")
    def itinerary_page():
        return render_template("itinerary.html", active_page="itinerary")

    @app.route("/passport")
    def passport_page():
        return render_template("passport.html", active_page="passport")

    @app.route("/about")
    def about_page():
        return render_template("about.html", active_page="about")

    # ------------------------------------------------------------------
    # REST API Endpoints
    # ------------------------------------------------------------------

    @app.route("/api/health", methods=["GET"])
    def health_check():
        db_ok = False
        try:
            with get_db_session() as session:
                session.execute(text("SELECT 1"))
            db_ok = True
        except Exception:
            db_ok = False

        return jsonify(
            {
                "status": "healthy" if db_ok else "degraded",
                "database": "connected" if db_ok else "error",
                "ai_mode": "demo" if Config.is_demo_mode() else "live",
                "gemini_model": Config.GEMINI_MODEL,
            }
        ), (200 if db_ok else 503)

    @app.route("/api/plan-trip", methods=["POST"])
    def api_plan_trip():
        """Synchronous multi-agent travel planning endpoint returning the complete plan JSON."""
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            return jsonify({"error": "Invalid JSON payload."}), 400

        try:
            preferences = validate_trip_input(payload)
        except ValidationError as exc:
            return jsonify(
                {
                    "error": "Validation failed. Please check your travel details.",
                    "details": exc.errors(include_url=False, include_context=False),
                }
            ), 400

        force_demo = bool(payload.get("force_demo", False))
        coordinator = CoordinatorAgent(GeminiService(force_demo=force_demo))
        plan = coordinator.run(preferences)
        plan_dict = plan.model_dump()

        # Optional auto-save if caller passed save=True
        if payload.get("save") is True and plan.plan_status != "failed":
            with get_db_session() as session:
                trip = Trip.from_plan_dict(plan_dict)
                session.add(trip)
                session.flush()
                plan_dict["id"] = trip.id
                plan_dict["saved"] = True

        status_code = 502 if plan.plan_status == "failed" else 200
        return jsonify(plan_dict), status_code

    @app.route("/api/plan-trip/async", methods=["POST"])
    def api_plan_trip_async():
        """Start multi-agent travel planning in the background so UI can track real-time states."""
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            return jsonify({"error": "Invalid JSON payload."}), 400

        try:
            preferences = validate_trip_input(payload)
        except ValidationError as exc:
            return jsonify(
                {
                    "error": "Validation failed. Please check your travel details.",
                    "details": exc.errors(include_url=False, include_context=False),
                }
            ), 400

        job_id = job_manager.create_job(preferences.to_serializable_dict())
        force_demo = bool(payload.get("force_demo", False))

        def worker() -> None:
            try:
                coordinator = CoordinatorAgent(GeminiService(force_demo=force_demo))
                plan = coordinator.run(
                    preferences,
                    status_callback=lambda statuses: job_manager.update_statuses(job_id, statuses),
                )
                job_manager.complete_job(job_id, plan)
            except Exception as exc:
                job_manager.fail_job(job_id, str(exc))

        thread = threading.Thread(target=worker, daemon=True)
        thread.start()

        return (
            jsonify(
                {
                    "job_id": job_id,
                    "status_url": f"/api/plan-status/{job_id}",
                }
            ),
            202,
        )

    @app.route("/api/plan-status/<job_id>", methods=["GET"])
    def api_plan_status(job_id: str):
        """Return live agent execution states and final travel plan when ready."""
        job = job_manager.get_job(job_id)
        if job is None:
            return jsonify({"error": "Planning job not found or expired."}), 404
        return jsonify(job), 200

    @app.route("/api/trips", methods=["GET", "POST"])
    def api_trips():
        """List all saved trips (GET) or save a generated travel plan to SQLite (POST)."""
        if request.method == "GET":
            with get_db_session() as session:
                rows = session.query(Trip).order_by(desc(Trip.created_at), desc(Trip.id)).all()
                return jsonify({"trips": [row.to_summary_dict() for row in rows]}), 200

        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            return jsonify({"error": "Invalid JSON body."}), 400

        try:
            validated_plan = CompleteTravelPlan.model_validate(payload)
        except ValidationError as exc:
            return jsonify(
                {
                    "error": "Cannot save invalid travel plan structure.",
                    "details": exc.errors(include_url=False, include_context=False),
                }
            ), 400

        with get_db_session() as session:
            trip = Trip.from_plan_dict(validated_plan.model_dump())
            session.add(trip)
            session.flush()
            summary = trip.to_summary_dict()
            full_dict = trip.to_full_dict()

        return jsonify({"id": summary["id"], "summary": summary, "trip": full_dict}), 201

    @app.route("/api/trip/<int:trip_id>", methods=["GET", "DELETE"])
    def api_single_trip(trip_id: int):
        """Retrieve (GET) or delete (DELETE) a saved trip by ID."""
        with get_db_session() as session:
            trip = session.get(Trip, trip_id)
            if trip is None:
                return jsonify({"error": f"Trip #{trip_id} not found."}), 404

            if request.method == "GET":
                return jsonify(trip.to_full_dict()), 200

            session.delete(trip)

        # Remove cached PDF file if present
        pdf_path = Config.GENERATED_REPORTS_DIR / f"TravelMind_Trip_{trip_id}.pdf"
        if pdf_path.exists():
            try:
                pdf_path.unlink()
            except OSError:
                pass

        return jsonify({"deleted": True, "id": trip_id}), 200

    @app.route("/api/download-pdf/<int:trip_id>", methods=["GET"])
    def api_download_pdf(trip_id: int):
        """Generate and serve a downloadable ReportLab PDF travel dossier for a saved trip."""
        with get_db_session() as session:
            trip = session.get(Trip, trip_id)
            if trip is None:
                return jsonify({"error": f"Trip #{trip_id} not found."}), 404
            plan_data = trip.to_full_dict()

        pdf_path = generate_trip_pdf(plan_data, trip_id=trip_id)
        safe_slug = "".join(
            ch if ch.isalnum() or ch in ("-", "_") else "_"
            for ch in str(plan_data.get("selected_destination", "Journey"))
        ).strip("_")[:40]
        download_name = f"TravelMind_{safe_slug or 'Journey'}_{trip_id}.pdf"

        return send_file(
            pdf_path,
            mimetype="application/pdf",
            as_attachment=True,
            download_name=download_name,
        )

    @app.errorhandler(404)
    def handle_404(err):
        if request.path.startswith("/api/"):
            return jsonify({"error": "API endpoint not found."}), 404
        return render_template("index.html", active_page="home"), 404

    @app.errorhandler(500)
    def handle_500(err):
        if request.path.startswith("/api/"):
            return jsonify({"error": "Internal server error."}), 500
        return render_template("index.html", active_page="home"), 500

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host=Config.HOST, port=Config.PORT, debug=Config.FLASK_DEBUG)
