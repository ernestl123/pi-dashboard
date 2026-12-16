"""Tests for configuration loading from settings.toml and .env."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from pi_dashboard.config import load_config


class LoadConfigTests(unittest.TestCase):
    """Verify TOML parsing, .env overrides, and validation."""

    def test_loads_settings_and_dotenv_overrides(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "config").mkdir()
            (root / "config" / "settings.toml").write_text(
                "\n".join(
                    [
                        "[display]",
                        "width = 800",
                        "height = 480",
                        "fullscreen = false",
                        "clock_24h = true",
                        "",
                        "[sensor]",
                        'iio_device_path = ""',
                        'temperature_unit = "F"',
                        "poll_interval_seconds = 10",
                        "",
                        "[calendar]",
                        'calendar_id = "primary"',
                        "lookahead_days = 5",
                    ]
                ),
                encoding="utf-8",
            )
            (root / ".env").write_text(
                "\n".join(
                    [
                        "PI_DASHBOARD_MOCK_SENSOR=true",
                        "PI_DASHBOARD_IIO_PATH=/sys/bus/iio/devices/iio:device1",
                        "PI_DASHBOARD_MOCK_CALENDAR=true",
                        "GOOGLE_CALENDAR_ID=family@group.calendar.google.com",
                        "GOOGLE_TOKEN_PATH=custom/token.json",
                    ]
                ),
                encoding="utf-8",
            )

            with patch.dict(os.environ, {}, clear=True):
                cfg = load_config(root)

            self.assertFalse(cfg.display.fullscreen)
            self.assertTrue(cfg.display.clock_24h)
            self.assertEqual(cfg.sensor.iio_device_path, Path("/sys/bus/iio/devices/iio:device1"))
            self.assertEqual(cfg.sensor.temperature_unit, "F")
            self.assertEqual(cfg.sensor.poll_interval_seconds, 10)
            self.assertTrue(cfg.sensor.use_mock)
            self.assertTrue(cfg.calendar.use_mock)
            self.assertEqual(cfg.calendar.calendar_id, "family@group.calendar.google.com")
            self.assertEqual(cfg.calendar.token_path, root / "custom" / "token.json")
            self.assertEqual(cfg.calendar.lookahead_days, 5)

    def test_invalid_temperature_unit_raises_value_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "config").mkdir()
            (root / "config" / "settings.toml").write_text(
                '[sensor]\ntemperature_unit = "K"\n',
                encoding="utf-8",
            )
            with patch.dict(os.environ, {}, clear=True):
                with self.assertRaises(ValueError):
                    load_config(root)
