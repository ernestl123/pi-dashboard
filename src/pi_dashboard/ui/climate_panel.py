"""Climate card displaying DHT11 temperature, humidity, and freshness."""

from __future__ import annotations

from datetime import datetime

import customtkinter as ctk

from pi_dashboard.models import ClimateReading, SyncStatus
from pi_dashboard.ui.formatting import format_age


class ClimatePanel(ctk.CTkFrame):
    """Left-column card showing live DHT11 readings for the 7-inch touchscreen."""

    def __init__(
        self,
        master: ctk.CTkBaseClass,
        initial_unit: str = "C",
        stale_after_seconds: int = 60,
    ) -> None:
        super().__init__(master, corner_radius=12)
        self._unit = initial_unit.upper()
        self._stale_after_seconds = stale_after_seconds
        self._last_reading: ClimateReading | None = None
        self._last_status = SyncStatus()

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(5, weight=1)

        top_row = ctk.CTkFrame(self, fg_color="transparent")
        top_row.grid(row=0, column=0, padx=16, pady=(16, 4), sticky="ew")
        top_row.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            top_row,
            text="INDOOR CLIMATE",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color=("#4B5563", "#9CA3AF"),
        ).grid(row=0, column=0, sticky="w")

        self._unit_btn = ctk.CTkButton(
            top_row,
            text=f"°{self._unit}",
            width=52,
            height=34,
            corner_radius=8,
            font=ctk.CTkFont(size=14, weight="bold"),
            fg_color=("#E5E7EB", "#2B3240"),
            hover_color=("#D1D5DB", "#374151"),
            text_color=("#111827", "#F9FAFB"),
            command=self._toggle_unit,
        )
        self._unit_btn.grid(row=0, column=1, sticky="e")

        self._temp_label = ctk.CTkLabel(
            self,
            text="--.-°",
            font=ctk.CTkFont(size=56, weight="bold"),
        )
        self._temp_label.grid(row=1, column=0, padx=16, pady=(18, 4), sticky="w")

        ctk.CTkLabel(
            self,
            text="HUMIDITY",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=("#4B5563", "#9CA3AF"),
        ).grid(row=2, column=0, padx=16, pady=(18, 0), sticky="w")

        self._humidity_label = ctk.CTkLabel(
            self,
            text="--%",
            font=ctk.CTkFont(size=38, weight="bold"),
            text_color=("#0284C7", "#38BDF8"),
        )
        self._humidity_label.grid(row=3, column=0, padx=16, pady=(2, 10), sticky="w")

        self._comfort_badge = ctk.CTkLabel(
            self,
            text="Waiting for DHT11",
            corner_radius=8,
            fg_color=("#E5E7EB", "#262D3B"),
            padx=12,
            pady=6,
            font=ctk.CTkFont(size=14, weight="bold"),
        )
        self._comfort_badge.grid(row=4, column=0, padx=16, pady=(6, 8), sticky="w")

        self._footer_label = ctk.CTkLabel(
            self,
            text="IIO sysfs · Reading...",
            font=ctk.CTkFont(size=12),
            text_color=("#6B7280", "#9CA3AF"),
            wraplength=230,
            justify="left",
        )
        self._footer_label.grid(row=6, column=0, padx=16, pady=(4, 14), sticky="sw")

    def _toggle_unit(self) -> None:
        self._unit = "F" if self._unit == "C" else "C"
        self._unit_btn.configure(text=f"°{self._unit}")
        self.update_view(self._last_reading, self._last_status, datetime.now().astimezone())

    def update_view(
        self,
        reading: ClimateReading | None,
        status: SyncStatus,
        now: datetime,
    ) -> None:
        """Render the latest temperature, humidity, and sensor health."""
        self._last_reading = reading
        self._last_status = status

        if reading is None:
            self._temp_label.configure(text="--.-°")
            self._humidity_label.configure(text="--%")
            if status.error:
                self._comfort_badge.configure(text="Sensor Offline")
                self._footer_label.configure(
                    text=status.error[:72],
                    text_color=("#DC2626", "#F87171"),
                )
            return

        temp_value = reading.temperature_in(self._unit)
        self._temp_label.configure(text=f"{temp_value:.1f}°{self._unit}")
        self._humidity_label.configure(text=f"{reading.humidity:.0f}%")
        self._comfort_badge.configure(text=reading.comfort_label())

        age_seconds = max(0.0, (now - reading.recorded_at).total_seconds())
        age_text = format_age(reading.recorded_at, now)
        if not status.ok or age_seconds > self._stale_after_seconds:
            self._footer_label.configure(
                text=f"Stale ({age_text}) · retrying sysfs",
                text_color=("#D97706", "#FBBF24"),
            )
        else:
            self._footer_label.configure(
                text=f"Updated {age_text}",
                text_color=("#6B7280", "#9CA3AF"),
            )
