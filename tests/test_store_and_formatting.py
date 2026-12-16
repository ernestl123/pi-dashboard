"""Tests for DashboardStore state transitions and UI formatting helpers."""

from __future__ import annotations

import unittest
from datetime import datetime, timedelta, timezone

from pi_dashboard.models import CalendarEvent, ClimateReading
from pi_dashboard.sensors import SensorReadError
from pi_dashboard.state import DashboardStore
from pi_dashboard.ui.formatting import (
    format_age,
    format_clock,
    format_event_countdown,
    format_event_time_range,
)


class _StubSensor:
    def __init__(self, fail: bool = False) -> None:
        self.fail = fail

    def read(self) -> ClimateReading:
        if self.fail:
            raise SensorReadError("checksum error")
        return ClimateReading(
            temperature_c=21.5,
            humidity=50.0,
            recorded_at=datetime(2026, 12, 15, 12, 0, tzinfo=timezone.utc),
        )

    def close(self) -> None:
        return


class _StubCalendar:
    def __init__(self, fail: bool = False) -> None:
        self.fail = fail

    def fetch_upcoming(self) -> list[CalendarEvent]:
        if self.fail:
            raise RuntimeError("timeout")
        start = datetime(2026, 12, 15, 13, 0, tzinfo=timezone.utc)
        return [
            CalendarEvent(
                event_id="e1",
                summary="Lunch",
                start=start,
                end=start + timedelta(hours=1),
                is_all_day=False,
            )
        ]


class StoreAndFormattingTests(unittest.TestCase):
    """Verify stale-value preservation in DashboardStore and formatting utilities."""

    def test_store_preserves_last_good_data_on_transient_failure(self) -> None:
        sensor = _StubSensor(fail=False)
        calendar = _StubCalendar(fail=False)
        store = DashboardStore(sensor=sensor, calendar_client=calendar)

        store.poll_sensor_once()
        store.poll_calendar_once()
        snap_ok = store.snapshot()
        self.assertIsNotNone(snap_ok.climate)
        self.assertTrue(snap_ok.climate_status.ok)
        self.assertEqual(len(snap_ok.events), 1)
        self.assertTrue(snap_ok.calendar_status.ok)

        sensor.fail = True
        calendar.fail = True
        store.poll_sensor_once()
        store.poll_calendar_once()
        snap_err = store.snapshot()

        self.assertIsNotNone(snap_err.climate)
        self.assertFalse(snap_err.climate_status.ok)
        self.assertIn("checksum error", snap_err.climate_status.error or "")
        self.assertEqual(len(snap_err.events), 1)
        self.assertFalse(snap_err.calendar_status.ok)

    def test_formatting_helpers(self) -> None:
        now = datetime(2026, 12, 15, 9, 5, tzinfo=timezone.utc)
        self.assertEqual(format_clock(now, clock_24h=False), ("9:05 AM", "Tue, Dec 15"))
        self.assertEqual(format_clock(now, clock_24h=True), ("09:05", "Tue, Dec 15"))
        self.assertEqual(format_age(now - timedelta(seconds=2), now), "just now")
        self.assertEqual(format_age(now - timedelta(seconds=32), now), "32s ago")
        self.assertEqual(format_age(now - timedelta(minutes=7), now), "7m ago")

        event = CalendarEvent(
            event_id="1",
            summary="Dentist",
            start=now + timedelta(minutes=25),
            end=now + timedelta(minutes=85),
            is_all_day=False,
        )
        self.assertEqual(format_event_countdown(event, now), "In 25m")
        self.assertEqual(
            format_event_time_range(event, now, clock_24h=True),
            "Today · 09:30 - 10:30",
        )
