"""Tests for DHT11 sensor reader, retry logic, and ClimateReading helpers."""

from __future__ import annotations

import unittest
from datetime import datetime, timezone

from pi_dashboard.models import ClimateReading
from pi_dashboard.sensors import DHT11Sensor, MockDHT11Sensor, SensorReadError


class _FlakyDevice:
    """Fake adafruit_dht.DHT11 device for testing retries and cleanup."""

    def __init__(self, responses: list[tuple[float | None, float | None] | Exception]) -> None:
        self._responses = list(responses)
        self.calls = 0
        self.exited = False

    def _next(self) -> tuple[float | None, float | None]:
        item = self._responses[self.calls]
        self.calls += 1
        if isinstance(item, Exception):
            raise item
        return item

    @property
    def temperature(self) -> float | None:
        self._current = self._next()
        return self._current[0]

    @property
    def humidity(self) -> float | None:
        return self._current[1]

    def exit(self) -> None:
        self.exited = True


class DHT11SensorTests(unittest.TestCase):
    """Verify retry behavior, hardware cleanup, and climate model helpers."""

    def test_recovers_after_transient_runtime_error(self) -> None:
        fake = _FlakyDevice(
            [
                RuntimeError("Checksum did not validate"),
                (23.5, 49.0),
            ]
        )
        sleeps: list[float] = []
        sensor = DHT11Sensor(
            gpio_pin=4,
            retries=3,
            retry_delay_seconds=1.5,
            device_factory=lambda _pin: fake,
            sleep_fn=sleeps.append,
        )

        reading = sensor.read()
        self.assertEqual(reading.temperature_c, 23.5)
        self.assertEqual(reading.humidity, 49.0)
        self.assertEqual(sleeps, [1.5])
        sensor.close()
        self.assertTrue(fake.exited)

    def test_raises_sensor_read_error_when_retries_exhausted(self) -> None:
        fake = _FlakyDevice(
            [
                RuntimeError("Timeout 1"),
                RuntimeError("Timeout 2"),
            ]
        )
        sleeps: list[float] = []
        sensor = DHT11Sensor(
            gpio_pin=4,
            retries=2,
            retry_delay_seconds=2.0,
            device_factory=lambda _pin: fake,
            sleep_fn=sleeps.append,
        )

        with self.assertRaises(SensorReadError):
            sensor.read()
        self.assertEqual(sleeps, [2.0])

    def test_empty_reading_retries_and_fails(self) -> None:
        fake = _FlakyDevice([(None, 50.0)])
        sensor = DHT11Sensor(
            gpio_pin=4,
            retries=1,
            device_factory=lambda _pin: fake,
            sleep_fn=lambda _s: None,
        )
        with self.assertRaises(SensorReadError):
            sensor.read()

    def test_non_runtime_error_closes_device_immediately(self) -> None:
        fake = _FlakyDevice([OSError("GPIO permission denied")])
        sensor = DHT11Sensor(
            gpio_pin=4,
            retries=3,
            device_factory=lambda _pin: fake,
            sleep_fn=lambda _s: None,
        )
        with self.assertRaises(SensorReadError):
            sensor.read()
        self.assertTrue(fake.exited)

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
