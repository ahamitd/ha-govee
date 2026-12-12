"""Light platform for Govee integration."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.components.light import (
    ATTR_BRIGHTNESS,
    ATTR_COLOR_TEMP_KELVIN,
    ATTR_EFFECT,
    ATTR_RGB_COLOR,
    ColorMode,
    LightEntity,
    LightEntityFeature,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .api import GoveeScene
from .const import (
    CAP_COLOR_SETTING,
    CAP_ON_OFF,
    CAP_RANGE,
    DOMAIN,
    INST_BRIGHTNESS,
    INST_COLOR_RGB,
    INST_COLOR_TEMP,
    INST_POWER_SWITCH,
)
from .coordinator import GoveeDataUpdateCoordinator
from .entity import GoveeEntity

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Govee light entities."""
    coordinator: GoveeDataUpdateCoordinator = hass.data[DOMAIN][entry.entry_id]
    entities = [
        GoveeLightEntity(coordinator, key)
        for key, dev in coordinator.devices.items()
        if dev.is_light
    ]
    async_add_entities(entities)


class GoveeLightEntity(GoveeEntity, LightEntity):
    """Representation of a Govee light with full RGB, Kelvin, brightness, and scenes."""

    _attr_name = None  # Use the device's own name as the primary entity name

    def __init__(
        self,
        coordinator: GoveeDataUpdateCoordinator,
        device_key: str,
    ) -> None:
        super().__init__(coordinator, device_key)
        self._attr_unique_id = f"{self.device.unique_key}_light"
        self._active_effect: str | None = None

        # Detect supported capabilities dynamically
        dev = self.device
        self._has_brightness = dev.get_capability(CAP_RANGE, INST_BRIGHTNESS) is not None
        self._has_rgb = dev.get_capability(CAP_COLOR_SETTING, INST_COLOR_RGB) is not None
        ct_cap = dev.get_capability(CAP_COLOR_SETTING, INST_COLOR_TEMP)
        self._has_color_temp = ct_cap is not None

        modes: set[ColorMode] = set()
        if self._has_rgb:
            modes.add(ColorMode.RGB)
        if self._has_color_temp:
            modes.add(ColorMode.COLOR_TEMP)
            ct_range = (ct_cap or {}).get("parameters", {}).get("range") or {}
            self._attr_min_color_temp_kelvin = int(ct_range.get("min", 2000))
            self._attr_max_color_temp_kelvin = int(ct_range.get("max", 9000))

        if not modes:
            modes.add(ColorMode.BRIGHTNESS if self._has_brightness else ColorMode.ONOFF)

        self._attr_supported_color_modes = modes

    @property
    def supported_features(self) -> LightEntityFeature:
        """Enable effect selection whenever the device has preset or DIY scenes."""
        if self.device.scenes:
            return LightEntityFeature.EFFECT
        return LightEntityFeature(0)

    @property
    def is_on(self) -> bool | None:
        """Return True if the light is on."""
        val = self.device.state.get(INST_POWER_SWITCH)
        if val is None:
            return None
        return bool(val)

    @property
    def brightness(self) -> int | None:
        """Return brightness scaled from Govee 1-100 to Home Assistant 0-255."""
        if not self._has_brightness:
            return None
        val = self.device.state.get(INST_BRIGHTNESS)
        if val is None:
            return None
        return max(1, min(255, round(int(val) * 255 / 100)))

    @property
    def rgb_color(self) -> tuple[int, int, int] | None:
        """Return RGB color tuple decoded from Govee 24-bit integer."""
        if not self._has_rgb:
            return None
        val = self.device.state.get(INST_COLOR_RGB)
        if val is None or not isinstance(val, int) or val <= 0:
            return None
        r = (val >> 16) & 0xFF
        g = (val >> 8) & 0xFF
        b = val & 0xFF
        return (r, g, b)

    @property
    def color_temp_kelvin(self) -> int | None:
        """Return color temperature in Kelvin."""
        if not self._has_color_temp:
            return None
        val = self.device.state.get(INST_COLOR_TEMP)
        if val is None or not isinstance(val, (int, float)) or val <= 0:
            return None
        return int(val)

    @property
    def color_mode(self) -> ColorMode:
        """Determine the active color mode."""
        if self._has_color_temp and self.color_temp_kelvin:
            return ColorMode.COLOR_TEMP
        if self._has_rgb:
            return ColorMode.RGB
        if self._has_color_temp:
            return ColorMode.COLOR_TEMP
        if self._has_brightness:
            return ColorMode.BRIGHTNESS
        return ColorMode.ONOFF

    @property
    def effect_list(self) -> list[str] | None:
        """Return the list of preset, DIY, and snapshot scenes."""
        if not self.device.scenes:
            return None
        return [scene.name for scene in self.device.scenes]

    @property
    def effect(self) -> str | None:
        """Return the last activated scene name."""
        return self._active_effect

    def _find_scene(self, name: str) -> GoveeScene | None:
        for scene in self.device.scenes:
            if scene.name == name:
                return scene
        return None

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn on the light and apply optional brightness, color, temp, or scene."""
        # Turn on power first if currently off or no sub-attribute is given
        if not self.is_on or not kwargs:
            await self.coordinator.async_send_command(
                self._device_key,
                CAP_ON_OFF,
                INST_POWER_SWITCH,
                1,
                optimistic_updates={INST_POWER_SWITCH: 1},
            )

        if ATTR_BRIGHTNESS in kwargs and self._has_brightness:
            ha_bri = int(kwargs[ATTR_BRIGHTNESS])
            govee_bri = max(1, min(100, round(ha_bri * 100 / 255)))
            await self.coordinator.async_send_command(
                self._device_key,
                CAP_RANGE,
                INST_BRIGHTNESS,
                govee_bri,
                optimistic_updates={
                    INST_POWER_SWITCH: 1,
                    INST_BRIGHTNESS: govee_bri,
                },
            )

        if ATTR_RGB_COLOR in kwargs and self._has_rgb:
            r, g, b = kwargs[ATTR_RGB_COLOR]
            rgb_int = (int(r) << 16) | (int(g) << 8) | int(b)
            self._active_effect = None
            await self.coordinator.async_send_command(
                self._device_key,
                CAP_COLOR_SETTING,
                INST_COLOR_RGB,
                rgb_int,
                optimistic_updates={
                    INST_POWER_SWITCH: 1,
                    INST_COLOR_RGB: rgb_int,
                    INST_COLOR_TEMP: 0,
                },
            )

        if ATTR_COLOR_TEMP_KELVIN in kwargs and self._has_color_temp:
            kelvin = int(kwargs[ATTR_COLOR_TEMP_KELVIN])
            self._active_effect = None
            await self.coordinator.async_send_command(
                self._device_key,
                CAP_COLOR_SETTING,
                INST_COLOR_TEMP,
                kelvin,
                optimistic_updates={
                    INST_POWER_SWITCH: 1,
                    INST_COLOR_TEMP: kelvin,
                    INST_COLOR_RGB: 0,
                },
            )

        if ATTR_EFFECT in kwargs:
            effect_name = str(kwargs[ATTR_EFFECT])
            scene = self._find_scene(effect_name)
            if scene:
                await self.coordinator.async_send_command(
                    self._device_key,
                    scene.capability_type,
                    scene.instance,
                    scene.value,
                    optimistic_updates={INST_POWER_SWITCH: 1},
                )
                self._active_effect = effect_name
                self.async_write_ha_state()
            else:
                _LOGGER.warning("Unknown Govee scene '%s' for %s", effect_name, self.device.name)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn off the light."""
        await self.coordinator.async_send_command(
            self._device_key,
            CAP_ON_OFF,
            INST_POWER_SWITCH,
            0,
            optimistic_updates={INST_POWER_SWITCH: 0},
        )
