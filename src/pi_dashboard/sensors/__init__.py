"""Climate sensor interfaces and implementations."""

from pi_dashboard.sensors.base import ClimateSensor, SensorReadError
from pi_dashboard.sensors.dht11 import DHT11Sensor
from pi_dashboard.sensors.mock import MockDHT11Sensor

__all__ = [
    "ClimateSensor",
    "DHT11Sensor",
    "MockDHT11Sensor",
    "SensorReadError",
]
