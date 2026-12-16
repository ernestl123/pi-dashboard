"""Userspace DHT11 sensor reader for Raspberry Pi OS Trixie."""

from __future__ import annotations

import time
from collections.abc import Callable
from datetime import datetime
from typing import Any

from pi_dashboard.models import ClimateReading
from pi_dashboard.sensors.base import SensorReadError


def _create_adafruit_dht11(gpio_pin: int) -> Any:
    """Instantiate adafruit_dht.DHT11 with use_pulseio=False for Trixie libgpiod3."""
    import adafruit_dht
    import board

    pin_attr = f"D{gpio_pin}"
    pin = getattr(board, pin_attr, None)
    if pin is None:
        raise SensorReadError(f"Unsupported GPIO pin for Blinka board module: {pin_attr}")

    # Bypass libgpiod_pulsein (which expects legacy libgpiod.so.2 on Debian Trixie).
    return adafruit_dht.DHT11(pin, use_pulseio=False)


class DHT11Sensor:
    """Reads temperature and humidity from a DHT11 sensor with retry handling."""

    def __init__(
        self,
        gpio_pin: int = 4,
        retries: int = 3,
        retry_delay_seconds: float = 2.0,
        device_factory: Callable[[int], Any] | None = None,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        self._gpio_pin = gpio_pin
        self._retries = max(1, retries)
        self._retry_delay_seconds = retry_delay_seconds
        self._device_factory = device_factory or _create_adafruit_dht11
        self._sleep = sleep_fn
        self._device: Any | None = None

    def _ensure_device(self) -> Any:
        if self._device is None:
            self._device = self._device_factory(self._gpio_pin)
        return self._device

    def read(self) -> ClimateReading:
        """Poll the DHT11 with bounded retries on transient checksum/timing errors."""
        last_error: Exception | None = None

        for attempt in range(1, self._retries + 1):
            try:
                device = self._ensure_device()
                temp_c = device.temperature
                humidity = device.humidity
                if temp_c is None or humidity is None:
                    raise RuntimeError("DHT11 returned empty reading")

                return ClimateReading(
                    temperature_c=float(temp_c),
                    humidity=float(humidity),
                    recorded_at=datetime.now().astimezone(),
                    source="dht11",
                )
            except RuntimeError as exc:
                last_error = exc
                if attempt < self._retries:
                    self._sleep(self._retry_delay_seconds)
            except Exception as exc:
                self.close()
                raise SensorReadError(f"DHT11 hardware failure on GPIO{self._gpio_pin}: {exc}") from exc

        raise SensorReadError(
            f"DHT11 failed after {self._retries} attempts on GPIO{self._gpio_pin}: {last_error}"
        ) from last_error

    def close(self) -> None:
        """Release GPIO lines held by the DHT11 driver."""
        if self._device is not None:
            exit_fn = getattr(self._device, "exit", None)
            if callable(exit_fn):
                exit_fn()
            self._device = None
