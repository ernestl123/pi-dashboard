"""Thread-safe store coordinating DHT11 and Google Calendar background pollers."""

from __future__ import annotations

import logging
import threading
from datetime import datetime

from pi_dashboard.calendar_sync.client import CalendarReader
from pi_dashboard.models import DashboardSnapshot, SyncStatus
from pi_dashboard.sensors.base import ClimateSensor

logger = logging.getLogger(__name__)


class DashboardStore:
    """Maintains latest sensor and calendar state across background poll threads."""

    def __init__(
        self,
        sensor: ClimateSensor,
        calendar_client: CalendarReader,
        sensor_interval_seconds: int = 5,
        calendar_interval_seconds: int = 300,
    ) -> None:
        self._sensor = sensor
        self._calendar_client = calendar_client
        self._sensor_interval = sensor_interval_seconds
        self._calendar_interval = calendar_interval_seconds

        self._lock = threading.Lock()
        self._snapshot = DashboardSnapshot()
        self._stop_event = threading.Event()
        self._calendar_wake = threading.Event()
        self._threads: list[threading.Thread] = []

    def snapshot(self) -> DashboardSnapshot:
        """Return the latest immutable DashboardSnapshot."""
        with self._lock:
            return self._snapshot

    def poll_sensor_once(self) -> None:
        """Read the climate sensor once and update snapshot status."""
        now = datetime.now().astimezone()
        try:
            reading = self._sensor.read()
        except Exception as exc:
            logger.warning("Sensor poll failed: %s", exc)
            with self._lock:
                self._snapshot = DashboardSnapshot(
                    climate=self._snapshot.climate,
                    climate_status=SyncStatus(
                        ok=False,
                        last_success=self._snapshot.climate_status.last_success,
                        error=str(exc),
                    ),
                    events=self._snapshot.events,
                    calendar_status=self._snapshot.calendar_status,
                )
            return

        with self._lock:
            self._snapshot = DashboardSnapshot(
                climate=reading,
                climate_status=SyncStatus(ok=True, last_success=now, error=None),
                events=self._snapshot.events,
                calendar_status=self._snapshot.calendar_status,
            )

    def poll_calendar_once(self) -> None:
        """Fetch upcoming calendar events once and update snapshot status."""
        now = datetime.now().astimezone()
        try:
            events = tuple(self._calendar_client.fetch_upcoming())
        except Exception as exc:
            logger.warning("Calendar sync failed: %s", exc)
            with self._lock:
                self._snapshot = DashboardSnapshot(
                    climate=self._snapshot.climate,
                    climate_status=self._snapshot.climate_status,
                    events=self._snapshot.events,
                    calendar_status=SyncStatus(
                        ok=False,
                        last_success=self._snapshot.calendar_status.last_success,
                        error=str(exc),
                    ),
                )
            return

        with self._lock:
            self._snapshot = DashboardSnapshot(
                climate=self._snapshot.climate,
                climate_status=self._snapshot.climate_status,
                events=events,
                calendar_status=SyncStatus(ok=True, last_success=now, error=None),
            )

    def _run_sensor_loop(self) -> None:
        while not self._stop_event.is_set():
            self.poll_sensor_once()
            self._stop_event.wait(self._sensor_interval)

    def _run_calendar_loop(self) -> None:
        while not self._stop_event.is_set():
            self.poll_calendar_once()
            self._calendar_wake.wait(self._calendar_interval)
            self._calendar_wake.clear()

    def trigger_calendar_refresh(self) -> None:
        """Wake the calendar poller immediately (e.g. from touchscreen Refresh button)."""
        self._calendar_wake.set()

    def start(self) -> None:
        """Start background polling threads."""
        if self._threads:
            return
        self._stop_event.clear()
        sensor_thread = threading.Thread(
            target=self._run_sensor_loop,
            name="sensor-poller",
            daemon=True,
        )
        calendar_thread = threading.Thread(
            target=self._run_calendar_loop,
            name="calendar-poller",
            daemon=True,
        )
        self._threads = [sensor_thread, calendar_thread]
        for thread in self._threads:
            thread.start()

    def stop(self) -> None:
        """Stop background pollers and release sensor hardware."""
        self._stop_event.set()
        self._calendar_wake.set()
        for thread in self._threads:
            thread.join(timeout=3.0)
        self._threads.clear()
        self._sensor.close()
