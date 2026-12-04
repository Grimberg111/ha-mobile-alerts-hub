"""Sensor entities for Mobile Alerts."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigSubentry
from homeassistant.const import PERCENTAGE, UnitOfPressure, UnitOfTemperature
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import MobileAlertsConfigEntry
from .const import (
    CONF_DEVICE_ID,
    IGNORED_KEYS,
    SUBENTRY_TYPE_SENSOR,
    TIMESTAMP_KEYS,
    get_measurement,
)
from .entity import MobileAlertsEntity

# Public API field names. Fields unknown to this integration are also exposed.
# Each entry maps API field key to (friendly_name, unit_of_measurement, device_class).
# Some device types return multiple sensor values (t1, t2, t3, etc.).
FIELD_INFO: dict[str, tuple[str, str | None, SensorDeviceClass | None]] = {
    "t": ("Temperature", UnitOfTemperature.CELSIUS, SensorDeviceClass.TEMPERATURE),
    "t1": ("Temperature", UnitOfTemperature.CELSIUS, SensorDeviceClass.TEMPERATURE),
    "t2": ("Temperature 2", UnitOfTemperature.CELSIUS, SensorDeviceClass.TEMPERATURE),
    "t3": ("Temperature 3", UnitOfTemperature.CELSIUS, SensorDeviceClass.TEMPERATURE),
    "t4": ("Temperature 4", UnitOfTemperature.CELSIUS, SensorDeviceClass.TEMPERATURE),
    "h": ("Humidity", PERCENTAGE, SensorDeviceClass.HUMIDITY),
    "h1": ("Humidity 1", PERCENTAGE, SensorDeviceClass.HUMIDITY),
    "h2": ("Humidity 2", PERCENTAGE, SensorDeviceClass.HUMIDITY),
    "h3": ("Humidity 3", PERCENTAGE, SensorDeviceClass.HUMIDITY),
    "h4": ("Humidity 4", PERCENTAGE, SensorDeviceClass.HUMIDITY),
    "ap": ("Air pressure", UnitOfPressure.HPA, SensorDeviceClass.ATMOSPHERIC_PRESSURE),
    "p": ("Pressure", UnitOfPressure.HPA, SensorDeviceClass.ATMOSPHERIC_PRESSURE),
    "r": ("Rain", "mm", SensorDeviceClass.PRECIPITATION),
    "rf": ("Rain flips", None, None),
    "ws": ("Wind speed", "m/s", SensorDeviceClass.WIND_SPEED),
    "wg": ("Wind gust", "m/s", SensorDeviceClass.WIND_SPEED),
    "wd": ("Wind direction", None, None),
}


def _coerce(value: Any) -> Any:
    """Convert JSON numeric strings to numbers, retaining ordinary text.

    Handles comma as decimal separator and converts integers to int type
    when appropriate.

    Args:
        value: Any JSON-deserialized value.

    Returns:
        Coerced value (number, string, or None).
    """
    if not isinstance(value, str):
        return value
    text = value.strip()
    if not text:
        return None
    try:
        number = float(text.replace(",", "."))
        return (
            int(number)
            if number.is_integer() and "." not in text and "," not in text
            else number
        )
    except ValueError:
        return text


def _is_entity_value(value: Any) -> bool:
    """Check if value is suitable for creating a sensor entity.

    Filters out None, dicts, lists, tuples, sets, and booleans.

    Args:
        value: Value to check.

    Returns:
        True if value should become a sensor entity.
    """
    return value is not None and not isinstance(value, (dict, list, tuple, set, bool))


async def async_setup_entry(
    hass: HomeAssistant,
    entry: MobileAlertsConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up sensors for the Mobile Alerts sensors of a hub.

    Dynamically discovers and creates sensor entities for all numeric/text
    measurement values returned by the API. Continuously discovers new sensors
    as a device reports new measurement types. Entities are added under the
    subentry that configures their sensor.

    Args:
        hass: Home Assistant instance.
        entry: The hub's config entry.
        async_add_entities: Callback to register new entities.
    """
    coordinator = entry.runtime_data
    subentries = {
        subentry.data[CONF_DEVICE_ID]: subentry
        for subentry in entry.get_subentries_of_type(SUBENTRY_TYPE_SENSOR)
    }
    known: set[tuple[str, str]] = set()

    @callback
    def discover() -> None:
        for device in coordinator.data:
            device_id = str(device.get("deviceid", "")).upper()
            if (subentry := subentries.get(device_id)) is None:
                continue
            new_entities: list[SensorEntity] = []
            for key, value in get_measurement(device).items():
                if (
                    (device_id, key) in known
                    or key in IGNORED_KEYS
                    or not _is_entity_value(value)
                ):
                    continue
                known.add((device_id, key))
                new_entities.append(
                    MobileAlertsMeasurementSensor(entry, subentry, key)
                )
            if (device_id, "lastseen") not in known:
                known.add((device_id, "lastseen"))
                new_entities.append(MobileAlertsLastSeenSensor(entry, subentry))
            if new_entities:
                async_add_entities(
                    new_entities, config_subentry_id=subentry.subentry_id
                )

    discover()
    entry.async_on_unload(coordinator.async_add_listener(discover))


class MobileAlertsMeasurementSensor(MobileAlertsEntity, SensorEntity):
    """Sensor entity for Mobile Alerts device measurements.

    Dynamically discovers and creates sensor entities for all numeric and
    text measurement values returned by the API (temperature, humidity, etc.).
    """

    def __init__(
        self,
        entry: MobileAlertsConfigEntry,
        subentry: ConfigSubentry,
        key: str,
    ) -> None:
        """Initialize measurement sensor.

        Args:
            entry: The hub's config entry.
            subentry: Subentry of the sensor this measurement belongs to.
            key: Measurement key (e.g., 't' for temperature, 'h' for humidity).
        """
        super().__init__(entry, subentry)
        self.key = key
        info = FIELD_INFO.get(key)
        sensor_name = info[0] if info else key.replace("_", " ").upper()
        self._attr_name = sensor_name
        self._attr_unique_id = f"{entry.entry_id}_{self.device_id}_{key}"
        if key in TIMESTAMP_KEYS:
            self._attr_device_class = SensorDeviceClass.TIMESTAMP
        elif info:
            self._attr_native_unit_of_measurement = info[1]
            self._attr_device_class = info[2]
            if isinstance(_coerce(self._get_measurement_value()), (int, float)):
                self._attr_state_class = SensorStateClass.MEASUREMENT

    def _get_measurement_value(self) -> Any:
        return get_measurement(self._device_data).get(self.key)

    @property
    def native_value(self) -> Any:
        value = _coerce(self._get_measurement_value())
        if self.key in TIMESTAMP_KEYS and isinstance(value, (int, float)):
            return datetime.fromtimestamp(value, UTC)
        return value


class MobileAlertsLastSeenSensor(MobileAlertsEntity, SensorEntity):
    """Sensor for device last seen timestamp.

    Tracks when the device was last seen communicating with the Mobile Alerts API.
    """

    _attr_device_class = SensorDeviceClass.TIMESTAMP

    def __init__(
        self,
        entry: MobileAlertsConfigEntry,
        subentry: ConfigSubentry,
    ) -> None:
        """Initialize last seen sensor.

        Args:
            entry: The hub's config entry.
            subentry: Subentry of the sensor this entity belongs to.
        """
        super().__init__(entry, subentry)
        self._attr_name = "Last seen"
        self._attr_unique_id = f"{entry.entry_id}_{self.device_id}_lastseen"

    @property
    def native_value(self) -> datetime | None:
        """Return last seen timestamp as datetime."""
        value = _coerce(self._device_data.get("lastseen"))
        return datetime.fromtimestamp(value, UTC) if isinstance(value, (int, float)) else None
