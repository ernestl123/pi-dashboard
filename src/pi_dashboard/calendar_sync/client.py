"""Read-only Google Calendar API client and event normalization."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date, datetime, time, timedelta, tzinfo
from pathlib import Path
from typing import Any, Protocol

from pi_dashboard.calendar_sync.auth import load_calendar_credentials
from pi_dashboard.models import CalendarEvent


class CalendarClientError(RuntimeError):
    """Raised when calendar events cannot be retrieved."""


class CalendarReader(Protocol):
    """Contract implemented by GoogleCalendarClient and MockCalendarClient."""

    def fetch_upcoming(self) -> list[CalendarEvent]:
        """Return upcoming calendar events ordered by start time."""


def _parse_iso_datetime(value: str, local_tz: tzinfo) -> datetime:
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=local_tz)
    return parsed.astimezone(local_tz)


def parse_google_event(item: dict[str, Any], local_tz: tzinfo) -> CalendarEvent | None:
    """Convert a raw Google Calendar API event dict into a CalendarEvent."""
    if item.get("status") == "cancelled":
        return None

    start_raw = item.get("start") or {}
    end_raw = item.get("end") or {}

    if "dateTime" in start_raw:
        is_all_day = False
        start_dt = _parse_iso_datetime(str(start_raw["dateTime"]), local_tz)
        end_dt = (
            _parse_iso_datetime(str(end_raw["dateTime"]), local_tz)
            if "dateTime" in end_raw
            else start_dt
        )
    elif "date" in start_raw:
        is_all_day = True
        start_date = date.fromisoformat(str(start_raw["date"]))
        end_date = (
            date.fromisoformat(str(end_raw["date"]))
            if "date" in end_raw
            else start_date + timedelta(days=1)
        )
        start_dt = datetime.combine(start_date, time.min, tzinfo=local_tz)
        end_dt = datetime.combine(end_date, time.min, tzinfo=local_tz)
    else:
        return None

    summary = str(item.get("summary") or "").strip() or "(No title)"
    location_raw = item.get("location")
    location = str(location_raw).strip() if location_raw else None

    return CalendarEvent(
        event_id=str(item.get("id", "")),
        summary=summary,
        start=start_dt,
        end=end_dt,
        is_all_day=is_all_day,
        location=location or None,
    )


def _build_google_service(credentials_path: Path, token_path: Path) -> Any:
    from googleapiclient.discovery import build

    creds = load_calendar_credentials(credentials_path, token_path)
    return build("calendar", "v3", credentials=creds, cache_discovery=False)


class GoogleCalendarClient:
    """Fetches upcoming read-only events from Google Calendar v3."""

    def __init__(
        self,
        calendar_id: str,
        credentials_path: Path,
        token_path: Path,
        lookahead_days: int = 7,
        max_events: int = 12,
        service_factory: Callable[[], Any] | None = None,
    ) -> None:
        self._calendar_id = calendar_id
        self._lookahead_days = lookahead_days
        self._max_events = max_events
        self._service_factory = service_factory or (
            lambda: _build_google_service(credentials_path, token_path)
        )

    def fetch_upcoming(self, now: datetime | None = None) -> list[CalendarEvent]:
        """Fetch and normalize upcoming events within the configured lookahead window."""
        current = (now or datetime.now().astimezone())
        local_tz = current.tzinfo or datetime.now().astimezone().tzinfo
        assert local_tz is not None

        window_end = current + timedelta(days=self._lookahead_days)

        try:
            service = self._service_factory()
            response = (
                service.events()
                .list(
                    calendarId=self._calendar_id,
                    timeMin=current.isoformat(),
                    timeMax=window_end.isoformat(),
                    maxResults=self._max_events,
                    singleEvents=True,
                    orderBy="startTime",
                )
                .execute()
            )
        except Exception as exc:
            raise CalendarClientError(f"Google Calendar fetch failed: {exc}") from exc

        events: list[CalendarEvent] = []
        for item in response.get("items", []):
            parsed = parse_google_event(item, local_tz)
            if parsed is not None:
                events.append(parsed)
        return events


class MockCalendarClient:
    """Provides sample events for off-Pi UI testing without Google credentials."""

    def fetch_upcoming(self) -> list[CalendarEvent]:
        """Return deterministic sample events relative to today."""
        now = datetime.now().astimezone()
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        return [
            CalendarEvent(
                event_id="mock-1",
                summary="Recycling Pickup",
                start=today_start,
                end=today_start + timedelta(days=1),
                is_all_day=True,
            ),
            CalendarEvent(
                event_id="mock-2",
                summary="Standup Sync",
                start=(now + timedelta(minutes=35)).replace(second=0, microsecond=0),
                end=(now + timedelta(minutes=65)).replace(second=0, microsecond=0),
                is_all_day=False,
                location="Home Office",
            ),
            CalendarEvent(
                event_id="mock-3",
                summary="Dinner Prep",
                start=today_start + timedelta(hours=18, minutes=30),
                end=today_start + timedelta(hours=19, minutes=30),
                is_all_day=False,
                location="Kitchen",
            ),
            CalendarEvent(
                event_id="mock-4",
                summary="Dentist Appointment",
                start=today_start + timedelta(days=1, hours=10),
                end=today_start + timedelta(days=1, hours=11),
                is_all_day=False,
                location="Downtown Clinic",
            ),
        ]
