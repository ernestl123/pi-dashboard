"""Tests for Google Calendar event parsing and client fetching."""

from __future__ import annotations

import unittest
from datetime import datetime, timezone
from pathlib import Path

from pi_dashboard.calendar_sync import (
    CalendarClientError,
    GoogleCalendarClient,
    MockCalendarClient,
    parse_google_event,
)


class _FakeExecute:
    def __init__(self, payload: dict[str, object] | Exception) -> None:
        self._payload = payload

    def execute(self) -> dict[str, object]:
        if isinstance(self._payload, Exception):
            raise self._payload
        return self._payload


class _FakeEventsResource:
    def __init__(self, payload: dict[str, object] | Exception) -> None:
        self._payload = payload
        self.last_kwargs: dict[str, object] = {}

    def list(self, **kwargs: object) -> _FakeExecute:
        self.last_kwargs = kwargs
        return _FakeExecute(self._payload)


class _FakeService:
    def __init__(self, payload: dict[str, object] | Exception) -> None:
        self.events_resource = _FakeEventsResource(payload)

    def events(self) -> _FakeEventsResource:
        return self.events_resource


class CalendarClientTests(unittest.TestCase):
    """Verify event parsing, filtering, and error handling."""

    def test_parse_timed_and_all_day_and_cancelled_events(self) -> None:
        tz = timezone.utc

        timed = parse_google_event(
            {
                "id": "evt-1",
                "summary": "Team Sync",
                "location": "Room A",
                "start": {"dateTime": "2026-12-15T14:00:00Z"},
                "end": {"dateTime": "2026-12-15T15:00:00Z"},
            },
            tz,
        )
        assert timed is not None
        self.assertFalse(timed.is_all_day)
        self.assertEqual(timed.summary, "Team Sync")
        self.assertEqual(timed.location, "Room A")
        self.assertEqual(timed.start.hour, 14)

        all_day = parse_google_event(
            {
                "id": "evt-2",
                "start": {"date": "2026-12-16"},
                "end": {"date": "2026-12-17"},
            },
            tz,
        )
        assert all_day is not None
        self.assertTrue(all_day.is_all_day)
        self.assertEqual(all_day.summary, "(No title)")
        self.assertEqual(all_day.start.day, 16)

        cancelled = parse_google_event(
            {"id": "evt-3", "status": "cancelled", "start": {"date": "2026-12-16"}},
            tz,
        )
        self.assertIsNone(cancelled)

    def test_fetch_upcoming_queries_readonly_window(self) -> None:
        service = _FakeService(
            {
                "items": [
                    {
                        "id": "1",
                        "summary": "Morning Coffee",
                        "start": {"dateTime": "2026-12-15T09:00:00+00:00"},
                        "end": {"dateTime": "2026-12-15T09:30:00+00:00"},
                    }
                ]
            }
        )
        client = GoogleCalendarClient(
            calendar_id="primary",
            credentials_path=Path("secrets/credentials.json"),
            token_path=Path("secrets/token.json"),
            lookahead_days=7,
            max_events=10,
            service_factory=lambda: service,
        )
        now = datetime(2026, 12, 15, 8, 0, tzinfo=timezone.utc)
        events = client.fetch_upcoming(now=now)

        self.assertEqual(len(events), 1)
        self.assertEqual(events[0].summary, "Morning Coffee")
        self.assertTrue(service.events_resource.last_kwargs["singleEvents"])
        self.assertEqual(service.events_resource.last_kwargs["orderBy"], "startTime")

    def test_fetch_upcoming_wraps_api_error(self) -> None:
        service = _FakeService(RuntimeError("network unreachable"))
        client = GoogleCalendarClient(
            calendar_id="primary",
            credentials_path=Path("secrets/credentials.json"),
            token_path=Path("secrets/token.json"),
            service_factory=lambda: service,
        )
        with self.assertRaises(CalendarClientError):
            client.fetch_upcoming(now=datetime(2026, 12, 15, 8, 0, tzinfo=timezone.utc))

    def test_mock_calendar_client_returns_events(self) -> None:
        events = MockCalendarClient().fetch_upcoming()
        self.assertGreaterEqual(len(events), 3)
