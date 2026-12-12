"""Button platform for Govee devices (refresh scenes & force state update)."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .coordinator import GoveeDataUpdateCoordinator
from .entity import GoveeEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Govee button entities."""
    coordinator: GoveeDataUpdateCoordinator = hass.data[DOMAIN][entry.entry_id]
    entities: list[ButtonEntity] = []
    for key in coordinator.devices:
        entities.append(GoveeRefreshScenesButton(coordinator, key))
        entities.append(GoveeRefreshStateButton(coordinator, key))
    async_add_entities(entities)


class GoveeRefreshScenesButton(GoveeEntity, ButtonEntity):
    """Button to re-fetch preset and DIY scenes for a specific device."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_name = "Refresh Scenes"
    _attr_icon = "mdi:palette-swatch-variant"

    def __init__(self, coordinator: GoveeDataUpdateCoordinator, device_key: str) -> None:
        super().__init__(coordinator, device_key)
        self._attr_unique_id = f"{self.device.unique_key}_refresh_scenes"

    async def async_press(self) -> None:
        """Fetch fresh preset & DIY scenes for this device."""
        dev = self.device
        dev.scenes = await self.coordinator.client.async_get_device_scenes(dev)
        self.coordinator.async_set_updated_data(self.coordinator.devices)


class GoveeRefreshStateButton(GoveeEntity, ButtonEntity):
    """Button to immediately poll current state from Govee API."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_name = "Refresh State"
    _attr_icon = "mdi:refresh"

    def __init__(self, coordinator: GoveeDataUpdateCoordinator, device_key: str) -> None:
        super().__init__(coordinator, device_key)
        self._attr_unique_id = f"{self.device.unique_key}_refresh_state"

    async def async_press(self) -> None:
        """Force an immediate coordinator state refresh."""
        await self.coordinator.async_request_refresh()
