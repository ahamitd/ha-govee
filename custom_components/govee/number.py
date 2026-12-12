"""Number platform for Govee range capabilities (excluding light brightness)."""

from __future__ import annotations

import re

from homeassistant.components.number import NumberEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import CAP_MUSIC_SETTING, CAP_RANGE, DOMAIN, INST_BRIGHTNESS
from .coordinator import GoveeDataUpdateCoordinator
from .entity import GoveeEntity


def _humanize_instance(instance: str) -> str:
    text = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", instance)
    return text.replace("_", " ").strip().title()


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Govee number entities."""
    coordinator: GoveeDataUpdateCoordinator = hass.data[DOMAIN][entry.entry_id]
    entities: list[NumberEntity] = []

    for key, dev in coordinator.devices.items():
        for cap in dev.get_capabilities_by_type(CAP_RANGE):
            instance = cap.get("instance")
            if not instance:
                continue
            # Light brightness is already handled by LightEntity
            if dev.is_light and instance == INST_BRIGHTNESS:
                continue

            params = cap.get("parameters") or {}
            range_cfg = params.get("range") or {}
            min_val = range_cfg.get("min")
            max_val = range_cfg.get("max")
            step_val = range_cfg.get("precision", 1)

            if min_val is None or max_val is None:
                continue

            entities.append(
                GoveeNumberEntity(
                    coordinator=coordinator,
                    device_key=key,
                    instance=str(instance),
                    min_val=float(min_val),
                    max_val=float(max_val),
                    step_val=float(step_val or 1),
                    unit=params.get("unit"),
                )
            )

        # Music mode sensitivity slider (0-100) for devices supporting musicMode
        if dev.get_capability(CAP_MUSIC_SETTING):
            entities.append(GoveeMusicSensitivityNumber(coordinator, key))

    async_add_entities(entities)


class GoveeNumberEntity(GoveeEntity, NumberEntity):
    """Representation of a Govee numeric range capability."""

    def __init__(
        self,
        coordinator: GoveeDataUpdateCoordinator,
        device_key: str,
        instance: str,
        min_val: float,
        max_val: float,
        step_val: float,
        unit: str | None,
    ) -> None:
        super().__init__(coordinator, device_key)
        self._instance = instance
        self._attr_unique_id = f"{self.device.unique_key}_number_{instance}"
        self._attr_name = _humanize_instance(instance)
        self._attr_native_min_value = min_val
        self._attr_native_max_value = max_val
        self._attr_native_step = step_val
        if unit:
            self._attr_native_unit_of_measurement = unit

    @property
    def native_value(self) -> float | None:
        """Return current numeric value."""
        val = self.device.state.get(self._instance)
        if isinstance(val, (int, float)):
            return float(val)
        return None

    async def async_set_native_value(self, value: float) -> None:
        """Set a new numeric value on the device."""
        send_val: int | float = int(value) if self._attr_native_step >= 1 else value
        await self.coordinator.async_send_command(
            self._device_key,
            CAP_RANGE,
            self._instance,
            send_val,
            optimistic_updates={self._instance: send_val},
        )


class GoveeMusicSensitivityNumber(GoveeEntity, NumberEntity):
    """Number entity to adjust Govee Music Mode sensitivity (0-100)."""

    _attr_name = "Music Sensitivity"
    _attr_icon = "mdi:music-note"
    _attr_native_min_value = 0
    _attr_native_max_value = 100
    _attr_native_step = 1
    _attr_native_unit_of_measurement = "%"

    def __init__(self, coordinator: GoveeDataUpdateCoordinator, device_key: str) -> None:
        super().__init__(coordinator, device_key)
        self._attr_unique_id = f"{self.device.unique_key}_music_sensitivity"

    @property
    def native_value(self) -> float:
        """Return current music sensitivity."""
        raw = self.device.state.get("musicMode")
        if isinstance(raw, dict) and isinstance(raw.get("sensitivity"), (int, float)):
            return float(raw["sensitivity"])
        return float(self.device.state.get("music_sensitivity", 50))

    async def async_set_native_value(self, value: float) -> None:
        """Update sensitivity and push if a music mode is active."""
        sens = int(value)
        self.device.state["music_sensitivity"] = sens
        raw = self.device.state.get("musicMode")
        if isinstance(raw, dict) and "musicMode" in raw:
            payload = {"musicMode": raw["musicMode"], "sensitivity": sens}
            await self.coordinator.async_send_command(
                self._device_key,
                CAP_MUSIC_SETTING,
                "musicMode",
                payload,
                optimistic_updates={"musicMode": payload, "music_sensitivity": sens},
            )
        else:
            self.async_write_ha_state()
