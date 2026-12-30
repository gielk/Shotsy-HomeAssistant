"""Stored data for one medication. Pure Python, JSON-serialisable."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import date, datetime, time
import uuid


def new_id() -> str:
    return uuid.uuid4().hex[:12]


@dataclass
class Injection:
    time: datetime  # timezone-aware
    dose_mg: float
    site: str | None = None
    pain: float | None = None
    notes: str = ""
    id: str = field(default_factory=new_id)

    def to_dict(self) -> dict:
        data = asdict(self)
        data["time"] = self.time.isoformat()
        return data

    @classmethod
    def from_dict(cls, data: dict) -> Injection:
        return cls(
            time=datetime.fromisoformat(data["time"]),
            dose_mg=float(data["dose_mg"]),
            site=data.get("site"),
            pain=data.get("pain"),
            notes=data.get("notes") or "",
            id=data.get("id") or new_id(),
        )


@dataclass
class WeightEntry:
    time: datetime  # timezone-aware
    kg: float
    source: str = "manual"  # manual, sensor or shotsy

    def to_dict(self) -> dict:
        return {"time": self.time.isoformat(), "kg": self.kg, "source": self.source}

    @classmethod
    def from_dict(cls, data: dict) -> WeightEntry:
        return cls(
            time=datetime.fromisoformat(data["time"]),
            kg=float(data["kg"]),
            source=data.get("source", "manual"),
        )


@dataclass
class DayLog:
    side_effects: dict[str, float] = field(default_factory=dict)
    notes: str = ""
    calories: float | None = None
    protein: float | None = None

    def is_empty(self) -> bool:
        return not self.side_effects and not self.notes and self.calories is None and self.protein is None

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> DayLog:
        return cls(
            side_effects={k: float(v) for k, v in (data.get("side_effects") or {}).items()},
            notes=data.get("notes") or "",
            calories=data.get("calories"),
            protein=data.get("protein"),
        )


@dataclass
class TrackerData:
    injections: list[Injection] = field(default_factory=list)
    weights: list[WeightEntry] = field(default_factory=list)
    days: dict[date, DayLog] = field(default_factory=dict)
    next_dose: float | None = None
    next_site: str | None = None
    next_due_override: datetime | None = None
    interval_days: float | None = None
    goal_weight: float | None = None
    start_weight: float | None = None
    chart_range: str = "3m"
    # Vial and pen, for the click calculator.
    vial_mg: float | None = None
    vial_water_ml: float | None = None
    units_per_click: float = 1.0
    # Reminders: how long before the planned time, how often until the injection is logged, and how long the "later"
    # button waits. See the choices in const.py.
    reminder_before: str = "off"
    reminder_repeat: str = "1h"
    reminder_snooze: str = "1h"
    # No repeated reminders between these times.
    quiet: bool = True
    quiet_from: time = time(23)
    quiet_to: time = time(8)
    # A snooze only counts for the injection it was meant for: the one planned at ``snoozed_due``.
    snoozed_until: datetime | None = None
    snoozed_due: datetime | None = None

    def sort(self) -> None:
        self.injections.sort(key=lambda i: i.time)
        self.weights.sort(key=lambda w: w.time)

    def day(self, day: date) -> DayLog:
        return self.days.get(day) or DayLog()

    def to_dict(self) -> dict:
        return {
            "injections": [i.to_dict() for i in self.injections],
            "weights": [w.to_dict() for w in self.weights],
            "days": {d.isoformat(): log.to_dict() for d, log in sorted(self.days.items()) if not log.is_empty()},
            "next_dose": self.next_dose,
            "next_site": self.next_site,
            "next_due_override": self.next_due_override.isoformat() if self.next_due_override else None,
            "interval_days": self.interval_days,
            "goal_weight": self.goal_weight,
            "start_weight": self.start_weight,
            "chart_range": self.chart_range,
            "vial_mg": self.vial_mg,
            "vial_water_ml": self.vial_water_ml,
            "units_per_click": self.units_per_click,
            "reminder_before": self.reminder_before,
            "reminder_repeat": self.reminder_repeat,
            "reminder_snooze": self.reminder_snooze,
            "quiet": self.quiet,
            "quiet_from": self.quiet_from.isoformat(),
            "quiet_to": self.quiet_to.isoformat(),
            "snoozed_until": self.snoozed_until.isoformat() if self.snoozed_until else None,
            "snoozed_due": self.snoozed_due.isoformat() if self.snoozed_due else None,
        }

    @classmethod
    def from_dict(cls, data: dict | None) -> TrackerData:
        if not data:
            return cls()

        def moment(key: str) -> datetime | None:
            return datetime.fromisoformat(data[key]) if data.get(key) else None

        tracker = cls(
            injections=[Injection.from_dict(i) for i in data.get("injections", [])],
            weights=[WeightEntry.from_dict(w) for w in data.get("weights", [])],
            days={date.fromisoformat(d): DayLog.from_dict(v) for d, v in (data.get("days") or {}).items()},
            next_dose=data.get("next_dose"),
            next_site=data.get("next_site"),
            next_due_override=moment("next_due_override"),
            interval_days=data.get("interval_days"),
            goal_weight=data.get("goal_weight"),
            start_weight=data.get("start_weight"),
            chart_range=data.get("chart_range") or "3m",
            vial_mg=data.get("vial_mg"),
            vial_water_ml=data.get("vial_water_ml"),
            units_per_click=data.get("units_per_click") or 1.0,
            reminder_before=data.get("reminder_before", cls.reminder_before),
            reminder_repeat=data.get("reminder_repeat", cls.reminder_repeat),
            reminder_snooze=data.get("reminder_snooze", cls.reminder_snooze),
            quiet=data.get("quiet", cls.quiet),
            quiet_from=time.fromisoformat(data["quiet_from"]) if data.get("quiet_from") else cls.quiet_from,
            quiet_to=time.fromisoformat(data["quiet_to"]) if data.get("quiet_to") else cls.quiet_to,
            snoozed_until=moment("snoozed_until"),
            snoozed_due=moment("snoozed_due"),
        )
        tracker.sort()
        return tracker
