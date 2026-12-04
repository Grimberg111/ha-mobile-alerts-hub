"""Shared helpers for the Mobile Alerts Hub integration."""

from __future__ import annotations

from homeassistant.config_entries import ConfigSubentry
from homeassistant.helpers.device_registry import DeviceInfo

from .const import CONF_DEVICE_ID, DOMAIN


def sensor_device_info(
    subentry: ConfigSubentry,
    hub_device_id: str | None,
    suggested_area: str | None = None,
) -> DeviceInfo:
    """Return the device info of the sensor configured by a subentry."""
    device_id: str = subentry.data[CONF_DEVICE_ID]
    return DeviceInfo(
        identifiers={(DOMAIN, device_id)},
        name=subentry.title,
        manufacturer="Mobile Alerts",
        model="Mobile Alerts sensor",
        serial_number=device_id,
        via_device_id=hub_device_id,
        suggested_area=suggested_area,
    )
