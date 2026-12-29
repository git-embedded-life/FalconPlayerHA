"""Select platform for Falcon Player."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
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
    """Set up Falcon Player select entities from a config entry."""
    async_add_entities([FalconPlayerPlaylistSelect(entry.runtime_data)])


class FalconPlayerPlaylistSelect(FalconPlayerEntity, SelectEntity):
    """Select entity to view and start Falcon Player playlists."""

    _attr_translation_key = "playlist"
    _attr_icon = "mdi:playlist-play"

    def __init__(self, coordinator: FalconPlayerDataUpdateCoordinator) -> None:
        """Initialize the playlist select entity."""
        super().__init__(coordinator, "playlist")

    @property
    def options(self) -> list[str]:
        """Return available playlists."""
        playlists = list(self.coordinator.data.playlists)
        current = self.coordinator.data.current_playlist_name
        if current and current not in playlists:
            playlists.append(current)
        return playlists

    @property
    def current_option(self) -> str | None:
        """Return the currently playing playlist, or None if idle."""
        current = self.coordinator.data.current_playlist_name
        if current and current in self.options:
            return current
        return None

    async def async_select_option(self, option: str) -> None:
        """Start the selected playlist."""
        self.coordinator.last_selected_playlist = option
        try:
            await self.coordinator.client.async_start_playlist(
                option, repeat=self.coordinator.data.repeat_enabled
            )
        except FalconPlayerError as err:
            raise HomeAssistantError(
                f"Failed to start playlist '{option}': {err}"
            ) from err
        await self.coordinator.async_request_refresh()
