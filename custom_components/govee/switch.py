"""Switch platform for Govee devices (non-light power switches and auxiliary toggles)."""

from __future__ import annotations

import re
from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import (
    CAP_ON_OFF,
    CAP_TOGGLE,
    DOMAIN,
    INST_POWER_SWITCH,
)
from .coordinator import GoveeDataUpdateCoordinator
from .entity import GoveeEntity


def _humanize_instance(instance: str) -> str:
    """Convert camelCase Govee capability instance names to readable labels."""
    text = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", instance)
    return text.replace("_", " ").strip().title()


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Govee switch entities."""
    coordinator: GoveeDataUpdateCoordinator = hass.data[DOMAIN][entry.entry_id]
    entities: list[SwitchEntity] = []

    for key, dev in coordinator.devices.items():
        # Non-light devices with powerSwitch (smart plugs, heaters, fans, etc.)
        if not dev.is_light and dev.get_capability(CAP_ON_OFF, INST_POWER_SWITCH):
            entities.append(
                GoveeSwitchEntity(
                    coordinator=coordinator,
                    device_key=key,
                    capability_type=CAP_ON_OFF,
                    instance=INST_POWER_SWITCH,
                    label=None,
                )
            )

        # Auxiliary toggles on any device (gradientToggle, nightlightToggle, dreamViewToggle, etc.)
        for cap in dev.get_capabilities_by_type(CAP_TOGGLE):
            instance = cap.get("instance")
            if instance:
                entities.append(
                    GoveeSwitchEntity(
                        coordinator=coordinator,
                        device_key=key,
                        capability_type=CAP_TOGGLE,
                        instance=str(instance),
                        label=_humanize_instance(str(instance)),
                    )
                )

    async_add_entities(entities)


class GoveeSwitchEntity(GoveeEntity, SwitchEntity):
    """Representation of a Govee switch or toggle capability."""

    def __init__(
        self,
        coordinator: GoveeDataUpdateCoordinator,
        device_key: str,
        capability_type: str,
        instance: str,
        label: str | None,
    ) -> None:
        super().__init__(coordinator, device_key)
        self._capability_type = capability_type
        self._instance = instance
        self._attr_unique_id = f"{self.device.unique_key}_switch_{instance}"
        self._attr_name = label

    @property
    def is_on(self) -> bool | None:
        """Return True if the switch/toggle is enabled."""
        val = self.device.state.get(self._instance)
        if val is None:
            return None
        return bool(val)

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn on the switch/toggle."""
        await self.coordinator.async_send_command(
            self._device_key,
            self._capability_type,
            self._instance,
            1,
            optimistic_updates={self._instance: 1},
        )

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn off the switch/toggle."""
        await self.coordinator.async_send_command(
            self._device_key,
            self._capability_type,
            self._instance,
            0,
            optimistic_updates={self._instance: 0},
        )
