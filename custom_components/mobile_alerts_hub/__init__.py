"""Mobile Alerts Hub integration for Home Assistant."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import MobileAlertsApi
from .const import (
    CONF_AREA_ID,
    CONF_DEVICE_ID,
    CONF_DEVICE_NAME,
    CONF_PHONE_ID,
    CONF_SCAN_INTERVAL,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    SUBENTRY_TYPE_SENSOR,
)
from .coordinator import MobileAlertsCoordinator
from .helpers import sensor_device_info

PLATFORMS = [Platform.SENSOR, Platform.BINARY_SENSOR]
type MobileAlertsConfigEntry = ConfigEntry[MobileAlertsCoordinator]


async def async_setup_entry(
    hass: HomeAssistant, entry: MobileAlertsConfigEntry
) -> bool:
    """Set up a Mobile Alerts hub and the sensors added to it as subentries."""
    phone_id = entry.options.get(CONF_PHONE_ID, entry.data.get(CONF_PHONE_ID))
    interval = entry.options.get(
        CONF_SCAN_INTERVAL, entry.data.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
    )
    sensors = entry.get_subentries_of_type(SUBENTRY_TYPE_SENSOR)
    device_ids = [subentry.data[CONF_DEVICE_ID] for subentry in sensors]
    api = MobileAlertsApi(async_get_clientsession(hass), device_ids, phone_id)
    coordinator = MobileAlertsCoordinator(hass, entry, api, int(interval))

    device_registry = dr.async_get(hass)
    hub_device = device_registry.async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, entry.entry_id)},
        name=entry.data.get(CONF_DEVICE_NAME, entry.title),
        manufacturer="Mobile Alerts",
        model="Mobile Alerts hub",
    )
    coordinator.hub_device_id = hub_device.id

    # Register every sensor's device up front, so it is listed under its
    # subentry even before the API has reported any measurement for it.
    area_registry = ar.async_get(hass)
    for subentry in sensors:
        area_id = subentry.data.get(CONF_AREA_ID)
        area = area_registry.async_get_area(area_id) if area_id else None
        device_registry.async_get_or_create_from_info(
            config_entry_id=entry.entry_id,
            config_subentry_id=subentry.subentry_id,
            device_info=sensor_device_info(
                subentry, hub_device.id, area.name if area else None
            ),
        )

    if device_ids:
        await coordinator.async_config_entry_first_refresh()
    else:
        coordinator.data = []
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    # Adding or removing a sensor subentry, or changing the options, updates
    # the entry; reload it so the API client polls the new set of sensors.
    entry.async_on_unload(entry.add_update_listener(_async_reload_entry))
    return True


async def async_unload_entry(
    hass: HomeAssistant, entry: MobileAlertsConfigEntry
) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def _async_reload_entry(
    hass: HomeAssistant, entry: MobileAlertsConfigEntry
) -> None:
    hass.config_entries.async_schedule_reload(entry.entry_id)
