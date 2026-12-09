"""SQLAlchemy ORM model for saved multi-agent travel plans."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import DateTime, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from database.db import Base


class Trip(Base):
    """Persisted travel plan created by TravelMind AI's five-agent pipeline."""

    __tablename__ = "trips"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    starting_location: Mapped[str] = mapped_column(String(150), nullable=False)
    destination_preference: Mapped[str] = mapped_column(String(200), nullable=False)
    selected_destination: Mapped[str] = mapped_column(String(200), nullable=False)
    departure_date: Mapped[str] = mapped_column(String(20), nullable=False)
    return_date: Mapped[str] = mapped_column(String(20), nullable=False)
    travelers: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    user_budget: Mapped[float] = mapped_column(Float, nullable=False)
    estimated_total: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    currency: Mapped[str] = mapped_column(String(10), nullable=False, default="USD")
    mode: Mapped[str] = mapped_column(String(20), nullable=False, default="live")
    plan_status: Mapped[str] = mapped_column(String(20), nullable=False, default="completed")

    preferences_json: Mapped[str] = mapped_column(Text, nullable=False)
    budget_json: Mapped[str] = mapped_column(Text, nullable=False)
    hotels_json: Mapped[str] = mapped_column(Text, nullable=False)
    itinerary_json: Mapped[str] = mapped_column(Text, nullable=False)
    full_plan_json: Mapped[str] = mapped_column(Text, nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    def to_summary_dict(self) -> dict[str, Any]:
        """Return lightweight summary metadata for My Travel Passport listing."""
        return {
            "id": self.id,
            "title": self.title,
            "starting_location": self.starting_location,
            "destination_preference": self.destination_preference,
            "selected_destination": self.selected_destination,
            "departure_date": self.departure_date,
            "return_date": self.return_date,
            "travelers": self.travelers,
            "user_budget": self.user_budget,
            "estimated_total": self.estimated_total,
            "currency": self.currency,
            "mode": self.mode,
            "plan_status": self.plan_status,
            "created_at": self.created_at.isoformat() if self.created_at else "",
        }

    def to_full_dict(self) -> dict[str, Any]:
        """Return full persisted travel plan payload augmented with database metadata."""
        full_plan = json.loads(self.full_plan_json)
        full_plan["id"] = self.id
        full_plan["saved"] = True
        full_plan["created_at"] = self.created_at.isoformat() if self.created_at else ""
        return full_plan

    @classmethod
    def from_plan_dict(cls, plan_data: dict[str, Any]) -> "Trip":
        """Construct a Trip ORM row from a validated CompleteTravelPlan dictionary."""
        prefs = plan_data.get("preferences", {})
        dest_section = plan_data.get("destinations") or {}
        primary_dest = dest_section.get("primary_destination") or {}
        selected_dest = (
            primary_dest.get("name")
            or plan_data.get("selected_destination")
            or prefs.get("destination_preference", "Custom Destination")
        )
        budget_section = plan_data.get("budget") or {}
        hotels_section = plan_data.get("hotels") or {}
        itinerary_section = plan_data.get("itinerary") or {}

        departure_date = str(prefs.get("departure_date", ""))
        return_date = str(prefs.get("return_date", ""))
        title = f"{selected_dest} ({departure_date} to {return_date})"

        return cls(
            title=title[:200],
            starting_location=str(prefs.get("starting_location", ""))[:150],
            destination_preference=str(prefs.get("destination_preference", ""))[:200],
            selected_destination=str(selected_dest)[:200],
            departure_date=departure_date[:20],
            return_date=return_date[:20],
            travelers=int(prefs.get("travelers", 1)),
            user_budget=float(prefs.get("budget", 0.0)),
            estimated_total=float(budget_section.get("total_estimated_cost", 0.0)),
            currency=str(prefs.get("currency", "USD"))[:10],
            mode=str(plan_data.get("mode", "live"))[:20],
            plan_status=str(plan_data.get("plan_status", "completed"))[:20],
            preferences_json=json.dumps(prefs, ensure_ascii=False),
            budget_json=json.dumps(budget_section, ensure_ascii=False),
            hotels_json=json.dumps(hotels_section, ensure_ascii=False),
            itinerary_json=json.dumps(itinerary_section, ensure_ascii=False),
            full_plan_json=json.dumps(plan_data, ensure_ascii=False),
        )
