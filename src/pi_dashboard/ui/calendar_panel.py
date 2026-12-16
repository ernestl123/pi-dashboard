"""Read-only Google Calendar agenda panel tailored for 800x480 touchscreen."""

from __future__ import annotations

from datetime import datetime

import customtkinter as ctk

from pi_dashboard.models import CalendarEvent, SyncStatus
from pi_dashboard.ui.formatting import (
    format_age,
    format_event_countdown,
    format_event_time_range,
)


class CalendarPanel(ctk.CTkFrame):
    """Right-column card displaying highlighted next event and scrollable agenda."""

    def __init__(self, master: ctk.CTkBaseClass, clock_24h: bool = False) -> None:
        super().__init__(master, corner_radius=12)
        self._clock_24h = clock_24h
        self._last_signature: tuple[object, ...] | None = None

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        header_row = ctk.CTkFrame(self, fg_color="transparent")
        header_row.grid(row=0, column=0, padx=16, pady=(16, 6), sticky="ew")
        header_row.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            header_row,
            text="CALENDAR AGENDA",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color=("#4B5563", "#9CA3AF"),
        ).grid(row=0, column=0, sticky="w")

        self._sync_label = ctk.CTkLabel(
            header_row,
            text="Syncing...",
            font=ctk.CTkFont(size=12),
            text_color=("#6B7280", "#9CA3AF"),
        )
        self._sync_label.grid(row=0, column=1, sticky="e")

        self._highlight_card = ctk.CTkFrame(
            self,
            corner_radius=10,
            fg_color=("#DBEAFE", "#1E293B"),
        )
        self._highlight_card.grid(row=1, column=0, padx=16, pady=(2, 10), sticky="ew")
        self._highlight_card.grid_columnconfigure(0, weight=1)

        self._highlight_badge = ctk.CTkLabel(
            self._highlight_card,
            text="UP NEXT",
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color=("#1D4ED8", "#60A5FA"),
        )
        self._highlight_badge.grid(row=0, column=0, padx=12, pady=(8, 0), sticky="w")

        self._highlight_title = ctk.CTkLabel(
            self._highlight_card,
            text="Loading events...",
            font=ctk.CTkFont(size=18, weight="bold"),
            anchor="w",
        )
        self._highlight_title.grid(row=1, column=0, padx=12, pady=(2, 0), sticky="ew")

        self._highlight_meta = ctk.CTkLabel(
            self._highlight_card,
            text="",
            font=ctk.CTkFont(size=13),
            text_color=("#4B5563", "#CBD5E1"),
            anchor="w",
        )
        self._highlight_meta.grid(row=2, column=0, padx=12, pady=(0, 8), sticky="ew")

        self._scroll_frame = ctk.CTkScrollableFrame(
            self,
            corner_radius=8,
            fg_color="transparent",
        )
        self._scroll_frame.grid(row=2, column=0, padx=10, pady=(0, 10), sticky="nsew")
        self._scroll_frame.grid_columnconfigure(0, weight=1)

    def _rebuild_list(self, events: tuple[CalendarEvent, ...], now: datetime) -> None:
        for child in self._scroll_frame.winfo_children():
            child.destroy()

        if not events:
            ctk.CTkLabel(
                self._scroll_frame,
                text="No upcoming events in the next 7 days.",
                font=ctk.CTkFont(size=14),
                text_color=("#6B7280", "#9CA3AF"),
            ).grid(row=0, column=0, padx=8, pady=20, sticky="w")
            return

        for idx, event in enumerate(events[1:] if len(events) > 1 else ()):
            row_card = ctk.CTkFrame(
                self._scroll_frame,
                corner_radius=8,
                fg_color=("#F3F4F6", "#232936"),
            )
            row_card.grid(row=idx, column=0, padx=4, pady=4, sticky="ew")
            row_card.grid_columnconfigure(0, weight=1)

            ctk.CTkLabel(
                row_card,
                text=event.summary,
                font=ctk.CTkFont(size=15, weight="bold"),
                anchor="w",
            ).grid(row=0, column=0, padx=12, pady=(8, 0), sticky="ew")

            subtitle = format_event_time_range(event, now, self._clock_24h)
            if event.location:
                subtitle = f"{subtitle}  •  {event.location}"

            ctk.CTkLabel(
                row_card,
                text=subtitle,
                font=ctk.CTkFont(size=12),
                text_color=("#4B5563", "#9CA3AF"),
                anchor="w",
            ).grid(row=1, column=0, padx=12, pady=(0, 8), sticky="ew")

    def update_view(
        self,
        events: tuple[CalendarEvent, ...],
        status: SyncStatus,
        now: datetime,
    ) -> None:
        """Refresh agenda cards and sync indicator."""
        if status.error:
            self._sync_label.configure(
                text="Sync error",
                text_color=("#DC2626", "#F87171"),
            )
        elif status.last_success is not None:
            self._sync_label.configure(
                text=f"Synced {format_age(status.last_success, now)}",
                text_color=("#6B7280", "#9CA3AF"),
            )

        if events:
            next_event = events[0]
            countdown = format_event_countdown(next_event, now)
            time_range = format_event_time_range(next_event, now, self._clock_24h)
            meta = f"{time_range}  •  {next_event.location}" if next_event.location else time_range
            self._highlight_badge.configure(text=f"UP NEXT  •  {countdown.upper()}")
            self._highlight_title.configure(text=next_event.summary)
            self._highlight_meta.configure(text=meta)
        elif status.error:
            self._highlight_badge.configure(text="CALENDAR UNAVAILABLE")
            self._highlight_title.configure(text="Check OAuth credentials")
            self._highlight_meta.configure(text=status.error[:72])
        else:
            self._highlight_badge.configure(text="CLEAR SCHEDULE")
            self._highlight_title.configure(text="No upcoming events")
            self._highlight_meta.configure(text="You are free for now.")

        signature = (
            tuple((e.event_id, e.summary, e.start, e.end, e.location) for e in events),
            now.strftime("%Y-%m-%d %H:%M"),
        )
        if signature != self._last_signature:
            self._rebuild_list(events, now)
            self._last_signature = signature
