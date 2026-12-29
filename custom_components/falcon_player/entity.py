"""Base entity for Falcon Player integration."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import FalconPlayerDataUpdateCoordinator


class FalconPlayerEntity(CoordinatorEntity[FalconPlayerDataUpdateCoordinator]):
    """Base class for Falcon Player entities."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: FalconPlayerDataUpdateCoordinator,
        unique_suffix: str,
    ) -> None:
        """Initialize the base entity."""
        super().__init__(coordinator)
        device_id = coordinator.data.uuid or coordinator.client.base_url
        self._device_id = device_id
        self._attr_unique_id = f"{device_id}_{unique_suffix}"

    @property
    def device_info(self) -> DeviceInfo:
        """Return device metadata linking all entities to one FPP device."""
        data = self.coordinator.data
        return DeviceInfo(
            identifiers={(DOMAIN, self._device_id)},
            name=data.host_name,
            manufacturer="Falcon Player",
            model=data.model,
            sw_version=data.version,
            configuration_url=f"{self.coordinator.client.base_url}/",
        )
