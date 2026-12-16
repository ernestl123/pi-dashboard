"""Mocked test UI runner with CustomTkinter GUI and Rich terminal fallback."""

from __future__ import annotations

import argparse
import os
from dataclasses import replace
from datetime import datetime
from pathlib import Path

from pi_dashboard.calendar_sync import MockCalendarClient
from pi_dashboard.config import AppConfig, load_config
from pi_dashboard.models import DashboardSnapshot
from pi_dashboard.sensors import MockDHT11Sensor
from pi_dashboard.state import DashboardStore
from pi_dashboard.ui.formatting import (
    format_age,
    format_clock,
    format_event_countdown,
    format_event_time_range,
)


def build_mock_config(project_root: Path | None = None) -> AppConfig:
    """Create a windowed AppConfig with mocked DHT11 and Google Calendar."""
    base = load_config(project_root)
    return replace(
        base,
        display=replace(base.display, fullscreen=False),
        sensor=replace(base.sensor, use_mock=True),
        calendar=replace(base.calendar, use_mock=True),
    )


def build_mock_store(config: AppConfig) -> DashboardStore:
    """Create a DashboardStore populated immediately from mock providers."""
    store = DashboardStore(
        sensor=MockDHT11Sensor(),
        calendar_client=MockCalendarClient(),
        sensor_interval_seconds=config.sensor.poll_interval_seconds,
        calendar_interval_seconds=config.calendar.poll_interval_seconds,
    )
    store.poll_sensor_once()
    store.poll_calendar_once()
    return store


def has_gui_runtime() -> bool:
    """Return True when tkinter, customtkinter, and a graphical display are available."""
    if not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        return False
    try:
        import customtkinter  # noqa: F401
        import tkinter  # noqa: F401
    except ImportError:
        return False
    return True


def render_terminal_preview(
    snapshot: DashboardSnapshot,
    config: AppConfig,
    now: datetime | None = None,
) -> str:
    """Render an 800x480-proportioned terminal dashboard preview using Rich."""
    from rich.console import Console
    from rich.layout import Layout
    from rich.panel import Panel
    from rich.table import Table
    from rich.text import Text

    current = now or datetime.now().astimezone()
    time_str, date_str = format_clock(current, config.display.clock_24h)
    sensor_badge = "[green]DHT11 MOCK OK[/]" if snapshot.climate_status.ok else "[red]DHT11 ERR[/]"
    cal_badge = "[green]Calendar MOCK OK[/]" if snapshot.calendar_status.ok else "[red]Calendar ERR[/]"

    header_grid = Table.grid(expand=True)
    header_grid.add_column(justify="left", ratio=2)
    header_grid.add_column(justify="right", ratio=2)
    header_grid.add_row(
        f"[bold white]{time_str}[/]  [dim]{date_str}[/]",
        f"{sensor_badge}  •  {cal_badge}   [black on bright_cyan] Refresh [/]",
    )

    if snapshot.climate is not None:
        unit = config.sensor.temperature_unit
        temp_val = snapshot.climate.temperature_in(unit)
        climate_body = Text.from_markup(
            f"[dim]INDOOR CLIMATE (GPIO{config.sensor.gpio_pin} MOCK)[/]   "
            f"[bold black on white] °{unit} [/]\n\n"
            f"[bold bright_white]{temp_val:.1f}°{unit}[/]\n\n"
            f"[dim]HUMIDITY[/]\n"
            f"[bold cyan]{snapshot.climate.humidity:.0f}%[/]\n\n"
            f"[bold black on bright_green] {snapshot.climate.comfort_label()} [/]\n\n"
            f"[dim]Updated {format_age(snapshot.climate.recorded_at, current)}[/]"
        )
    else:
        climate_body = Text("Waiting for DHT11 reading...", style="yellow")

    agenda_lines: list[str] = []
    if snapshot.events:
        first = snapshot.events[0]
        countdown = format_event_countdown(first, current).upper()
        first_range = format_event_time_range(first, current, config.display.clock_24h)
        first_loc = f"  •  {first.location}" if first.location else ""
        agenda_lines.append(
            f"[bold bright_blue]UP NEXT • {countdown}[/]\n"
            f"[bold white]{first.summary}[/]\n"
            f"[cyan]{first_range}{first_loc}[/]\n"
        )
        for event in snapshot.events[1:]:
            ev_range = format_event_time_range(event, current, config.display.clock_24h)
            ev_loc = f"  •  {event.location}" if event.location else ""
            agenda_lines.append(
                f"• [bold]{event.summary}[/]\n  [dim]{ev_range}{ev_loc}[/]"
            )
    else:
        agenda_lines.append("[dim]No upcoming events.[/]")

    layout = Layout(name="root")
    layout.split_column(
        Layout(Panel(header_grid, title="Pi Home Dashboard (800x480 Mock Preview)", border_style="bright_blue"), size=3),
        Layout(name="body"),
    )
    layout["body"].split_row(
        Layout(Panel(climate_body, border_style="cyan"), ratio=35),
        Layout(Panel("\n".join(agenda_lines), title="CALENDAR AGENDA (MOCK)", border_style="blue"), ratio=65),
    )

    console = Console(record=True, width=96, force_terminal=True)
    console.print(layout, height=20)
    return console.export_text()


def run_test_ui(hold_seconds: float | None = None, force_terminal: bool = False) -> str:
    """Display the mocked dashboard via CustomTkinter GUI or Rich terminal fallback."""
    config = build_mock_config()
    store = build_mock_store(config)

    if not force_terminal and has_gui_runtime():
        from pi_dashboard.main import _configure_tcl_tk_env
        from pi_dashboard.ui.app import DashboardApp

        _configure_tcl_tk_env()
        auto_close_ms = int(hold_seconds * 1000) if hold_seconds is not None else None
        store.start()
        try:
            app = DashboardApp(config=config, store=store, auto_close_ms=auto_close_ms)
            app.mainloop()
        finally:
            store.stop()
        return "gui"

    try:
        snapshot = store.snapshot()
        return render_terminal_preview(snapshot, config)
    finally:
        store.stop()


def main(argv: list[str] | None = None) -> None:
    """CLI entrypoint for launching the mocked test UI."""
    parser = argparse.ArgumentParser(description="Display mocked Pi Dashboard test UI")
    parser.add_argument(
        "--hold-seconds",
        type=float,
        default=None,
        help="Automatically close GUI window after N seconds",
    )
    parser.add_argument(
        "--terminal",
        action="store_true",
        help="Force terminal preview even if a GUI display is available",
    )
    args = parser.parse_args(argv)
    run_test_ui(hold_seconds=args.hold_seconds, force_terminal=args.terminal)


if __name__ == "__main__":
    main()
