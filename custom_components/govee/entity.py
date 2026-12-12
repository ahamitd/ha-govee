"""Base entity for Govee devices."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import GoveeDevice
from .const import DOMAIN, INST_ONLINE
from .coordinator import GoveeDataUpdateCoordinator


class GoveeEntity(CoordinatorEntity[GoveeDataUpdateCoordinator]):
    """Base class for all Govee entities."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: GoveeDataUpdateCoordinator,
        device_key: str,
    ) -> None:
        super().__init__(coordinator)
        self._device_key = device_key

    @property
    def device(self) -> GoveeDevice:
        """Return the current GoveeDevice object."""
        return self.coordinator.devices[self._device_key]

    @property
    def available(self) -> bool:
        """Return True if coordinator succeeded and device is online."""
        if not super().available or self._device_key not in self.coordinator.devices:
            return False
        online = self.device.state.get(INST_ONLINE)
        if isinstance(online, bool):
            return online
        return True

    @property
    def device_info(self) -> DeviceInfo:
        """Return Home Assistant DeviceInfo grouping all entities under one device."""
        dev = self.device
        info = DeviceInfo(
            identifiers={(DOMAIN, dev.device_id)},
            manufacturer="Govee",
            model=dev.sku,
            name=dev.name,
        )
        if dev.room:
            info["suggested_area"] = dev.room
        return info
