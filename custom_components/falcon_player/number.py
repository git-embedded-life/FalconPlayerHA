"""Number platform for Falcon Player."""

from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.const import PERCENTAGE
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import FalconPlayerConfigEntry
from .api import FalconPlayerError
from .coordinator import FalconPlayerDataUpdateCoordinator
from .entity import FalconPlayerEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FalconPlayerConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Falcon Player number entities from a config entry."""
    async_add_entities([FalconPlayerVolumeNumber(entry.runtime_data)])


class FalconPlayerVolumeNumber(FalconPlayerEntity, NumberEntity):
    """Number entity for Falcon Player system volume."""

    _attr_translation_key = "volume"
    _attr_icon = "mdi:volume-high"
    _attr_native_min_value = 0
    _attr_native_max_value = 100
    _attr_native_step = 1
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_mode = NumberMode.SLIDER

    def __init__(self, coordinator: FalconPlayerDataUpdateCoordinator) -> None:
        """Initialize the volume number entity."""
        super().__init__(coordinator, "volume")

    @property
    def native_value(self) -> float | None:
        """Return the current volume percentage."""
        return self.coordinator.data.volume

    async def async_set_native_value(self, value: float) -> None:
        """Set the system volume."""
        try:
            await self.coordinator.client.async_set_volume(int(round(value)))
        except FalconPlayerError as err:
            raise HomeAssistantError(f"Failed to set volume: {err}") from err
        await self.coordinator.async_request_refresh()
