"""Mock DHT11 sensor for off-Pi development and testing."""

from __future__ import annotations

import math
import time
from datetime import datetime

from pi_dashboard.models import ClimateReading


class MockDHT11Sensor:
    """Produces smooth, realistic simulated temperature and humidity values."""

    def __init__(self, base_temp_c: float = 22.0, base_humidity: float = 48.0) -> None:
        self._base_temp_c = base_temp_c
        self._base_humidity = base_humidity

    def read(self) -> ClimateReading:
        """Return a deterministic-looking oscillating climate reading."""
        phase = time.monotonic() / 15.0
        temp_c = round(self._base_temp_c + math.sin(phase) * 1.2, 1)
        humidity = round(self._base_humidity + math.cos(phase) * 3.5, 1)
        return ClimateReading(
            temperature_c=temp_c,
            humidity=humidity,
            recorded_at=datetime.now().astimezone(),
            source="mock-dht11",
        )

    def close(self) -> None:
        """No-op for simulated sensor."""
        return
