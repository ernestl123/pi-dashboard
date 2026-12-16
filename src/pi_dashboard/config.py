"""Application configuration loader combining settings.toml and .env."""

from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class DisplayConfig:
    """Touchscreen window and theme settings."""

    width: int = 800
    height: int = 480
    fullscreen: bool = True
    appearance_mode: str = "dark"
    color_theme: str = "blue"
    clock_24h: bool = False


@dataclass(frozen=True, slots=True)
class SensorConfig:
    """DHT11 kernel IIO sysfs polling settings."""

    iio_device_path: Path | None = None
    temperature_unit: str = "C"
    poll_interval_seconds: int = 5
    read_retries: int = 3
    retry_delay_seconds: float = 2.0
    stale_after_seconds: int = 60
    use_mock: bool = False


@dataclass(frozen=True, slots=True)
class CalendarConfig:
    """Google Calendar read-only sync settings."""

    calendar_id: str = "primary"
    poll_interval_seconds: int = 300
    lookahead_days: int = 7
    max_events: int = 12
    credentials_path: Path = Path("secrets/credentials.json")
    token_path: Path = Path("secrets/token.json")
    use_mock: bool = False


@dataclass(frozen=True, slots=True)
class AppConfig:
    """Root typed configuration object."""

    project_root: Path
    display: DisplayConfig
    sensor: SensorConfig
    calendar: CalendarConfig


def _load_dotenv_file(env_path: Path) -> None:
    """Load environment variables from .env without overriding existing env vars."""
    if not env_path.is_file():
        return
    try:
        from dotenv import load_dotenv

        load_dotenv(env_path, override=False)
        return
    except ImportError:
        pass

    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip("'\"")
        if key:
            os.environ.setdefault(key, value)


def _env_bool(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _resolve_path(project_root: Path, raw_path: str) -> Path:
    candidate = Path(raw_path)
    if candidate.is_absolute():
        return candidate
    return project_root / candidate


def load_config(project_root: Path | None = None) -> AppConfig:
    """Load configuration from config/settings.toml and .env under project_root."""
    root = (project_root or Path(os.environ.get("PI_DASHBOARD_ROOT", Path.cwd()))).resolve()
    _load_dotenv_file(root / ".env")

    settings_file = root / "config" / "settings.toml"
    raw: dict[str, dict[str, object]] = {}
    if settings_file.is_file():
        with settings_file.open("rb") as fh:
            raw = tomllib.load(fh)

    display_raw = raw.get("display", {})
    sensor_raw = raw.get("sensor", {})
    calendar_raw = raw.get("calendar", {})

    display = DisplayConfig(
        width=int(display_raw.get("width", 800)),
        height=int(display_raw.get("height", 480)),
        fullscreen=bool(display_raw.get("fullscreen", True)),
        appearance_mode=str(display_raw.get("appearance_mode", "dark")),
        color_theme=str(display_raw.get("color_theme", "blue")),
        clock_24h=bool(display_raw.get("clock_24h", False)),
    )

    unit = str(sensor_raw.get("temperature_unit", "C")).strip().upper()
    if unit not in {"C", "F"}:
        raise ValueError(f"Invalid temperature_unit in settings.toml: {unit!r}")

    raw_iio_path = os.environ.get("PI_DASHBOARD_IIO_PATH")
    if raw_iio_path is None:
        toml_iio = str(sensor_raw.get("iio_device_path", "")).strip()
        raw_iio_path = toml_iio or None
    else:
        raw_iio_path = raw_iio_path.strip() or None

    sensor = SensorConfig(
        iio_device_path=Path(raw_iio_path) if raw_iio_path else None,
        temperature_unit=unit,
        poll_interval_seconds=max(2, int(sensor_raw.get("poll_interval_seconds", 5))),
        read_retries=max(1, int(sensor_raw.get("read_retries", 3))),
        retry_delay_seconds=max(0.5, float(sensor_raw.get("retry_delay_seconds", 2.0))),
        stale_after_seconds=max(10, int(sensor_raw.get("stale_after_seconds", 60))),
        use_mock=_env_bool("PI_DASHBOARD_MOCK_SENSOR", False),
    )

    calendar_id = os.environ.get("GOOGLE_CALENDAR_ID") or str(
        calendar_raw.get("calendar_id", "primary")
    )
    creds_raw = os.environ.get("GOOGLE_CREDENTIALS_PATH", "secrets/credentials.json")
    token_raw = os.environ.get("GOOGLE_TOKEN_PATH", "secrets/token.json")

    calendar = CalendarConfig(
        calendar_id=calendar_id,
        poll_interval_seconds=max(30, int(calendar_raw.get("poll_interval_seconds", 300))),
        lookahead_days=max(1, int(calendar_raw.get("lookahead_days", 7))),
        max_events=max(1, int(calendar_raw.get("max_events", 12))),
        credentials_path=_resolve_path(root, creds_raw),
        token_path=_resolve_path(root, token_raw),
        use_mock=_env_bool("PI_DASHBOARD_MOCK_CALENDAR", False),
    )

    return AppConfig(
        project_root=root,
        display=display,
        sensor=sensor,
        calendar=calendar,
    )
