"""Top header bar displaying live clock, system health, and refresh button."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime

import customtkinter as ctk

from pi_dashboard.models import SyncStatus
from pi_dashboard.ui.formatting import format_clock


class HeaderBar(ctk.CTkFrame):
    """Touch-friendly top header strip for the 800x480 display."""

    def __init__(
        self,
        master: ctk.CTkBaseClass,
        clock_24h: bool,
        on_refresh: Callable[[], None],
        on_screen_off: Callable[[], None] | None = None,
    ) -> None:
        super().__init__(master, height=58, corner_radius=10)
        self._clock_24h = clock_24h
        self._on_refresh = on_refresh
        self._on_screen_off = on_screen_off or (lambda: None)
        self.grid_propagate(False)
        self.grid_columnconfigure(1, weight=1)

        self._time_label = ctk.CTkLabel(
            self,
            text="--:--",
            font=ctk.CTkFont(size=24, weight="bold"),
        )
        self._time_label.grid(row=0, column=0, padx=(16, 8), pady=10, sticky="w")

        self._date_label = ctk.CTkLabel(
            self,
            text="---",
            font=ctk.CTkFont(size=15),
            text_color=("#4B5563", "#9CA3AF"),
        )
        self._date_label.grid(row=0, column=1, padx=4, pady=10, sticky="w")

        self._status_label = ctk.CTkLabel(
            self,
            text="Starting...",
            font=ctk.CTkFont(size=13),
            text_color=("#4B5563", "#9CA3AF"),
        )
        self._status_label.grid(row=0, column=2, padx=(8, 10), pady=10, sticky="e")

        self._refresh_btn = ctk.CTkButton(
            self,
            text="Refresh",
            width=90,
            height=38,
            font=ctk.CTkFont(size=14, weight="bold"),
            corner_radius=8,
            command=self._on_refresh,
        )
        self._refresh_btn.grid(row=0, column=3, padx=(0, 8), pady=10, sticky="e")

        self._screen_off_btn = ctk.CTkButton(
            self,
            text="Screen Off",
            width=106,
            height=38,
            font=ctk.CTkFont(size=14, weight="bold"),
            corner_radius=8,
            fg_color=("#DC2626", "#991B1B"),
            hover_color=("#B91C1C", "#7F1D1D"),
            command=self._on_screen_off,
        )
        self._screen_off_btn.grid(row=0, column=4, padx=(0, 12), pady=10, sticky="e")

    def update_view(
        self,
        now: datetime,
        sensor_status: SyncStatus,
        calendar_status: SyncStatus,
    ) -> None:
        """Refresh the clock and compact sensor/calendar status indicator."""
        time_str, date_str = format_clock(now, self._clock_24h)
        self._time_label.configure(text=time_str)
        self._date_label.configure(text=date_str)

        sensor_dot = "DHT11 OK" if sensor_status.ok else "DHT11 ERR"
        cal_dot = "Cal OK" if calendar_status.ok else "Cal Sync..."
        if calendar_status.error:
            cal_dot = "Cal ERR"

        all_ok = sensor_status.ok and calendar_status.ok
        color = ("#15803D", "#4ADE80") if all_ok else ("#B45309", "#FBBF24")
        self._status_label.configure(text=f"{sensor_dot}  •  {cal_dot}", text_color=color)
