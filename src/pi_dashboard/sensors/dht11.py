"""Kernel IIO sysfs DHT11 sensor reader (no adafruit_dht or gpiod imports)."""

from __future__ import annotations

import time
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from pi_dashboard.models import ClimateReading
from pi_dashboard.sensors.base import SensorReadError

DEFAULT_IIO_ROOT = Path("/sys/bus/iio/devices")
TEMP_FILENAME = "in_temp_input"
HUMIDITY_FILENAME = "in_humidityrelative_input"


def find_dht11_sysfs_dir(iio_root: Path = DEFAULT_IIO_ROOT) -> Path:
    """Locate the kernel IIO sysfs directory exposed by the dht11 overlay."""
    if not iio_root.is_dir():
        raise SensorReadError(
            f"IIO sysfs directory not found at {iio_root}. "
            "Enable dtoverlay=dht11,gpiopin=4 in /boot/firmware/config.txt and reboot."
        )

    for candidate in sorted(iio_root.glob("iio:device*")):
        temp_file = candidate / TEMP_FILENAME
        hum_file = candidate / HUMIDITY_FILENAME
        if not (temp_file.is_file() and hum_file.is_file()):
            continue

        name_file = candidate / "name"
        if name_file.is_file():
            try:
                device_name = name_file.read_text(encoding="utf-8").strip().lower()
            except OSError:
                continue
            if "dht11" not in device_name:
                continue

        return candidate

    raise SensorReadError(
        f"No DHT11 IIO device found under {iio_root}. "
        "Enable dtoverlay=dht11,gpiopin=4 in /boot/firmware/config.txt and reboot."
    )


class DHT11Sensor:
    """Reads temperature and humidity from Linux kernel IIO sysfs files."""

    def __init__(
        self,
        device_path: Path | None = None,
        iio_root: Path = DEFAULT_IIO_ROOT,
        retries: int = 3,
        retry_delay_seconds: float = 2.0,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        self._device_path = device_path
        self._iio_root = iio_root
        self._retries = max(1, retries)
        self._retry_delay_seconds = retry_delay_seconds
        self._sleep = sleep_fn

    def _resolve_device_dir(self) -> Path:
        if self._device_path is not None:
            return self._device_path
        return find_dht11_sysfs_dir(self._iio_root)

    def read(self) -> ClimateReading:
        """Read millidegree/milli-percent sysfs files with bounded retries on I/O errors."""
        device_dir = self._resolve_device_dir()
        temp_file = device_dir / TEMP_FILENAME
        hum_file = device_dir / HUMIDITY_FILENAME

        if not (temp_file.is_file() and hum_file.is_file()):
            raise SensorReadError(
                f"DHT11 sysfs files missing in {device_dir} "
                f"(expected {TEMP_FILENAME} and {HUMIDITY_FILENAME})."
            )

        last_error: Exception | None = None
        for attempt in range(1, self._retries + 1):
            try:
                temp_raw = temp_file.read_text(encoding="utf-8").strip()
                hum_raw = hum_file.read_text(encoding="utf-8").strip()
                temp_c = int(temp_raw) / 1000.0
                humidity = int(hum_raw) / 1000.0

                return ClimateReading(
                    temperature_c=temp_c,
                    humidity=humidity,
                    recorded_at=datetime.now().astimezone(),
                    source="dht11-sysfs",
                )
            except (OSError, ValueError) as exc:
                last_error = exc
                if attempt < self._retries:
                    self._sleep(self._retry_delay_seconds)

        raise SensorReadError(
            f"DHT11 sysfs read failed after {self._retries} attempts at {device_dir}: {last_error}"
        ) from last_error

    def close(self) -> None:
        """No-op for stateless sysfs file reads."""
        return
