"""Root CustomTkinter application window for the 800x480 touchscreen."""

from __future__ import annotations

from datetime import datetime
import threading

import customtkinter as ctk

from pi_dashboard.config import AppConfig
from pi_dashboard.display_power import turn_off_screen
from pi_dashboard.state.store import DashboardStore
from pi_dashboard.ui.calendar_panel import CalendarPanel
from pi_dashboard.ui.climate_panel import ClimatePanel
from pi_dashboard.ui.header import HeaderBar


class DashboardApp(ctk.CTk):
    """Main fullscreen touchscreen dashboard window."""

    def __init__(
        self,
        config: AppConfig,
        store: DashboardStore,
        auto_close_ms: int | None = None,
    ) -> None:
        super().__init__()
        self._config = config
        self._store = store
        self._fullscreen = config.display.fullscreen
        self._after_id: str | None = None

        ctk.set_appearance_mode(config.display.appearance_mode)
        ctk.set_default_color_theme(config.display.color_theme)

        self.title("Pi Home Dashboard")
        self.geometry(f"{config.display.width}x{config.display.height}")
        self.minsize(config.display.width, config.display.height)
        if self._fullscreen:
            self.attributes("-fullscreen", True)

        self.bind("<Escape>", self._toggle_fullscreen)
        self.protocol("WM_DELETE_WINDOW", self._on_close)

        self.grid_columnconfigure(0, weight=35, uniform="cols")
        self.grid_columnconfigure(1, weight=65, uniform="cols")
        self.grid_rowconfigure(1, weight=1)

        self._header = HeaderBar(
            self,
            clock_24h=config.display.clock_24h,
            on_refresh=self._store.trigger_calendar_refresh,
            on_screen_off=self._handle_screen_off,
        )
        self._header.grid(row=0, column=0, columnspan=2, padx=10, pady=(10, 6), sticky="ew")

        self._climate_panel = ClimatePanel(
            self,
            initial_unit=config.sensor.temperature_unit,
            stale_after_seconds=config.sensor.stale_after_seconds,
        )
        self._climate_panel.grid(row=1, column=0, padx=(10, 6), pady=(0, 10), sticky="nsew")

        self._calendar_panel = CalendarPanel(
            self,
            clock_24h=config.display.clock_24h,
        )
        self._calendar_panel.grid(row=1, column=1, padx=(6, 10), pady=(0, 10), sticky="nsew")

        self._refresh_loop()
        if auto_close_ms is not None and auto_close_ms > 0:
            self.after(auto_close_ms, self._on_close)

    def _handle_screen_off(self) -> None:
        threading.Thread(target=turn_off_screen, name="screen-off", daemon=True).start()

    def _toggle_fullscreen(self, _event: object | None = None) -> None:
        self._fullscreen = not self._fullscreen
        self.attributes("-fullscreen", self._fullscreen)

    def _refresh_loop(self) -> None:
        snapshot = self._store.snapshot()
        now = datetime.now().astimezone()
        self._header.update_view(now, snapshot.climate_status, snapshot.calendar_status)
        self._climate_panel.update_view(snapshot.climate, snapshot.climate_status, now)
        self._calendar_panel.update_view(snapshot.events, snapshot.calendar_status, now)
        self._after_id = self.after(1000, self._refresh_loop)

    def _on_close(self) -> None:
        if self._after_id is not None:
            self.after_cancel(self._after_id)
            self._after_id = None
        self._store.stop()
        self.destroy()
