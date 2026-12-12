"""The Govee integration (Direct Cloud OpenAPI v1, no MQTT required)."""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.helpers import config_validation as cv, device_registry as dr
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import GoveeApiClient
from .const import (
    CAP_SEGMENT_COLOR,
    CONF_API_KEY,
    CONF_EMAIL,
    CONF_ENABLE_SCENES,
    CONF_IGNORE_GROUPS,
    CONF_PASSWORD,
    CONF_SCAN_INTERVAL,
    DEFAULT_ENABLE_SCENES,
    DEFAULT_IGNORE_GROUPS,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    INST_SEGMENT_BRIGHTNESS,
    INST_SEGMENT_RGB,
    PLATFORMS,
)
from .coordinator import GoveeDataUpdateCoordinator

_LOGGER = logging.getLogger(__name__)

SERVICE_REFRESH_SCENES = "refresh_scenes"
SERVICE_SET_SEGMENT_COLOR = "set_segment_color"
SERVICE_SET_SEGMENT_BRIGHTNESS = "set_segment_brightness"

SCHEMA_SET_SEGMENT_COLOR = vol.Schema(
    {
        vol.Required("device_id"): cv.string,
        vol.Required("segments"): vol.All(cv.ensure_list, [vol.Coerce(int)]),
        vol.Required("rgb_color"): vol.All(
            vol.ExactSequence((vol.Coerce(int), vol.Coerce(int), vol.Coerce(int))),
        ),
    }
)

SCHEMA_SET_SEGMENT_BRIGHTNESS = vol.Schema(
    {
        vol.Required("device_id"): cv.string,
        vol.Required("segments"): vol.All(cv.ensure_list, [vol.Coerce(int)]),
        vol.Required("brightness"): vol.All(vol.Coerce(int), vol.Range(min=0, max=100)),
    }
)


def _find_device_by_ha_device_id(
    hass: HomeAssistant, ha_device_id: str
) -> tuple[GoveeDataUpdateCoordinator, str] | None:
    """Resolve a Home Assistant device_id (or raw Govee device_id) to coordinator + key."""
    dev_reg = dr.async_get(hass)
    ha_dev = dev_reg.async_get(ha_device_id)
    target_govee_ids: set[str] = {ha_device_id}
    if ha_dev:
        for domain, identifier in ha_dev.identifiers:
            if domain == DOMAIN:
                target_govee_ids.add(identifier)

    for coord in hass.data.get(DOMAIN, {}).values():
        if not isinstance(coord, GoveeDataUpdateCoordinator):
            continue
        for key, gdev in coord.devices.items():
            if gdev.device_id in target_govee_ids or key in target_govee_ids:
                return coord, key
    return None


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Govee from a config entry."""
    session = async_get_clientsession(hass)
    client = GoveeApiClient(
        session=session,
        api_key=entry.data[CONF_API_KEY],
        email=entry.data.get(CONF_EMAIL) or None,
        password=entry.data.get(CONF_PASSWORD) or None,
        ignore_groups=entry.options.get(CONF_IGNORE_GROUPS, DEFAULT_IGNORE_GROUPS),
    )

    scan_interval = int(entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL))
    enable_scenes = bool(entry.options.get(CONF_ENABLE_SCENES, DEFAULT_ENABLE_SCENES))

    coordinator = GoveeDataUpdateCoordinator(
        hass=hass,
        client=client,
        scan_interval=scan_interval,
        enable_scenes=enable_scenes,
    )

    await coordinator.async_initialize()
    await coordinator.async_config_entry_first_refresh()

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_reload_entry))

    _async_register_services(hass)
    return True


def _async_register_services(hass: HomeAssistant) -> None:
    """Register domain services once."""
    if not hass.services.has_service(DOMAIN, SERVICE_REFRESH_SCENES):

        async def _handle_refresh_scenes(_call: ServiceCall) -> None:
            for coord in hass.data.get(DOMAIN, {}).values():
                if isinstance(coord, GoveeDataUpdateCoordinator):
                    await coord.async_refresh_scenes()

        hass.services.async_register(DOMAIN, SERVICE_REFRESH_SCENES, _handle_refresh_scenes)

    if not hass.services.has_service(DOMAIN, SERVICE_SET_SEGMENT_COLOR):

        async def _handle_set_segment_color(call: ServiceCall) -> None:
            found = _find_device_by_ha_device_id(hass, call.data["device_id"])
            if not found:
                _LOGGER.warning("Govee device not found for set_segment_color: %s", call.data["device_id"])
                return
            coord, key = found
            r, g, b = call.data["rgb_color"]
            rgb_int = (int(r) << 16) | (int(g) << 8) | int(b)
            payload: dict[str, Any] = {
                "segment": call.data["segments"],
                "rgb": rgb_int,
            }
            await coord.async_send_command(key, CAP_SEGMENT_COLOR, INST_SEGMENT_RGB, payload)

        hass.services.async_register(
            DOMAIN,
            SERVICE_SET_SEGMENT_COLOR,
            _handle_set_segment_color,
            schema=SCHEMA_SET_SEGMENT_COLOR,
        )

    if not hass.services.has_service(DOMAIN, SERVICE_SET_SEGMENT_BRIGHTNESS):

        async def _handle_set_segment_brightness(call: ServiceCall) -> None:
            found = _find_device_by_ha_device_id(hass, call.data["device_id"])
            if not found:
                _LOGGER.warning("Govee device not found for set_segment_brightness: %s", call.data["device_id"])
                return
            coord, key = found
            payload: dict[str, Any] = {
                "segment": call.data["segments"],
                "brightness": int(call.data["brightness"]),
            }
            await coord.async_send_command(
                key, CAP_SEGMENT_COLOR, INST_SEGMENT_BRIGHTNESS, payload
            )

        hass.services.async_register(
            DOMAIN,
            SERVICE_SET_SEGMENT_BRIGHTNESS,
            _handle_set_segment_brightness,
            schema=SCHEMA_SET_SEGMENT_BRIGHTNESS,
        )


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data[DOMAIN].pop(entry.entry_id, None)
    return unload_ok


async def _async_reload_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload config entry when options change."""
    await hass.config_entries.async_reload(entry.entry_id)
