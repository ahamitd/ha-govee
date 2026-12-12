"""DataUpdateCoordinator for Govee."""

from __future__ import annotations

import asyncio
from datetime import timedelta
import logging
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import GoveeApiClient, GoveeApiError, GoveeDevice, GoveeRateLimitError
from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)


class GoveeDataUpdateCoordinator(DataUpdateCoordinator[dict[str, GoveeDevice]]):
    """Coordinator managing Govee device list, scenes, and polling state."""

    def __init__(
        self,
        hass: HomeAssistant,
        client: GoveeApiClient,
        scan_interval: int,
        enable_scenes: bool = True,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=scan_interval),
        )
        self.client = client
        self.enable_scenes = enable_scenes
        self.devices: dict[str, GoveeDevice] = {}

    async def async_initialize(self) -> None:
        """Fetch devices and (optionally) scenes once at startup."""
        device_list = await self.client.async_get_devices()
        self.devices = {dev.unique_key: dev for dev in device_list}
        _LOGGER.info("Discovered %d Govee physical device(s)", len(self.devices))

        if self.enable_scenes:
            await self.async_refresh_scenes()

    async def async_refresh_scenes(self) -> None:
        """Fetch preset & DIY scenes for all devices safely."""
        for dev in self.devices.values():
            dev.scenes = await self.client.async_get_device_scenes(dev)
            await asyncio.sleep(0.15)
        self.async_set_updated_data(self.devices)

    async def _async_update_data(self) -> dict[str, GoveeDevice]:
        """Poll state for all discovered Govee devices."""
        if not self.devices:
            try:
                await self.async_initialize()
            except GoveeApiError as err:
                raise UpdateFailed(f"Failed to fetch Govee devices: {err}") from err

        for dev in self.devices.values():
            try:
                state = await self.client.async_get_device_state(dev.sku, dev.device_id)
                dev.state.update(state)
            except GoveeRateLimitError as err:
                _LOGGER.warning("Govee rate limit reached during poll: %s", err)
                break
            except GoveeApiError as err:
                _LOGGER.warning(
                    "Could not update state for %s (%s): %s", dev.name, dev.sku, err
                )
            await asyncio.sleep(0.1)

        return self.devices

    async def async_send_command(
        self,
        device_key: str,
        capability_type: str,
        instance: str,
        value: Any,
        optimistic_updates: dict[str, Any] | None = None,
    ) -> None:
        """Send a control command and optimistically update local state."""
        dev = self.devices.get(device_key)
        if not dev:
            return

        await self.client.async_control_device(
            dev.sku, dev.device_id, capability_type, instance, value
        )

        if optimistic_updates:
            dev.state.update(optimistic_updates)
        else:
            dev.state[instance] = value
            dev.state[f"{capability_type}:{instance}"] = value

        self.async_set_updated_data(self.devices)
