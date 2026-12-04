"""Binary sensors for battery and phone-ID alert flags."""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.config_entries import ConfigSubentry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import MobileAlertsConfigEntry
from .const import (
    CONF_DEVICE_ID,
    GENERIC_BOOL_KEYS,
    SUBENTRY_TYPE_SENSOR,
    get_measurement,
)
from .entity import MobileAlertsEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: MobileAlertsConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up binary sensors for the Mobile Alerts sensors of a hub.

    Creates low battery sensors and warning sensors per device.
    Dynamically discovers sensors as new device warnings appear.
    Entities are added under the subentry that configures their sensor.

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
    def discover_warning_flags() -> None:
        for device in coordinator.data:
            device_id = str(device.get("deviceid", "")).upper()
            if (subentry := subentries.get(device_id)) is None:
                continue
            found: list[BinarySensorEntity] = []
            if (device_id, "lowbattery") not in known:
                known.add((device_id, "lowbattery"))
                found.append(MobileAlertsLowBatterySensor(entry, subentry))
            if coordinator.api.phone_id:
                if (device_id, "warning") not in known:
                    known.add((device_id, "warning"))
                    found.append(MobileAlertsAnyWarningSensor(entry, subentry))
                for key, value in get_measurement(device).items():
                    if (
                        isinstance(value, bool)
                        and key not in GENERIC_BOOL_KEYS
                        and (device_id, key) not in known
                    ):
                        known.add((device_id, key))
                        found.append(MobileAlertsWarningSensor(entry, subentry, key))
            if found:
                async_add_entities(found, config_subentry_id=subentry.subentry_id)

    discover_warning_flags()
    entry.async_on_unload(coordinator.async_add_listener(discover_warning_flags))


class MobileAlertsLowBatterySensor(MobileAlertsEntity, BinarySensorEntity):
    """Binary sensor for low battery status.

    Monitors the device's battery level and indicates when it's low.
    Reads the device-level low battery flag, or the measurement's "lb" field.
    """

    _attr_device_class = BinarySensorDeviceClass.BATTERY

    def __init__(
        self, entry: MobileAlertsConfigEntry, subentry: ConfigSubentry
    ) -> None:
        """Initialize low battery sensor.

        Args:
            entry: The hub's config entry.
            subentry: Subentry of the sensor this entity belongs to.
        """
        super().__init__(entry, subentry)
        self._attr_name = "Battery Status"
        self._attr_unique_id = f"{entry.entry_id}_{self.device_id}_low_battery"

    @property
    def is_on(self) -> bool | None:
        data = self._device_data
        value = data.get(
            "lowbat", data.get("lowbattery", get_measurement(data).get("lb"))
        )
        return bool(value) if value is not None else None


class MobileAlertsAnyWarningSensor(MobileAlertsEntity, BinarySensorEntity):
    """Binary sensor for any warning condition.

    Indicates if any warning flag is active on the device. Shows details
    of all active warnings in extra state attributes.
    Only active when a phone_id is configured.
    """

    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    def __init__(
        self, entry: MobileAlertsConfigEntry, subentry: ConfigSubentry
    ) -> None:
        """Initialize warning sensor.

        Args:
            entry: The hub's config entry.
            subentry: Subentry of the sensor this entity belongs to.
        """
        super().__init__(entry, subentry)
        self._attr_name = "Warning"
        self._attr_unique_id = f"{entry.entry_id}_{self.device_id}_warning"

    @property
    def is_on(self) -> bool:
        return any(
            value
            for key, value in get_measurement(self._device_data).items()
            if isinstance(value, bool) and key not in GENERIC_BOOL_KEYS
        )

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            key: value
            for key, value in get_measurement(self._device_data).items()
            if isinstance(value, bool) and key not in GENERIC_BOOL_KEYS
        }


class MobileAlertsWarningSensor(MobileAlertsEntity, BinarySensorEntity):
    """Binary sensor for individual device warning conditions.

    Dynamically created for each boolean warning flag returned by the API.
    Examples: temperature alert, humidity alert, etc.
    Only active when a phone_id is configured.
    """

    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    def __init__(
        self,
        entry: MobileAlertsConfigEntry,
        subentry: ConfigSubentry,
        key: str,
    ) -> None:
        """Initialize individual warning sensor.

        Args:
            entry: The hub's config entry.
            subentry: Subentry of the sensor this entity belongs to.
            key: Warning flag key (e.g., 't_w' for temperature warning).
        """
        super().__init__(entry, subentry)
        self.key = key
        self._attr_name = f"Warning {key.upper()}"
        self._attr_unique_id = f"{entry.entry_id}_{self.device_id}_warning_{key}"

    @property
    def is_on(self) -> bool | None:
        value = get_measurement(self._device_data).get(self.key)
        return value if isinstance(value, bool) else None
