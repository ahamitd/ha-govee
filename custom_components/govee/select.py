"""Select platform for Govee scenes, DIY scenes, mode, work_mode, and music_setting."""

from __future__ import annotations

import re
from typing import Any

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .api import GoveeScene
from .const import (
    CAP_DYNAMIC_SCENE,
    CAP_MODE,
    CAP_MUSIC_SETTING,
    CAP_WORK_MODE,
    DOMAIN,
    INST_DIY_SCENE,
    INST_LIGHT_SCENE,
    INST_POWER_SWITCH,
    INST_SNAPSHOT,
)
from .coordinator import GoveeDataUpdateCoordinator
from .entity import GoveeEntity


def _humanize_instance(instance: str) -> str:
    text = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", instance)
    return text.replace("_", " ").strip().title()


def _extract_enum_options(cap: dict[str, Any]) -> dict[str, Any]:
    """Extract name -> value mapping from Govee capability parameters."""
    params = cap.get("parameters") or {}
    options: dict[str, Any] = {}

    for opt in params.get("options") or []:
        if isinstance(opt, dict) and opt.get("name") and opt.get("value") is not None:
            options[str(opt["name"])] = opt["value"]

    if not options and params.get("dataType") == "STRUCT":
        for field in params.get("fields") or []:
            if not isinstance(field, dict):
                continue
            field_name = field.get("fieldName")
            if field_name in ("musicMode", "workMode", "modeValue"):
                for opt in field.get("options") or []:
                    if isinstance(opt, dict) and opt.get("name") and opt.get("value") is not None:
                        options[str(opt["name"])] = {
                            "__struct_field__": field_name,
                            "__value__": opt["value"],
                        }

    return options


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Govee select entities."""
    coordinator: GoveeDataUpdateCoordinator = hass.data[DOMAIN][entry.entry_id]
    entities: list[SelectEntity] = []

    for key, dev in coordinator.devices.items():
        # 1. Mode / Work Mode / Music Mode selects
        for cap_type in (CAP_MODE, CAP_WORK_MODE, CAP_MUSIC_SETTING):
            for cap in dev.get_capabilities_by_type(cap_type):
                instance = cap.get("instance")
                if not instance:
                    continue
                option_map = _extract_enum_options(cap)
                if not option_map:
                    continue
                entities.append(
                    GoveeModeSelectEntity(
                        coordinator=coordinator,
                        device_key=key,
                        capability_type=cap_type,
                        instance=str(instance),
                        option_map=option_map,
                    )
                )

        # 2. Dedicated Preset Scene selector on device card
        if dev.get_capability(CAP_DYNAMIC_SCENE, INST_LIGHT_SCENE):
            entities.append(
                GoveeSceneSelectEntity(
                    coordinator=coordinator,
                    device_key=key,
                    scene_instance=INST_LIGHT_SCENE,
                    label="Scene",
                    icon="mdi:palette",
                )
            )

        # 3. Dedicated DIY Scene selector on device card
        if dev.get_capability(CAP_DYNAMIC_SCENE, INST_DIY_SCENE):
            entities.append(
                GoveeSceneSelectEntity(
                    coordinator=coordinator,
                    device_key=key,
                    scene_instance=INST_DIY_SCENE,
                    label="DIY Scene",
                    icon="mdi:creation",
                )
            )

        # 4. Dedicated Snapshot selector if device has snapshots
        if any(s.instance == INST_SNAPSHOT for s in dev.scenes):
            entities.append(
                GoveeSceneSelectEntity(
                    coordinator=coordinator,
                    device_key=key,
                    scene_instance=INST_SNAPSHOT,
                    label="Snapshot",
                    icon="mdi:camera-iris",
                )
            )

    async_add_entities(entities)


class GoveeModeSelectEntity(GoveeEntity, SelectEntity):
    """Representation of a Govee selectable mode capability."""

    def __init__(
        self,
        coordinator: GoveeDataUpdateCoordinator,
        device_key: str,
        capability_type: str,
        instance: str,
        option_map: dict[str, Any],
    ) -> None:
        super().__init__(coordinator, device_key)
        self._capability_type = capability_type
        self._instance = instance
        self._option_map = option_map
        self._attr_unique_id = f"{self.device.unique_key}_select_{instance}"
        self._attr_name = _humanize_instance(instance)
        self._attr_options = list(option_map.keys())
        self._selected: str | None = None

    @property
    def current_option(self) -> str | None:
        """Return the currently active option."""
        raw = self.device.state.get(self._instance)
        if raw is not None:
            for name, mapped in self._option_map.items():
                if isinstance(mapped, dict) and "__struct_field__" in mapped:
                    field_name = mapped["__struct_field__"]
                    if isinstance(raw, dict) and raw.get(field_name) == mapped["__value__"]:
                        return name
                elif raw == mapped:
                    return name
        return self._selected

    async def async_select_option(self, option: str) -> None:
        """Change the selected mode on the device."""
        if option not in self._option_map:
            return
        mapped = self._option_map[option]
        if isinstance(mapped, dict) and "__struct_field__" in mapped:
            field_name = mapped["__struct_field__"]
            payload_value: Any = {field_name: mapped["__value__"]}
            if field_name == "musicMode":
                sens = self.device.state.get("music_sensitivity", 50)
                payload_value["sensitivity"] = int(sens)
        else:
            payload_value = mapped

        await self.coordinator.async_send_command(
            self._device_key,
            self._capability_type,
            self._instance,
            payload_value,
            optimistic_updates={self._instance: payload_value},
        )
        self._selected = option
        self.async_write_ha_state()


class GoveeSceneSelectEntity(GoveeEntity, SelectEntity):
    """Dedicated select entity for Preset, DIY, or Snapshot scenes."""

    def __init__(
        self,
        coordinator: GoveeDataUpdateCoordinator,
        device_key: str,
        scene_instance: str,
        label: str,
        icon: str,
    ) -> None:
        super().__init__(coordinator, device_key)
        self._scene_instance = scene_instance
        self._attr_unique_id = f"{self.device.unique_key}_select_{scene_instance}"
        self._attr_name = label
        self._attr_icon = icon
        self._selected: str | None = None

    def _matching_scenes(self) -> list[GoveeScene]:
        return [s for s in self.device.scenes if s.instance == self._scene_instance]

    @property
    def options(self) -> list[str]:
        """Return available scenes for this category."""
        scenes = self._matching_scenes()
        if not scenes:
            return ["None"]
        return [s.name for s in scenes]

    @property
    def current_option(self) -> str | None:
        """Return the last selected scene."""
        if self._selected in self.options:
            return self._selected
        return None

    async def async_select_option(self, option: str) -> None:
        """Activate the selected Govee scene."""
        for scene in self._matching_scenes():
            if scene.name == option:
                await self.coordinator.async_send_command(
                    self._device_key,
                    scene.capability_type,
                    scene.instance,
                    scene.value,
                    optimistic_updates={INST_POWER_SWITCH: 1},
                )
                self._selected = option
                self.async_write_ha_state()
                return
