"""Domain models shared across sensors, calendar sync, state store, and UI."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


@dataclass(frozen=True, slots=True)
class ClimateReading:
    """Single temperature and relative humidity measurement."""

    temperature_c: float
    humidity: float
    recorded_at: datetime
    source: str = "dht11"

    def temperature_in(self, unit: str) -> float:
        """Return temperature converted to 'C' or 'F'."""
        normalized = unit.strip().upper()
        if normalized == "F":
            return (self.temperature_c * 9.0 / 5.0) + 32.0
        if normalized == "C":
            return self.temperature_c
        raise ValueError(f"Unsupported temperature unit: {unit!r}")

    def comfort_label(self) -> str:
        """Return a short human-readable comfort classification."""
        if self.humidity < 30.0:
            return "Dry"
        if self.humidity > 65.0:
            return "Humid"
        if self.temperature_c < 18.0:
            return "Cool"
        if self.temperature_c > 26.0:
            return "Warm"
        return "Comfortable"


@dataclass(frozen=True, slots=True)
class CalendarEvent:
    """Normalized read-only calendar event."""

    event_id: str
    summary: str
    start: datetime
    end: datetime
    is_all_day: bool
    location: str | None = None


@dataclass(frozen=True, slots=True)
class SyncStatus:
    """Health status for a background data source."""

    ok: bool = False
    last_success: datetime | None = None
    error: str | None = None


@dataclass(frozen=True, slots=True)
class DashboardSnapshot:
    """Point-in-time immutable snapshot consumed by the UI."""

    climate: ClimateReading | None = None
    climate_status: SyncStatus = field(default_factory=SyncStatus)
    events: tuple[CalendarEvent, ...] = ()
    calendar_status: SyncStatus = field(default_factory=SyncStatus)
