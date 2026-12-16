"""Pure formatting helpers for clock, climate freshness, and calendar agenda."""

from __future__ import annotations

from datetime import datetime

from pi_dashboard.models import CalendarEvent


def format_clock(now: datetime, clock_24h: bool) -> tuple[str, str]:
    """Return (time_str, date_str) formatted for the dashboard header."""
    if clock_24h:
        time_str = now.strftime("%H:%M")
    else:
        time_str = now.strftime("%I:%M %p").lstrip("0")
    date_str = now.strftime("%a, %b %d").replace(" 0", " ")
    return time_str, date_str


def format_age(recorded_at: datetime, now: datetime) -> str:
    """Return a concise relative age label like 'just now', '12s ago', or '3m ago'."""
    seconds = max(0, int((now - recorded_at).total_seconds()))
    if seconds < 5:
        return "just now"
    if seconds < 60:
        return f"{seconds}s ago"
    minutes = seconds // 60
    if minutes < 60:
        return f"{minutes}m ago"
    hours = minutes // 60
    return f"{hours}h ago"


def format_event_time_range(event: CalendarEvent, now: datetime, clock_24h: bool) -> str:
    """Return a compact day + time label for an agenda row."""
    local_now_date = now.date()
    event_date = event.start.date()

    if event_date == local_now_date:
        day_label = "Today"
    elif (event_date - local_now_date).days == 1:
        day_label = "Tomorrow"
    else:
        day_label = event.start.strftime("%a %b %d").replace(" 0", " ")

    if event.is_all_day:
        return f"{day_label} · All day"

    if clock_24h:
        start_str = event.start.strftime("%H:%M")
        end_str = event.end.strftime("%H:%M")
    else:
        start_str = event.start.strftime("%I:%M%p").lstrip("0").lower()
        end_str = event.end.strftime("%I:%M%p").lstrip("0").lower()

    return f"{day_label} · {start_str} - {end_str}"


def format_event_countdown(event: CalendarEvent, now: datetime) -> str:
    """Return a short status badge for the next upcoming or active event."""
    if event.is_all_day:
        if event.start.date() == now.date():
            return "Today"
        days = max(1, (event.start.date() - now.date()).days)
        return f"In {days}d"

    if event.start <= now < event.end:
        return "Happening now"

    minutes = max(1, int((event.start - now).total_seconds() // 60))
    if minutes < 60:
        return f"In {minutes}m"
    hours, rem = divmod(minutes, 60)
    if hours < 24:
        return f"In {hours}h {rem}m" if rem else f"In {hours}h"
    days = hours // 24
    return f"In {days}d"
