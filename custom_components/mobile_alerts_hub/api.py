"""Mobile Alerts public REST API client."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from aiohttp import ClientError, ClientSession

from .const import API_URL

_LOGGER = logging.getLogger(__name__)


class MobileAlertsApiError(Exception):
    """Base exception for Mobile Alerts API errors.

    Raised for any API communication, validation, or protocol errors.
    """


class MobileAlertsRateLimitError(MobileAlertsApiError):
    """Exception raised when API rate limit is exceeded.

    The API allows a limited number of requests. Retry after a delay.
    """


class MobileAlertsDeviceNotFoundError(MobileAlertsApiError):
    """Exception raised when the API knows none of the requested sensor IDs."""


class MobileAlertsApi:
    """Asynchronous client for the public Mobile Alerts API.

    Handles authentication and fetches device measurement data from the
    Mobile Alerts cloud API. Supports optional phone_id for accessing
    warning/alert flags.
    """

    def __init__(
        self,
        session: ClientSession,
        device_ids: list[str],
        phone_id: str | None = None,
    ) -> None:
        """Initialize API client.

        Args:
            session: aiohttp ClientSession for making requests.
            device_ids: List of 12-character hexadecimal device identifiers.
            phone_id: Optional phone ID for accessing alert flags.
        """
        self._session = session
        self.device_ids = [device_id.upper().strip() for device_id in device_ids]
        self.phone_id = phone_id.strip() if phone_id else None

    async def async_get_last_measurement(self) -> list[dict[str, Any]]:
        """Fetch the latest measurement from Mobile Alerts API.

        Returns:
            Device data including measurement values.

        Raises:
            MobileAlertsApiError: If API communication or data validation fails.
            MobileAlertsRateLimitError: If API rate limit is exceeded.
        """
        if not self.device_ids:
            _LOGGER.debug("No Mobile Alerts device IDs configured; skipping request")
            return []

        payload = {"deviceids": ",".join(self.device_ids)}
        if self.phone_id:
            payload["phoneid"] = self.phone_id
        try:
            async with (
                asyncio.timeout(15),
                self._session.post(API_URL, data=payload) as response,
            ):
                if response.status == 429:
                    _LOGGER.warning(
                        "Mobile Alerts API rate limit reached for devices %s",
                        self.device_ids,
                    )
                    raise MobileAlertsRateLimitError(
                        "Mobile Alerts API rate limit reached"
                    )
                if response.status == 403:
                    _LOGGER.error(
                        "Mobile Alerts API rejected request for devices %s (auth failed)",
                        self.device_ids,
                    )
                    raise MobileAlertsApiError("Mobile Alerts API rejected the request")
                response.raise_for_status()
                result: dict[str, Any] = await response.json(content_type=None)
        except MobileAlertsApiError:
            raise
        except asyncio.TimeoutError as err:
            _LOGGER.error(
                "Timeout communicating with Mobile Alerts API for devices %s",
                self.device_ids,
            )
            raise MobileAlertsApiError(
                f"Timeout communicating with Mobile Alerts: {err}"
            ) from err
        except (ClientError, ValueError) as err:
            _LOGGER.error(
                "Error communicating with Mobile Alerts API for devices %s: %s",
                self.device_ids,
                err,
            )
            raise MobileAlertsApiError(
                f"Could not communicate with Mobile Alerts: {err}"
            ) from err

        if not result.get("success"):
            error_msg = result.get("errormessage", "Unknown Mobile Alerts API error")
            _LOGGER.error(
                "Mobile Alerts API returned error for devices %s: %s",
                self.device_ids,
                error_msg,
            )
            raise MobileAlertsApiError(error_msg)
        devices = result.get("devices") or []
        if not devices:
            _LOGGER.warning(
                "Mobile Alerts API returned no devices for devices %s",
                self.device_ids,
            )
            raise MobileAlertsDeviceNotFoundError(
                "The API returned no device for those sensor IDs"
            )

        for device_id in self.device_ids:
            if not any(
                str(device.get("deviceid", "")).upper() == device_id
                for device in devices
            ):
                _LOGGER.warning(
                    "Mobile Alerts API response missing expected device %s",
                    device_id,
                )

        _LOGGER.debug(
            "Received Mobile Alerts devices %s; count=%s",
            self.device_ids,
            len(devices),
        )
        return devices
