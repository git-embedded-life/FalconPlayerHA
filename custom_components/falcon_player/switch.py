"""Switch platform for Falcon Player."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity import EntityCategory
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
    """Set up Falcon Player switch entities from a config entry."""
    coordinator = entry.runtime_data
    async_add_entities(
        [
            FalconPlayerOutputsSwitch(coordinator),
            FalconPlayerRepeatSwitch(coordinator),
            FalconPlayerTestModeSwitch(coordinator),
        ]
    )


class FalconPlayerOutputsSwitch(FalconPlayerEntity, SwitchEntity):
    """Switch to enable or disable FPP channel outputs."""

    _attr_translation_key = "channel_outputs"
    _attr_icon = "mdi:led-strip-variant"

    def __init__(self, coordinator: FalconPlayerDataUpdateCoordinator) -> None:
        """Initialize the outputs switch."""
        super().__init__(coordinator, "channel_outputs")

    @property
    def is_on(self) -> bool:
        """Return true if channel outputs are enabled."""
        return self.coordinator.data.outputs_enabled

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Enable channel outputs."""
        try:
            await self.coordinator.client.async_set_outputs(True)
        except FalconPlayerError as err:
            raise HomeAssistantError(f"Failed to enable outputs: {err}") from err
        await self.coordinator.async_request_refresh()

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Disable channel outputs."""
        try:
            await self.coordinator.client.async_set_outputs(False)
        except FalconPlayerError as err:
            raise HomeAssistantError(f"Failed to disable outputs: {err}") from err
        await self.coordinator.async_request_refresh()


class FalconPlayerRepeatSwitch(FalconPlayerEntity, SwitchEntity):
    """Switch to toggle repeat mode on the running playlist."""

    _attr_translation_key = "repeat"
    _attr_icon = "mdi:repeat"

    def __init__(self, coordinator: FalconPlayerDataUpdateCoordinator) -> None:
        """Initialize the repeat switch."""
        super().__init__(coordinator, "repeat")

    @property
    def is_on(self) -> bool:
        """Return true if repeat mode is enabled."""
        return self.coordinator.data.repeat_enabled

    async def _set_repeat(self, enabled: bool) -> None:
        if self.coordinator.data.status_name not in ("playing", "paused"):
            raise HomeAssistantError(
                "Falcon Player only supports changing repeat mode while a playlist is running."
            )
        try:
            await self.coordinator.client.async_set_repeat(enabled)
        except FalconPlayerError as err:
            raise HomeAssistantError(f"Failed to set repeat mode: {err}") from err
        await self.coordinator.async_request_refresh()

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Enable repeat mode."""
        await self._set_repeat(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Disable repeat mode."""
        await self._set_repeat(False)


class FalconPlayerTestModeSwitch(FalconPlayerEntity, SwitchEntity):
    """Switch to enable or disable FPP channel test mode."""

    _attr_translation_key = "test_mode"
    _attr_icon = "mdi:test-tube"
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator: FalconPlayerDataUpdateCoordinator) -> None:
        """Initialize the test mode switch."""
        super().__init__(coordinator, "test_mode")

    @property
    def is_on(self) -> bool:
        """Return true if test mode is enabled."""
        return self.coordinator.data.test_mode_enabled

    async def _set_test_mode(self, enabled: bool) -> None:
        try:
            await self.coordinator.client.async_set_test_mode(
                enabled,
                channel_range=self.coordinator.data.channel_ranges,
                current_config=self.coordinator.data.test_mode,
            )
        except FalconPlayerError as err:
            raise HomeAssistantError(f"Failed to set test mode: {err}") from err
        await self.coordinator.async_refresh_test_mode()
        await self.coordinator.async_request_refresh()

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Enable test mode."""
        await self._set_test_mode(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Disable test mode."""
        await self._set_test_mode(False)
