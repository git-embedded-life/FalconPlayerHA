"""Media player platform for Falcon Player."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from homeassistant.components.media_player import (
    MediaPlayerEntity,
    MediaPlayerEntityFeature,
    MediaPlayerState,
    MediaType,
    RepeatMode,
)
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
    """Set up Falcon Player media player from a config entry."""
    async_add_entities([FalconPlayerMediaPlayer(entry.runtime_data)])


class FalconPlayerMediaPlayer(FalconPlayerEntity, MediaPlayerEntity):
    """Representation of a Falcon Player instance as a media player."""

    _attr_name = None
    _attr_supported_features = (
        MediaPlayerEntityFeature.PLAY
        | MediaPlayerEntityFeature.PAUSE
        | MediaPlayerEntityFeature.STOP
        | MediaPlayerEntityFeature.PREVIOUS_TRACK
        | MediaPlayerEntityFeature.NEXT_TRACK
        | MediaPlayerEntityFeature.VOLUME_SET
        | MediaPlayerEntityFeature.VOLUME_STEP
        | MediaPlayerEntityFeature.REPEAT_SET
        | MediaPlayerEntityFeature.SELECT_SOURCE
        | MediaPlayerEntityFeature.PLAY_MEDIA
        | MediaPlayerEntityFeature.TURN_ON
        | MediaPlayerEntityFeature.TURN_OFF
    )

    def __init__(self, coordinator: FalconPlayerDataUpdateCoordinator) -> None:
        """Initialize the media player entity."""
        super().__init__(coordinator, "media_player")

    @property
    def state(self) -> MediaPlayerState:
        """Return the current state of the player."""
        data = self.coordinator.data
        if not data.is_fppd_running:
            return MediaPlayerState.OFF
        if data.global_pause_active or data.status_name == "paused":
            return MediaPlayerState.PAUSED
        if data.status_name == "playing":
            return MediaPlayerState.PLAYING
        if data.status_name == "idle":
            return MediaPlayerState.IDLE
        return MediaPlayerState.IDLE

    @property
    def media_content_type(self) -> MediaType | None:
        """Return the content type of current playing media."""
        data = self.coordinator.data
        if data.current_playlist_name:
            return MediaType.PLAYLIST
        if data.current_song or data.current_sequence:
            return MediaType.MUSIC
        return None

    @property
    def media_content_id(self) -> str | None:
        """Return the content ID of current playing media."""
        data = self.coordinator.data
        return (
            data.current_playlist_name
            or data.current_song
            or data.current_sequence
            or None
        )

    @property
    def media_title(self) -> str | None:
        """Return the title of current playing media."""
        data = self.coordinator.data
        if data.current_song:
            return data.current_song
        if data.current_playlist_name:
            return data.current_playlist_name
        return data.current_sequence

    @property
    def media_artist(self) -> str | None:
        """Return secondary playback detail (sequence name)."""
        data = self.coordinator.data
        if data.current_playlist_name and data.current_sequence:
            return data.current_sequence
        return None

    @property
    def media_duration(self) -> int | None:
        """Return duration of current playing media in seconds."""
        data = self.coordinator.data
        if data.status_name not in ("playing", "paused"):
            return None
        elapsed = data.seconds_elapsed
        remaining = data.seconds_remaining
        if elapsed is not None and remaining is not None:
            return elapsed + remaining
        return None

    @property
    def media_position(self) -> int | None:
        """Return position of current playing media in seconds."""
        data = self.coordinator.data
        if data.status_name not in ("playing", "paused"):
            return None
        if data.milliseconds_elapsed is not None:
            return data.milliseconds_elapsed // 1000
        return data.seconds_elapsed

    @property
    def media_position_updated_at(self) -> datetime | None:
        """Return timestamp when position was last updated."""
        if self.coordinator.data.status_name not in ("playing", "paused"):
            return None
        return self.coordinator.data.last_status_updated

    @property
    def volume_level(self) -> float | None:
        """Return volume level of the player (0..1)."""
        vol = self.coordinator.data.volume
        if vol is None:
            return None
        return max(0.0, min(1.0, vol / 100.0))

    @property
    def repeat(self) -> RepeatMode:
        """Return current repeat mode."""
        return (
            RepeatMode.ALL if self.coordinator.data.repeat_enabled else RepeatMode.OFF
        )

    @property
    def source(self) -> str | None:
        """Return the currently active playlist/source."""
        return self.coordinator.data.current_playlist_name

    @property
    def source_list(self) -> list[str]:
        """Return list of playable playlists and sequences."""
        data = self.coordinator.data
        if data.playable_items:
            return data.playable_items
        return data.playlists

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return additional playback and scheduler attributes."""
        data = self.coordinator.data
        return {
            "current_playlist": data.current_playlist_name,
            "current_sequence": data.current_sequence,
            "current_song": data.current_song,
            "playlist_index": data.playlist_index,
            "playlist_count": data.playlist_count,
            "time_elapsed": data.time_elapsed,
            "time_remaining": data.time_remaining,
            "mode": data.mode_name,
            "fppd_status": "running" if data.is_fppd_running else "stopped",
            "outputs_enabled": data.outputs_enabled,
            "scheduler_status": data.scheduler_status,
            "next_playlist": data.next_playlist_name,
            "next_playlist_start_time": data.next_playlist_start_time,
        }

    async def _run_action(self, coro, description: str) -> None:
        try:
            await coro
        except FalconPlayerError as err:
            raise HomeAssistantError(f"Failed to {description}: {err}") from err
        await self.coordinator.async_request_refresh()

    async def async_media_play(self) -> None:
        """Resume paused playback or start the last selected playlist."""
        data = self.coordinator.data
        if data.status_name == "paused" or data.global_pause_active:
            await self._run_action(
                self.coordinator.client.async_resume_playlist(), "resume playback"
            )
            return
        target = self.coordinator.last_selected_playlist or (
            data.playlists[0] if data.playlists else None
        )
        if not target:
            raise HomeAssistantError("No playlist available to play.")
        await self._run_action(
            self.coordinator.client.async_start_playlist(
                target, repeat=data.repeat_enabled
            ),
            f"start playlist '{target}'",
        )

    async def async_media_pause(self) -> None:
        """Pause playback."""
        await self._run_action(
            self.coordinator.client.async_pause_playlist(), "pause playback"
        )

    async def async_media_stop(self) -> None:
        """Stop playback immediately."""
        await self._run_action(
            self.coordinator.client.async_stop_playlist(), "stop playback"
        )

    async def async_media_next_track(self) -> None:
        """Advance to the next item in the playlist."""
        await self._run_action(
            self.coordinator.client.async_next_item(), "skip to next item"
        )

    async def async_media_previous_track(self) -> None:
        """Go back to the previous item in the playlist."""
        await self._run_action(
            self.coordinator.client.async_prev_item(), "go to previous item"
        )

    async def async_set_volume_level(self, volume: float) -> None:
        """Set volume level, range 0..1."""
        await self._run_action(
            self.coordinator.client.async_set_volume(round(volume * 100)),
            "set volume",
        )

    async def async_volume_up(self) -> None:
        """Increase volume by 5%."""
        current = self.coordinator.data.volume or 0
        await self._run_action(
            self.coordinator.client.async_set_volume(min(100, current + 5)),
            "increase volume",
        )

    async def async_volume_down(self) -> None:
        """Decrease volume by 5%."""
        current = self.coordinator.data.volume or 0
        await self._run_action(
            self.coordinator.client.async_set_volume(max(0, current - 5)),
            "decrease volume",
        )

    async def async_set_repeat(self, repeat: RepeatMode) -> None:
        """Enable or disable repeat mode on the running playlist."""
        if self.coordinator.data.status_name not in ("playing", "paused"):
            raise HomeAssistantError(
                "Falcon Player only supports changing repeat mode while a playlist is running."
            )
        await self._run_action(
            self.coordinator.client.async_set_repeat(repeat != RepeatMode.OFF),
            "set repeat mode",
        )

    async def async_select_source(self, source: str) -> None:
        """Start the selected playlist or sequence."""
        self.coordinator.last_selected_playlist = source
        await self._run_action(
            self.coordinator.client.async_start_playlist(
                source, repeat=self.coordinator.data.repeat_enabled
            ),
            f"start '{source}'",
        )

    async def async_play_media(
        self, media_type: MediaType | str, media_id: str, **kwargs: Any
    ) -> None:
        """Start a playlist or sequence by name."""
        self.coordinator.last_selected_playlist = media_id
        await self._run_action(
            self.coordinator.client.async_start_playlist(
                media_id, repeat=self.coordinator.data.repeat_enabled
            ),
            f"play '{media_id}'",
        )

    async def async_turn_on(self) -> None:
        """Enable outputs if disabled and start or resume playback."""
        data = self.coordinator.data
        try:
            if not data.outputs_enabled:
                await self.coordinator.client.async_set_outputs(True)
            if data.status_name == "paused" or data.global_pause_active:
                await self.coordinator.client.async_resume_playlist()
            elif data.status_name == "idle" and self.coordinator.last_selected_playlist:
                await self.coordinator.client.async_start_playlist(
                    self.coordinator.last_selected_playlist,
                    repeat=data.repeat_enabled,
                )
        except FalconPlayerError as err:
            raise HomeAssistantError(f"Failed to turn on Falcon Player: {err}") from err
        await self.coordinator.async_request_refresh()

    async def async_turn_off(self) -> None:
        """Gracefully stop playback."""
        await self._run_action(
            self.coordinator.client.async_stop_gracefully(), "stop playback gracefully"
        )
