"""Sensor protocol and exception definitions."""

from __future__ import annotations

from typing import Protocol

from pi_dashboard.models import ClimateReading


class SensorReadError(RuntimeError):
    """Raised when a sensor fails to yield a valid reading after retries."""


class ClimateSensor(Protocol):
    """Contract implemented by hardware and mock climate sensors."""

    def read(self) -> ClimateReading:
        """Read current temperature and humidity, or raise SensorReadError."""

    def close(self) -> None:
        """Release underlying GPIO or hardware resources."""
