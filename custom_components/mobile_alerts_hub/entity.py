"""Base entities for Mobile Alerts Hub."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigSubentry
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import MobileAlertsConfigEntry
from .const import CONF_DEVICE_ID
from .coordinator import MobileAlertsCoordinator
from .helpers import sensor_device_info


class MobileAlertsEntity(CoordinatorEntity[MobileAlertsCoordinator]):
    """Base entity for one Mobile Alerts sensor, configured as a subentry."""

    _attr_has_entity_name = True

    def __init__(
        self, entry: MobileAlertsConfigEntry, subentry: ConfigSubentry
    ) -> None:
        """Initialize the entity for the sensor of the given subentry."""
        super().__init__(entry.runtime_data)
        self.entry = entry
        self.device_id: str = subentry.data[CONF_DEVICE_ID]
        self._attr_device_info = sensor_device_info(
            subentry, self.coordinator.hub_device_id
        )

    @property
    def _device_data(self) -> dict[str, Any]:
        """Return this entity's device data from the latest coordinator update."""
        for device in self.coordinator.data:
            if str(device.get("deviceid", "")).upper() == self.device_id:
                return device
        return {}
