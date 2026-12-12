"""Sensor platform for Govee device status and diagnostic metadata."""

from __future__ import annotations

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN, INST_ONLINE
from .coordinator import GoveeDataUpdateCoordinator
from .entity import GoveeEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Govee sensor entities."""
    coordinator: GoveeDataUpdateCoordinator = hass.data[DOMAIN][entry.entry_id]
    entities = [
        GoveeStatusSensor(coordinator, key) for key in coordinator.devices
    ]
    async_add_entities(entities)


class GoveeStatusSensor(GoveeEntity, SensorEntity):
    """Diagnostic sensor showing device online status and scene count."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_name = "Status"
    _attr_icon = "mdi:lan-connect"

    def __init__(
        self,
        coordinator: GoveeDataUpdateCoordinator,
        device_key: str,
    ) -> None:
        super().__init__(coordinator, device_key)
        self._attr_unique_id = f"{self.device.unique_key}_status"

    @property
    def available(self) -> bool:
        """Keep diagnostic status sensor available even if device is offline."""
        return self.coordinator.last_update_success and self._device_key in self.coordinator.devices

    @property
    def native_value(self) -> str:
        """Return 'online', 'offline', or 'unknown'."""
        val = self.device.state.get(INST_ONLINE)
        if val is True:
            return "online"
        if val is False:
            return "offline"
        return "unknown"

    @property
    def extra_state_attributes(self) -> dict[str, object]:
        """Expose helpful metadata about the Govee device."""
        dev = self.device
        return {
            "sku": dev.sku,
            "device_id": dev.device_id,
            "device_type": dev.device_type,
            "room": dev.room,
            "scenes_loaded": len(dev.scenes),
            "api_rate_limit_remaining": self.coordinator.client.rate_limit_remaining,
        }
