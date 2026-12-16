"""Tests for kernel IIO sysfs DHT11 reader, retry logic, and ClimateReading helpers."""

from __future__ import annotations

import errno
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from pi_dashboard.models import ClimateReading
from pi_dashboard.sensors import (
    DHT11Sensor,
    MockDHT11Sensor,
    SensorReadError,
    find_dht11_sysfs_dir,
)


def _create_iio_device(
    root: Path,
    device_name: str,
    *,
    name_content: str | None = "dht11",
    temp_raw: str | None = "22400",
    humidity_raw: str | None = "48500",
) -> Path:
    dev = root / device_name
    dev.mkdir(parents=True, exist_ok=True)
    if name_content is not None:
        (dev / "name").write_text(f"{name_content}\n", encoding="utf-8")
    if temp_raw is not None:
        (dev / "in_temp_input").write_text(f"{temp_raw}\n", encoding="utf-8")
    if humidity_raw is not None:
        (dev / "in_humidityrelative_input").write_text(f"{humidity_raw}\n", encoding="utf-8")
    return dev


class DHT11SysfsSensorTests(unittest.TestCase):
    """Verify sysfs auto-discovery, millidegree parsing, retries, and error paths."""

    def test_auto_discovers_dht11_and_parses_millidegrees(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            iio_root = Path(tmp)
            _create_iio_device(iio_root, "iio:device0", name_content="ads1015")
            _create_iio_device(
                iio_root,
                "iio:device1",
                name_content="dht11@4",
                temp_raw="23400",
                humidity_raw="51500",
            )

            discovered = find_dht11_sysfs_dir(iio_root)
            self.assertEqual(discovered.name, "iio:device1")

            sensor = DHT11Sensor(iio_root=iio_root)
            reading = sensor.read()
            self.assertAlmostEqual(reading.temperature_c, 23.4)
            self.assertAlmostEqual(reading.humidity, 51.5)
            self.assertEqual(reading.source, "dht11-sysfs")
            sensor.close()

    def test_retries_on_transient_sysfs_io_and_parse_errors(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            dev = _create_iio_device(
                Path(tmp),
                "iio:device0",
                temp_raw="21800",
                humidity_raw="47000",
            )
            sleeps: list[float] = []
            sensor = DHT11Sensor(
                device_path=dev,
                retries=3,
                retry_delay_seconds=1.5,
                sleep_fn=sleeps.append,
            )

            original_read_text = Path.read_text
            calls = {"count": 0}

            def flaky_read_text(self_path: Path, *args: object, **kwargs: object) -> str:
                if self_path.name == "in_temp_input":
                    calls["count"] += 1
                    if calls["count"] == 1:
                        raise OSError(errno.ETIMEDOUT, "Connection timed out")
                    if calls["count"] == 2:
                        return ""
                return original_read_text(self_path, *args, **kwargs)

            with patch.object(Path, "read_text", autospec=True, side_effect=flaky_read_text):
                reading = sensor.read()

            self.assertAlmostEqual(reading.temperature_c, 21.8)
            self.assertAlmostEqual(reading.humidity, 47.0)
            self.assertEqual(sleeps, [1.5, 1.5])

    def test_raises_sensor_read_error_when_retries_exhausted(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            dev = _create_iio_device(Path(tmp), "iio:device0", temp_raw="bad", humidity_raw="50000")
            sleeps: list[float] = []
            sensor = DHT11Sensor(
                device_path=dev,
                retries=2,
                retry_delay_seconds=2.0,
                sleep_fn=sleeps.append,
            )

            with self.assertRaises(SensorReadError):
                sensor.read()
            self.assertEqual(sleeps, [2.0])

    def test_missing_sysfs_device_raises_sensor_read_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            missing_root = Path(tmp) / "nonexistent"
            sensor = DHT11Sensor(iio_root=missing_root)
            with self.assertRaises(SensorReadError):
                sensor.read()

            incomplete_dev = _create_iio_device(
                Path(tmp),
                "iio:device0",
                temp_raw="22000",
                humidity_raw=None,
            )
            explicit_sensor = DHT11Sensor(device_path=incomplete_dev)
            with self.assertRaises(SensorReadError):
                explicit_sensor.read()

    def test_mock_sensor_and_reading_helpers(self) -> None:
        mock = MockDHT11Sensor(base_temp_c=20.0, base_humidity=45.0)
        reading = mock.read()
        self.assertEqual(reading.source, "mock-dht11")
        mock.close()

        sample = ClimateReading(
            temperature_c=20.0,
            humidity=45.0,
            recorded_at=datetime(2026, 12, 15, 12, 0, tzinfo=timezone.utc),
        )
        self.assertAlmostEqual(sample.temperature_in("C"), 20.0)
        self.assertAlmostEqual(sample.temperature_in("F"), 68.0)
        self.assertEqual(sample.comfort_label(), "Comfortable")
