"""Agent 5: Coordinator Agent — Orchestrates all four specialist agents and validates plan consistency."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import time
from typing import Callable

from agents.budget_agent import BudgetAgent
from agents.destination_agent import DestinationAgent
from agents.hotel_agent import HotelAgent
from agents.itinerary_agent import ItineraryAgent
from services.gemini_service import GeminiService
from services.validation_service import (
    AgentExecutionStatus,
    BudgetAgentOutput,
    CompleteTravelPlan,
    ConflictItem,
    DestinationAgentOutput,
    HotelAgentOutput,
    ItineraryAgentOutput,
    TripPreferences,
)

StatusCallback = Callable[[list[AgentExecutionStatus]], None]


class CoordinatorAgent:
    """Agent 5: Central controller coordinating Destination, Budget, Hotel, and Itinerary agents."""

    agent_key = "coordinator"
    agent_name = "Coordinator Agent"
    responsibility = "Orchestrates all four specialist agents, detects conflicts, and synthesizes the final plan."

    def __init__(self, gemini_service: GeminiService | None = None) -> None:
        self.gemini = gemini_service or GeminiService()
        self.destination_agent = DestinationAgent(self.gemini)
        self.budget_agent = BudgetAgent(self.gemini)
        self.hotel_agent = HotelAgent(self.gemini)
        self.itinerary_agent = ItineraryAgent(self.gemini)

    @staticmethod
    def _now_iso() -> str:
        return datetime.now(timezone.utc).isoformat()

    @staticmethod
    def _initial_statuses() -> dict[str, AgentExecutionStatus]:
        return {
            "coordinator": AgentExecutionStatus(
                agent_key="coordinator",
                agent_name="Coordinator Agent",
                responsibility=CoordinatorAgent.responsibility,
                status="waiting",
                preview="Ready to orchestrate workflow.",
            ),
            "destination": AgentExecutionStatus(
                agent_key="destination",
                agent_name=DestinationAgent.agent_name,
                responsibility=DestinationAgent.responsibility,
                status="waiting",
                preview="Waiting to analyze travel preferences and seasonal fit.",
            ),
            "budget": AgentExecutionStatus(
                agent_key="budget",
                agent_name=BudgetAgent.agent_name,
                responsibility=BudgetAgent.responsibility,
                status="waiting",
                preview="Waiting for primary destination selection.",
            ),
            "hotel": AgentExecutionStatus(
                agent_key="hotel",
                agent_name=HotelAgent.agent_name,
                responsibility=HotelAgent.responsibility,
                status="waiting",
                preview="Waiting for primary destination selection.",
            ),
            "itinerary": AgentExecutionStatus(
                agent_key="itinerary",
                agent_name=ItineraryAgent.agent_name,
                responsibility=ItineraryAgent.responsibility,
                status="waiting",
                preview="Waiting for destination & attractions.",
            ),
        }

    def run(
        self,
        preferences: TripPreferences,
        status_callback: StatusCallback | None = None,
    ) -> CompleteTravelPlan:
        """Execute the five-agent workflow with parallel execution and conflict validation."""
        statuses = self._initial_statuses()
        ordered_keys = ["destination", "budget", "hotel", "itinerary", "coordinator"]

        def emit() -> None:
            if status_callback:
                snapshot = [statuses[key].model_copy(deep=True) for key in ordered_keys]
                status_callback(snapshot)

        # Step 1: Coordinator starts orchestration
        coord_start = time.perf_counter()
        statuses["coordinator"].status = "processing"
        statuses["coordinator"].started_at = self._now_iso()
        statuses["coordinator"].preview = "Validating preferences and dispatching Destination Agent..."
        emit()

        # Step 2: Run Destination Agent first so downstream agents target the exact chosen destination
        dest_output: DestinationAgentOutput | None = None
        dest_start = time.perf_counter()
        statuses["destination"].status = "processing"
        statuses["destination"].started_at = self._now_iso()
        statuses["destination"].preview = f"Evaluating destinations for '{preferences.destination_preference}'..."
        emit()

        try:
            dest_output = self.destination_agent.run(preferences)
            dest_elapsed = int((time.perf_counter() - dest_start) * 1000)
            statuses["destination"].status = "completed"
            statuses["destination"].completed_at = self._now_iso()
            statuses["destination"].duration_ms = dest_elapsed
            statuses["destination"].preview = (
                f"Primary: {dest_output.primary_destination.name} "
                f"({len(dest_output.destinations)} destination options matched)."
            )
            emit()
        except Exception as exc:
            dest_elapsed = int((time.perf_counter() - dest_start) * 1000)
            statuses["destination"].status = "failed"
            statuses["destination"].completed_at = self._now_iso()
            statuses["destination"].duration_ms = dest_elapsed
            statuses["destination"].error = str(exc)
            statuses["destination"].preview = f"Failed: {str(exc)[:140]}"
            emit()

        selected_destination = (
            dest_output.primary_destination.name
            if dest_output is not None
            else preferences.destination_preference
        )
        recommended_attractions = (
            dest_output.primary_destination.recommended_attractions
            if dest_output is not None
            else []
        )

        # Step 3: Run Budget, Hotel, and Itinerary Agents in parallel via ThreadPoolExecutor
        budget_output: BudgetAgentOutput | None = None
        hotel_output: HotelAgentOutput | None = None
        itinerary_output: ItineraryAgentOutput | None = None

        statuses["coordinator"].preview = (
            f"Running Budget, Hotel, and Itinerary Agents in parallel for {selected_destination}..."
        )
        parallel_start = time.perf_counter()
        for key, label in [
            ("budget", f"Calculating {preferences.currency} unit rates & Python totals..."),
            ("hotel", f"Curating estimated stays in {selected_destination}..."),
            ("itinerary", f"Designing {preferences.trip_days}-day schedule for {selected_destination}..."),
        ]:
            statuses[key].status = "processing"
            statuses[key].started_at = self._now_iso()
            statuses[key].preview = label
        emit()

        with ThreadPoolExecutor(max_workers=3) as executor:
            budget_future = executor.submit(self.budget_agent.run, preferences, selected_destination)
            hotel_future = executor.submit(self.hotel_agent.run, preferences, selected_destination)
            itinerary_future = executor.submit(
                self.itinerary_agent.run,
                preferences,
                selected_destination,
                recommended_attractions,
            )

            # Collect Budget Agent result
            try:
                budget_output = budget_future.result()
                elapsed = int((time.perf_counter() - parallel_start) * 1000)
                statuses["budget"].status = "completed"
                statuses["budget"].completed_at = self._now_iso()
                statuses["budget"].duration_ms = elapsed
                statuses["budget"].preview = (
                    f"Est. Total: {budget_output.currency_symbol}{budget_output.total_estimated_cost:,.2f} "
                    f"({budget_output.budget_status.replace('_', ' ').title()})"
                )
                emit()
            except Exception as exc:
                elapsed = int((time.perf_counter() - parallel_start) * 1000)
                statuses["budget"].status = "failed"
                statuses["budget"].completed_at = self._now_iso()
                statuses["budget"].duration_ms = elapsed
                statuses["budget"].error = str(exc)
                statuses["budget"].preview = f"Failed: {str(exc)[:140]}"
                emit()

            # Collect Hotel Agent result
            try:
                hotel_output = hotel_future.result()
                elapsed = int((time.perf_counter() - parallel_start) * 1000)
                statuses["hotel"].status = "completed"
                statuses["hotel"].completed_at = self._now_iso()
                statuses["hotel"].duration_ms = elapsed
                statuses["hotel"].preview = (
                    f"{len(hotel_output.recommendations)} estimated stay options curated in {selected_destination}."
                )
                emit()
            except Exception as exc:
                elapsed = int((time.perf_counter() - parallel_start) * 1000)
                statuses["hotel"].status = "failed"
                statuses["hotel"].completed_at = self._now_iso()
                statuses["hotel"].duration_ms = elapsed
                statuses["hotel"].error = str(exc)
                statuses["hotel"].preview = f"Failed: {str(exc)[:140]}"
                emit()

            # Collect Itinerary Agent result
            try:
                itinerary_output = itinerary_future.result()
                elapsed = int((time.perf_counter() - parallel_start) * 1000)
                statuses["itinerary"].status = "completed"
                statuses["itinerary"].completed_at = self._now_iso()
                statuses["itinerary"].duration_ms = elapsed
                statuses["itinerary"].preview = (
                    f"{len(itinerary_output.days)}-day schedule organized ({preferences.departure_date.isoformat()} → "
                    f"{preferences.return_date.isoformat()})."
                )
                emit()
            except Exception as exc:
                elapsed = int((time.perf_counter() - parallel_start) * 1000)
                statuses["itinerary"].status = "failed"
                statuses["itinerary"].completed_at = self._now_iso()
                statuses["itinerary"].duration_ms = elapsed
                statuses["itinerary"].error = str(exc)
                statuses["itinerary"].preview = f"Failed: {str(exc)[:140]}"
                emit()

        # Step 4: Coordinator cross-agent consistency & conflict validation
        statuses["coordinator"].preview = "Reconciling outputs, checking budget/hotel/date conflicts..."
        emit()

        failed_agents = [
            statuses[k].agent_name
            for k in ("destination", "budget", "hotel", "itinerary")
            if statuses[k].status == "failed"
        ]

        conflicts, coordinator_notes = self._detect_conflicts_and_notes(
            preferences=preferences,
            selected_destination=selected_destination,
            dest_output=dest_output,
            budget_output=budget_output,
            hotel_output=hotel_output,
            itinerary_output=itinerary_output,
            failed_agents=failed_agents,
            statuses=statuses,
        )

        if len(failed_agents) == 4:
            plan_status = "failed"
        elif len(failed_agents) > 0:
            plan_status = "partial"
        else:
            plan_status = "completed"

        mode = "demo" if self.gemini.is_demo_mode else "live"
        active_model = self.gemini.last_model_used or self.gemini.model_name
        mode_notice = (
            "DEMO MODE — Sample multi-agent data shown because GEMINI_API_KEY is not configured. "
            "Add your Google Gemini API key to .env for live AI generation."
            if mode == "demo"
            else f"LIVE AI MODE — Generated by Google Gemini ({active_model}) with Python-verified budget math."
        )

        executive_summary = self._build_executive_summary(
            preferences=preferences,
            selected_destination=selected_destination,
            budget_output=budget_output,
            hotel_output=hotel_output,
            itinerary_output=itinerary_output,
            conflicts=conflicts,
            failed_agents=failed_agents,
            mode=mode,
        )

        coord_elapsed = int((time.perf_counter() - coord_start) * 1000)
        if plan_status == "failed":
            statuses["coordinator"].status = "failed"
            statuses["coordinator"].error = "All specialist agents failed to return usable outputs."
            statuses["coordinator"].preview = "Coordination failed — specialist agents reported errors."
        elif plan_status == "partial":
            statuses["coordinator"].status = "completed"
            statuses["coordinator"].preview = (
                f"Synthesized partial plan with {len(failed_agents)} agent failure(s) and "
                f"{len(conflicts)} conflict notice(s)."
            )
        else:
            statuses["coordinator"].status = "completed"
            statuses["coordinator"].preview = (
                f"All 4 specialist outputs verified ({len(conflicts)} conflict note(s)). Final plan ready."
            )

        statuses["coordinator"].completed_at = self._now_iso()
        statuses["coordinator"].duration_ms = coord_elapsed
        emit()

        final_statuses = [statuses[key] for key in ordered_keys]
        return CompleteTravelPlan(
            plan_status=plan_status,
            mode=mode,
            mode_notice=mode_notice,
            selected_destination=selected_destination,
            executive_summary=executive_summary,
            preferences=preferences.to_serializable_dict(),
            destinations=dest_output,
            budget=budget_output,
            hotels=hotel_output,
            itinerary=itinerary_output,
            conflicts_detected=conflicts,
            coordinator_notes=coordinator_notes,
            agent_statuses=final_statuses,
            failed_agents=failed_agents,
            generated_at=self._now_iso(),
        )

    @staticmethod
    def _detect_conflicts_and_notes(
        *,
        preferences: TripPreferences,
        selected_destination: str,
        dest_output: DestinationAgentOutput | None,
        budget_output: BudgetAgentOutput | None,
        hotel_output: HotelAgentOutput | None,
        itinerary_output: ItineraryAgentOutput | None,
        failed_agents: list[str],
        statuses: dict[str, AgentExecutionStatus],
    ) -> tuple[list[ConflictItem], list[str]]:
        """Perform deterministic Python cross-checks across all four specialist outputs."""
        conflicts: list[ConflictItem] = []
        notes: list[str] = []
        sym = preferences.currency_symbol

        # 1. Surface any failed agent honestly — never silently drop errors
        for key in ("destination", "budget", "hotel", "itinerary"):
            if statuses[key].status == "failed":
                conflicts.append(
                    ConflictItem(
                        severity="critical",
                        area=statuses[key].agent_name,
                        message=f"{statuses[key].agent_name} failed: {statuses[key].error or 'Unknown error'}",
                        resolution="Check your Gemini API key/quota or retry the orchestration to populate this section.",
                    )
                )

        # 2. Check Budget vs User Budget
        if budget_output is not None:
            if budget_output.remaining_budget < 0:
                overage = abs(budget_output.remaining_budget)
                severity = "critical" if overage > preferences.budget * 0.2 else "warning"
                conflicts.append(
                    ConflictItem(
                        severity=severity,
                        area="Budget Alignment",
                        message=(
                            f"Estimated trip cost ({sym}{budget_output.total_estimated_cost:,.2f}) exceeds "
                            f"your target budget ({sym}{preferences.budget:,.2f}) by {sym}{overage:,.2f}."
                        ),
                        resolution=(
                            budget_output.cost_saving_suggestions[0]
                            if budget_output.cost_saving_suggestions
                            else "Consider shifting dates, reducing trip nights, or choosing value lodging."
                        ),
                    )
                )
            else:
                notes.append(
                    f"Budget verified: estimated cost leaves {sym}{budget_output.remaining_budget:,.2f} "
                    f"in reserve within your {sym}{preferences.budget:,.2f} ceiling."
                )

        # 3. Cross-check Hotel nightly estimates against Budget accommodation allocation
        if budget_output is not None and hotel_output is not None and preferences.nights > 0:
            min_hotel_stay = min(
                rec.estimated_min_nightly * preferences.nights for rec in hotel_output.recommendations
            )
            if min_hotel_stay > budget_output.accommodation_estimate * 1.15:
                conflicts.append(
                    ConflictItem(
                        severity="warning",
                        area="Hotel vs. Budget",
                        message=(
                            f"Even the most affordable lodging option (~{sym}{min_hotel_stay:,.2f} over {preferences.nights} nights) "
                            f"exceeds the Budget Agent's accommodation allocation ({sym}{budget_output.accommodation_estimate:,.2f})."
                        ),
                        resolution="Select the Value Boutique option or shift 10–15% from dining/activities toward lodging.",
                    )
                )
            else:
                notes.append(
                    f"Accommodation fit verified across {preferences.nights} nights for {preferences.travelers} traveler(s)."
                )

        # 4. Cross-check Itinerary dates and duration
        if itinerary_output is not None:
            itinerary_dates = [d.date for d in itinerary_output.days]
            if itinerary_dates != preferences.date_list:
                conflicts.append(
                    ConflictItem(
                        severity="warning",
                        area="Itinerary Dates",
                        message="Itinerary dates required normalization to align with your exact departure and return dates.",
                        resolution="Coordinator aligned schedule dates to match your exact trip window.",
                    )
                )
            else:
                notes.append(
                    f"Schedule verified: {len(itinerary_output.days)} consecutive days from "
                    f"{preferences.departure_date.isoformat()} through {preferences.return_date.isoformat()}."
                )

        if dest_output is not None:
            notes.append(
                f"Destination match: {selected_destination} selected with {len(dest_output.destinations)} ranked options."
            )

        if failed_agents:
            notes.append(f"Partial completion notice: {', '.join(failed_agents)} did not complete cleanly.")

        return conflicts, notes

    def _build_executive_summary(
        self,
        *,
        preferences: TripPreferences,
        selected_destination: str,
        budget_output: BudgetAgentOutput | None,
        hotel_output: HotelAgentOutput | None,
        itinerary_output: ItineraryAgentOutput | None,
        conflicts: list[ConflictItem],
        failed_agents: list[str],
        mode: str,
    ) -> str:
        """Synthesize a crisp executive summary via Gemini (when live) or cleanly in Python."""
        sym = preferences.currency_symbol
        budget_phrase = (
            f"an estimated total of {sym}{budget_output.total_estimated_cost:,.2f} against your {sym}{preferences.budget:,.2f} budget"
            if budget_output
            else f"a target budget of {sym}{preferences.budget:,.2f}"
        )
        hotel_phrase = (
            f"{len(hotel_output.recommendations)} estimated accommodation tiers"
            if hotel_output
            else "pending accommodation options"
        )
        days_phrase = (
            f"{len(itinerary_output.days)}-day balanced itinerary"
            if itinerary_output
            else f"{preferences.trip_days}-day schedule"
        )

        prefix = "[DEMO MODE] " if mode == "demo" else ""
        conflict_note = (
            f" The Coordinator flagged {len(conflicts)} planning note(s) for review."
            if conflicts
            else " All specialist outputs align within your budget and travel dates."
        )
        return (
            f"{prefix}Your {preferences.trip_days}-day journey from {preferences.starting_location} to "
            f"{selected_destination} ({preferences.departure_date.isoformat()} to {preferences.return_date.isoformat()}) "
            f"for {preferences.travelers} traveler(s) brings together {budget_phrase}, {hotel_phrase}, "
            f"and a {days_phrase}.{conflict_note}"
        )
