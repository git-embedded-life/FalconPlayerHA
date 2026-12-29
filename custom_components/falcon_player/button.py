"""Button platform for Falcon Player."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.button import ButtonEntity, ButtonEntityDescription
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import slugify

from . import FalconPlayerConfigEntry
from .api import FalconPlayerClient, FalconPlayerError
from .coordinator import FalconPlayerDataUpdateCoordinator
from .entity import FalconPlayerEntity

PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class FalconPlayerButtonDescription(ButtonEntityDescription):
    """Describe a Falcon Player button entity."""

    press_fn: Callable[[FalconPlayerClient], Awaitable[Any]]


BUTTON_DESCRIPTIONS: tuple[FalconPlayerButtonDescription, ...] = (
    FalconPlayerButtonDescription(
        key="stop_gracefully",
        translation_key="stop_gracefully",
        icon="mdi:stop-circle-outline",
        press_fn=lambda client: client.async_stop_gracefully(),
    ),
    FalconPlayerButtonDescription(
        key="stop_after_loop",
        translation_key="stop_after_loop",
        icon="mdi:stop-circle",
        press_fn=lambda client: client.async_stop_gracefully_after_loop(),
    ),
    FalconPlayerButtonDescription(
        key="stop_now",
        translation_key="stop_now",
        icon="mdi:stop",
        press_fn=lambda client: client.async_stop_playlist(),
    ),
    FalconPlayerButtonDescription(
        key="next_item",
        translation_key="next_item",
        icon="mdi:skip-next",
        press_fn=lambda client: client.async_next_item(),
    ),
    FalconPlayerButtonDescription(
        key="prev_item",
        translation_key="prev_item",
        icon="mdi:skip-previous",
        press_fn=lambda client: client.async_prev_item(),
    ),
    FalconPlayerButtonDescription(
        key="all_lights_off",
        translation_key="all_lights_off",
        icon="mdi:lightbulb-off",
        press_fn=lambda client: client.async_all_lights_off(),
    ),
    FalconPlayerButtonDescription(
        key="restart_fppd",
        translation_key="restart_fppd",
        icon="mdi:restart",
        entity_category=EntityCategory.CONFIG,
        press_fn=lambda client: client.async_restart_fppd(),
    ),
    FalconPlayerButtonDescription(
        key="reboot",
        translation_key="reboot",
        icon="mdi:power-cycle",
        entity_category=EntityCategory.CONFIG,
        entity_registry_enabled_default=False,
        press_fn=lambda client: client.async_reboot(),
    ),
    FalconPlayerButtonDescription(
        key="shutdown",
        translation_key="shutdown",
        icon="mdi:power",
        entity_category=EntityCategory.CONFIG,
        entity_registry_enabled_default=False,
        press_fn=lambda client: client.async_shutdown(),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FalconPlayerConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Falcon Player buttons from a config entry."""
    coordinator = entry.runtime_data
    entities: list[ButtonEntity] = [
        FalconPlayerButton(coordinator, desc) for desc in BUTTON_DESCRIPTIONS
    ]

    known_presets: set[str] = set()
    for preset in coordinator.data.command_presets:
        preset_name = str(preset["name"])
        known_presets.add(preset_name)
        entities.append(FalconPlayerPresetButton(coordinator, preset_name))

    async_add_entities(entities)

    @callback
    def _async_add_new_presets() -> None:
        new_entities: list[ButtonEntity] = []
        for preset in coordinator.data.command_presets:
            preset_name = str(preset["name"])
            if preset_name not in known_presets:
                known_presets.add(preset_name)
                new_entities.append(FalconPlayerPresetButton(coordinator, preset_name))
        if new_entities:
            async_add_entities(new_entities)

    entry.async_on_unload(coordinator.async_add_listener(_async_add_new_presets))


class FalconPlayerButton(FalconPlayerEntity, ButtonEntity):
    """Representation of a built-in Falcon Player action button."""

    entity_description: FalconPlayerButtonDescription

    def __init__(
        self,
        coordinator: FalconPlayerDataUpdateCoordinator,
        description: FalconPlayerButtonDescription,
    ) -> None:
        """Initialize the button."""
        super().__init__(coordinator, description.key)
        self.entity_description = description

    async def async_press(self) -> None:
        """Execute the button action."""
        try:
            await self.entity_description.press_fn(self.coordinator.client)
        except FalconPlayerError as err:
            raise HomeAssistantError(
                f"Failed to execute '{self.entity_description.key}': {err}"
            ) from err
        await self.coordinator.async_request_refresh()


class FalconPlayerPresetButton(FalconPlayerEntity, ButtonEntity):
    """Button entity for triggering a configured FPP command preset."""

    _attr_icon = "mdi:play-box-outline"

    def __init__(
        self,
        coordinator: FalconPlayerDataUpdateCoordinator,
        preset_name: str,
    ) -> None:
        """Initialize the command preset button."""
        slug = slugify(preset_name) or "preset"
        super().__init__(coordinator, f"preset_{slug}")
        self._preset_name = preset_name
        self._attr_name = f"Preset: {preset_name}"

    async def async_press(self) -> None:
        """Trigger the FPP command preset."""
        try:
            await self.coordinator.client.async_trigger_preset(self._preset_name)
        except FalconPlayerError as err:
            raise HomeAssistantError(
                f"Failed to trigger preset '{self._preset_name}': {err}"
            ) from err
        await self.coordinator.async_request_refresh()
