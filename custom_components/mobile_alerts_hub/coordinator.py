"""Data update coordinator for Mobile Alerts Hub."""

from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import MobileAlertsApi, MobileAlertsApiError
from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)


class MobileAlertsCoordinator(DataUpdateCoordinator[list[dict[str, Any]]]):
    """Poll all sensors configured on one Mobile Alerts hub.

    Manages periodic polling of device measurements from the Mobile Alerts API.
    Handles transient errors gracefully with automatic retries via the base
    DataUpdateCoordinator class.
    """

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        api: MobileAlertsApi,
        interval: int,
    ) -> None:
        """Initialize coordinator.

        Args:
            hass: Home Assistant instance.
            entry: The hub's config entry.
            api: Mobile Alerts API client.
            interval: Update interval in seconds.
        """
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN}_{entry.entry_id}",
            update_interval=timedelta(seconds=interval),
        )
        self.api = api
        self.hub_device_id: str | None = None

    async def _async_update_data(self) -> list[dict[str, Any]]:
        """Fetch latest measurement data from API.

        Returns:
            List of device data including current measurements.

        Raises:
            UpdateFailed: If API communication fails.
        """
        try:
            return await self.api.async_get_last_measurement()
        except MobileAlertsApiError as err:
            raise UpdateFailed(str(err)) from err
