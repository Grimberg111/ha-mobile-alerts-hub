"""Config, options and sensor subentry flows for Mobile Alerts Hub."""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    ConfigSubentryFlow,
    OptionsFlow,
    SubentryFlowResult,
)
from homeassistant.const import CONF_NAME
from homeassistant.core import callback
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import (
    MobileAlertsApi,
    MobileAlertsApiError,
    MobileAlertsDeviceNotFoundError,
    MobileAlertsRateLimitError,
)
from .const import (
    CONF_AREA_ID,
    CONF_DEVICE_ID,
    CONF_DEVICE_NAME,
    CONF_PHONE_ID,
    CONF_SCAN_INTERVAL,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    MIN_SCAN_INTERVAL,
    SUBENTRY_TYPE_SENSOR,
    normalize_device_id,
)

_LOGGER = logging.getLogger(__name__)


def _settings_schema(phone_id: str, scan_interval: int) -> dict[vol.Marker, Any]:
    """Return the form fields shared by hub setup and hub options."""
    return {
        vol.Optional(CONF_PHONE_ID, default=phone_id): str,
        vol.Required(CONF_SCAN_INTERVAL, default=scan_interval): vol.All(
            vol.Coerce(int), vol.Range(min=MIN_SCAN_INTERVAL)
        ),
    }


class MobileAlertsConfigFlow(ConfigFlow, domain=DOMAIN):
    """Config flow that creates a Mobile Alerts hub.

    Sensors are added to the hub afterwards as "sensor" subentries, with the
    "Add sensor" button on the hub's integration page.
    """

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the hub setup form."""
        if user_input is not None:
            hub_name = user_input[CONF_DEVICE_NAME].strip()
            phone_id = user_input.get(CONF_PHONE_ID, "").strip()

            await self.async_set_unique_id(phone_id or hub_name)
            self._abort_if_unique_id_configured()

            data = {
                CONF_DEVICE_NAME: hub_name,
                CONF_SCAN_INTERVAL: user_input[CONF_SCAN_INTERVAL],
            }
            if phone_id:
                data[CONF_PHONE_ID] = phone_id

            _LOGGER.info("Created Mobile Alerts hub: %s", hub_name)
            return self.async_create_entry(title=hub_name, data=data)

        user_input = user_input or {}
        schema = vol.Schema(
            {
                vol.Required(
                    CONF_DEVICE_NAME,
                    default=user_input.get(CONF_DEVICE_NAME, "Mobile Alerts"),
                ): str,
                **_settings_schema(
                    user_input.get(CONF_PHONE_ID, ""),
                    user_input.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
                ),
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> MobileAlertsOptionsFlow:
        """Get the options flow for a hub."""
        return MobileAlertsOptionsFlow()

    @classmethod
    @callback
    def async_get_supported_subentry_types(
        cls, config_entry: ConfigEntry
    ) -> dict[str, type[ConfigSubentryFlow]]:
        """Return the subentry types a hub supports."""
        return {SUBENTRY_TYPE_SENSOR: SensorSubentryFlow}


class MobileAlertsOptionsFlow(OptionsFlow):
    """Options flow for a hub's phone ID and polling interval."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the hub settings form."""
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)

        entry = self.config_entry
        phone_id = entry.options.get(CONF_PHONE_ID, entry.data.get(CONF_PHONE_ID, ""))
        scan_interval = entry.options.get(
            CONF_SCAN_INTERVAL,
            entry.data.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
        )
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(_settings_schema(phone_id, scan_interval)),
        )


class SensorSubentryFlow(ConfigSubentryFlow):
    """Flow that adds one Mobile Alerts sensor to a hub."""

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Ask for the sensor ID, an optional name and an optional area."""
        errors: dict[str, str] = {}
        if user_input is not None:
            device_id = normalize_device_id(user_input[CONF_DEVICE_ID])
            if device_id is None:
                errors[CONF_DEVICE_ID] = "invalid_device_id"
            elif self._is_configured(device_id):
                return self.async_abort(reason="already_configured")
            elif error := await self._async_validate(device_id):
                errors["base"] = error
            else:
                data = {CONF_DEVICE_ID: device_id}
                if area_id := user_input.get(CONF_AREA_ID):
                    data[CONF_AREA_ID] = area_id
                return self.async_create_entry(
                    title=user_input.get(CONF_NAME, "").strip() or device_id,
                    data=data,
                    unique_id=device_id,
                )

        schema = vol.Schema(
            {
                vol.Required(CONF_DEVICE_ID): str,
                vol.Optional(CONF_NAME): str,
                vol.Optional(CONF_AREA_ID): selector.AreaSelector(),
            }
        )
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(schema, user_input),
            errors=errors,
        )

    def _is_configured(self, device_id: str) -> bool:
        """Return whether a sensor ID already belongs to any hub."""
        return any(
            subentry.unique_id == device_id
            for entry in self.hass.config_entries.async_entries(DOMAIN)
            for subentry in entry.subentries.values()
        )

    async def _async_validate(self, device_id: str) -> str | None:
        """Check that the API knows the sensor; return an error key if not."""
        entry = self._get_entry()
        phone_id = entry.options.get(CONF_PHONE_ID, entry.data.get(CONF_PHONE_ID))
        api = MobileAlertsApi(async_get_clientsession(self.hass), [device_id], phone_id)
        try:
            devices = await api.async_get_last_measurement()
        except MobileAlertsRateLimitError:
            return "rate_limited"
        except MobileAlertsDeviceNotFoundError:
            return "device_not_found"
        except MobileAlertsApiError:
            return "cannot_connect"
        if not any(
            str(device.get("deviceid", "")).upper() == device_id for device in devices
        ):
            return "device_not_found"
        return None
