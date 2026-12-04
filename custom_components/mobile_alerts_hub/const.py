"""Constants for the Mobile Alerts Hub integration."""

import re
from typing import Any

DOMAIN = "mobile_alerts_hub"

CONF_AREA_ID = "area_id"
CONF_DEVICE_ID = "device_id"
CONF_DEVICE_NAME = "device_name"
CONF_PHONE_ID = "phone_id"
CONF_SCAN_INTERVAL = "scan_interval"

DEFAULT_SCAN_INTERVAL = 60
MIN_SCAN_INTERVAL = 20
API_URL = "https://www.data199.com/api/pv1/device/lastmeasurement"

# Each Mobile Alerts sensor is a config subentry of the hub.
SUBENTRY_TYPE_SENSOR = "sensor"

DEVICE_ID_RE = re.compile(r"^[0-9A-Fa-f]{12}$")


def normalize_device_id(raw: str) -> str | None:
    """Normalize and validate a sensor ID, or return None if invalid."""
    device_id = raw.strip().upper()
    return device_id if DEVICE_ID_RE.fullmatch(device_id) else None


# Battery status keys
BATTERY_LOW_KEYS = {"lowbat", "lowbattery", "lb"}
GENERIC_BOOL_KEYS = {"lb", "pr"}
TIMESTAMP_KEYS = {"ts", "timestamp"}
# Metadata rather than measurements
IGNORED_KEYS = {"idx", "c", "lb", "pr", "sc"}


def get_measurement(data: dict[str, Any]) -> dict[str, Any]:
    """Extract measurement dict from API response data.

    Handles API variant that may wrap measurement in a list.

    Args:
        data: Device data from API response.

    Returns:
        Measurement dictionary, or empty dict if not found.
    """
    value = data.get("measurement")
    # Be tolerant of an API variant wrapping the measurement object in a list.
    if isinstance(value, list) and value and isinstance(value[0], dict):
        value = value[0]
    return value if isinstance(value, dict) else {}
