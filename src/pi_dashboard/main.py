"""Application entrypoint for the Raspberry Pi touchscreen dashboard."""

from __future__ import annotations

import argparse
import logging
import os
import sys
from dataclasses import replace
from pathlib import Path


def _configure_tcl_tk_env() -> None:
    """Point TCL_LIBRARY/TK_LIBRARY to uv standalone Tcl/Tk dirs if present."""
    python_base = Path(sys.executable).resolve().parent.parent
    tcl_dir = python_base / "lib" / "tcl8.6"
    tk_dir = python_base / "lib" / "tk8.6"
    if tcl_dir.is_dir():
        os.environ.setdefault("TCL_LIBRARY", str(tcl_dir))
    if tk_dir.is_dir():
        os.environ.setdefault("TK_LIBRARY", str(tk_dir))


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Pi Home Touchscreen Dashboard")
    parser.add_argument(
        "--mock",
        action="store_true",
        help="Use mocked DHT11 sensor and mocked Google Calendar events",
    )
    parser.add_argument(
        "--windowed",
        action="store_true",
        help="Run in an 800x480 window instead of fullscreen",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    """Initialize configuration, sensor/calendar clients, background store, and UI."""
    args = _parse_args(argv)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    _configure_tcl_tk_env()

    from pi_dashboard.calendar_sync import CalendarReader, GoogleCalendarClient, MockCalendarClient
    from pi_dashboard.config import load_config
    from pi_dashboard.sensors import ClimateSensor, DHT11Sensor, MockDHT11Sensor
    from pi_dashboard.state import DashboardStore
    from pi_dashboard.test_ui import has_gui_runtime, render_terminal_preview

    config = load_config()
    if args.windowed:
        config = replace(config, display=replace(config.display, fullscreen=False))
    if args.mock:
        config = replace(
            config,
            sensor=replace(config.sensor, use_mock=True),
            calendar=replace(config.calendar, use_mock=True),
        )

    sensor: ClimateSensor
    if config.sensor.use_mock:
        sensor = MockDHT11Sensor()
    else:
        sensor = DHT11Sensor(
            device_path=config.sensor.iio_device_path,
            retries=config.sensor.read_retries,
            retry_delay_seconds=config.sensor.retry_delay_seconds,
        )

    calendar_client: CalendarReader
    if config.calendar.use_mock:
        calendar_client = MockCalendarClient()
    else:
        calendar_client = GoogleCalendarClient(
            calendar_id=config.calendar.calendar_id,
            credentials_path=config.calendar.credentials_path,
            token_path=config.calendar.token_path,
            lookahead_days=config.calendar.lookahead_days,
            max_events=config.calendar.max_events,
        )

    store = DashboardStore(
        sensor=sensor,
        calendar_client=calendar_client,
        sensor_interval_seconds=config.sensor.poll_interval_seconds,
        calendar_interval_seconds=config.calendar.poll_interval_seconds,
    )

    if not has_gui_runtime():
        if config.sensor.use_mock and config.calendar.use_mock:
            store.poll_sensor_once()
            store.poll_calendar_once()
            try:
                render_terminal_preview(store.snapshot(), config)
            finally:
                store.stop()
            return
        raise RuntimeError(
            "GUI runtime unavailable (missing tkinter/customtkinter or display). "
            "Run with --mock for terminal preview or install GUI dependencies via `uv sync`."
        )

    from pi_dashboard.ui.app import DashboardApp

    store.start()
    try:
        app = DashboardApp(config=config, store=store)
        app.mainloop()
    finally:
        store.stop()


if __name__ == "__main__":
    main()
