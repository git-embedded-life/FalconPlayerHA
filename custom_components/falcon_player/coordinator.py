"""DataUpdateCoordinator for Falcon Player."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
import logging
import time
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import (
    FalconPlayerClient,
    FalconPlayerConnectionError,
    FalconPlayerError,
    safe_float,
    safe_int,
)
from .const import DOMAIN, METADATA_REFRESH_INTERVAL

_LOGGER = logging.getLogger(__name__)


@dataclass
class FalconPlayerData:
    """Snapshot of data retrieved from a Falcon Player instance."""

    status: dict[str, Any] = field(default_factory=dict)
    playlists: list[str] = field(default_factory=list)
    playable_items: list[str] = field(default_factory=list)
    command_presets: list[dict[str, Any]] = field(default_factory=list)
    test_mode: dict[str, Any] = field(default_factory=dict)
    models: list[str] = field(default_factory=list)
    last_status_updated: datetime = field(default_factory=dt_util.utcnow)

    @property
    def _advanced_view(self) -> dict[str, Any]:
        adv = self.status.get("advancedView")
        return adv if isinstance(adv, dict) else {}

    @property
    def _current_playlist(self) -> dict[str, Any]:
        cur = self.status.get("current_playlist")
        return cur if isinstance(cur, dict) else {}

    @property
    def _next_playlist(self) -> dict[str, Any]:
        nxt = self.status.get("next_playlist")
        return nxt if isinstance(nxt, dict) else {}

    @property
    def _scheduler(self) -> dict[str, Any]:
        sched = self.status.get("scheduler")
        return sched if isinstance(sched, dict) else {}

    @property
    def _utilization(self) -> dict[str, Any]:
        util = self._advanced_view.get("Utilization")
        return util if isinstance(util, dict) else {}

    @property
    def uuid(self) -> str | None:
        val = self.status.get("uuid") or self._advanced_view.get("uuid")
        return str(val) if val else None

    @property
    def host_name(self) -> str:
        return str(
            self.status.get("host_name")
            or self._advanced_view.get("HostName")
            or "FPP"
        )

    @property
    def version(self) -> str | None:
        val = self.status.get("version") or self._advanced_view.get("Version")
        return str(val) if val else None

    @property
    def platform(self) -> str | None:
        val = self.status.get("platform") or self._advanced_view.get("Platform")
        return str(val) if val else None

    @property
    def model(self) -> str:
        variant = self._advanced_view.get("Variant")
        platform = self.platform
        if variant and platform and platform not in variant:
            return f"{platform} ({variant})"
        return str(variant or platform or "Falcon Player")

    @property
    def channel_ranges(self) -> str | None:
        val = self._advanced_view.get("channelRanges")
        return str(val) if val else None

    @property
    def is_fppd_running(self) -> bool:
        return str(self.status.get("fppd", "")).lower() == "running"

    @property
    def status_name(self) -> str:
        return str(self.status.get("status_name") or "unknown").lower()

    @property
    def mode_name(self) -> str | None:
        val = self.status.get("mode_name") or self._advanced_view.get("Mode")
        return str(val) if val else None

    @property
    def current_playlist_name(self) -> str | None:
        val = self._current_playlist.get("playlist")
        return str(val) if val else None

    @property
    def current_sequence(self) -> str | None:
        val = self.status.get("current_sequence")
        return str(val) if val else None

    @property
    def current_song(self) -> str | None:
        val = self.status.get("current_song")
        return str(val) if val else None

    @property
    def playlist_index(self) -> int | None:
        return safe_int(self._current_playlist.get("index"))

    @property
    def playlist_count(self) -> int | None:
        return safe_int(self._current_playlist.get("count"))

    @property
    def milliseconds_elapsed(self) -> int | None:
        return safe_int(self.status.get("milliseconds_elapsed"))

    @property
    def seconds_elapsed(self) -> int | None:
        return safe_int(self.status.get("seconds_elapsed"))

    @property
    def seconds_remaining(self) -> int | None:
        return safe_int(self.status.get("seconds_remaining"))

    @property
    def time_elapsed(self) -> str | None:
        val = self.status.get("time_elapsed")
        return str(val) if val else None

    @property
    def time_remaining(self) -> str | None:
        val = self.status.get("time_remaining")
        return str(val) if val else None

    @property
    def repeat_enabled(self) -> bool:
        return bool(safe_int(self.status.get("repeat_mode"), 0))

    @property
    def volume(self) -> int | None:
        return safe_int(self.status.get("volume"))

    @property
    def outputs_enabled(self) -> bool:
        return bool(self.status.get("channelOutputsEnabled", False))

    @property
    def test_mode_enabled(self) -> bool:
        return bool(safe_int(self.test_mode.get("enabled"), 0))

    @property
    def scheduler_status(self) -> str | None:
        val = self._scheduler.get("status")
        return str(val) if val else None

    @property
    def scheduler_enabled(self) -> bool:
        return bool(safe_int(self._scheduler.get("enabled"), 0))

    @property
    def next_playlist_name(self) -> str | None:
        val = self._next_playlist.get("playlist")
        return str(val) if val else None

    @property
    def next_playlist_start_time(self) -> str | None:
        val = self._next_playlist.get("start_time")
        return str(val) if val else None

    @property
    def cpu_temperature(self) -> float | None:
        sensors = self.status.get("sensors")
        if not isinstance(sensors, list):
            return None
        for sensor in sensors:
            if (
                isinstance(sensor, dict)
                and str(sensor.get("valueType", "")).lower() == "temperature"
            ):
                val = safe_float(sensor.get("value"))
                if val is not None:
                    return round(val, 1)
        return None

    @property
    def cpu_usage(self) -> float | None:
        val = safe_float(self._utilization.get("CPU"))
        return round(val, 1) if val is not None else None

    @property
    def memory_usage(self) -> float | None:
        val = safe_float(self._utilization.get("Memory"))
        return round(val, 1) if val is not None else None

    @property
    def media_disk_free_gib(self) -> float | None:
        disk = self._utilization.get("Disk")
        if not isinstance(disk, dict):
            return None
        media = disk.get("Media")
        if not isinstance(media, dict):
            return None
        free_bytes = safe_float(media.get("Free"))
        if free_bytes is None:
            return None
        return round(free_bytes / (1024**3), 2)

    @property
    def uptime_seconds(self) -> int | None:
        return safe_int(
            self.status.get("systemUptimeTotalSeconds")
            or self.status.get("uptimeTotalSeconds")
        )

    @property
    def power_bad(self) -> bool:
        return bool(self.status.get("powerBad", False))

    @property
    def restart_required(self) -> bool:
        return bool(
            safe_int(self.status.get("rebootFlag"), 0)
            or safe_int(self.status.get("restartFlag"), 0)
        )

    @property
    def global_pause_active(self) -> bool:
        gp = self.status.get("global_pause")
        if isinstance(gp, dict):
            return bool(gp.get("active", False))
        return False


class FalconPlayerDataUpdateCoordinator(DataUpdateCoordinator[FalconPlayerData]):
    """Coordinate polling updates from a Falcon Player device."""

    def __init__(
        self,
        hass: HomeAssistant,
        client: FalconPlayerClient,
        *,
        name: str,
        scan_interval: int,
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_{name}",
            update_interval=timedelta(seconds=scan_interval),
        )
        self.client = client
        self._last_metadata_refresh: float = 0.0
        self._cached_playlists: list[str] = []
        self._cached_playable_items: list[str] = []
        self._cached_presets: list[dict[str, Any]] = []
        self._cached_test_mode: dict[str, Any] = {"enabled": 0}
        self._cached_models: list[str] = []
        self.last_selected_playlist: str | None = None
        self.preferred_repeat: bool | None = None

    @property
    def effective_repeat(self) -> bool:
        """Return live repeat state when running, otherwise queued preference."""
        if self.data and self.data.status_name in ("playing", "paused"):
            return self.data.repeat_enabled
        if self.preferred_repeat is not None:
            return self.preferred_repeat
        return self.data.repeat_enabled if self.data else False

    async def async_set_repeat(self, enabled: bool) -> None:
        """Set repeat mode now if running, or remember it for the next playlist start."""
        self.preferred_repeat = enabled
        if self.data and self.data.status_name in ("playing", "paused"):
            await self.client.async_set_repeat(enabled)
            await self.async_request_refresh()
        else:
            self.async_update_listeners()

    async def _async_refresh_metadata(self) -> None:
        """Fetch slower-changing metadata from FPP."""
        try:
            self._cached_playlists = await self.client.async_get_playlists()
        except FalconPlayerError as err:
            _LOGGER.debug("Unable to fetch playlists from %s: %s", self.client.base_url, err)

        try:
            self._cached_playable_items = await self.client.async_get_playable_items()
        except FalconPlayerError as err:
            _LOGGER.debug("Unable to fetch playable items from %s: %s", self.client.base_url, err)

        try:
            self._cached_presets = await self.client.async_get_command_presets()
        except FalconPlayerError as err:
            _LOGGER.debug("Unable to fetch command presets from %s: %s", self.client.base_url, err)

        try:
            self._cached_test_mode = await self.client.async_get_test_mode()
        except FalconPlayerError as err:
            _LOGGER.debug("Unable to fetch test mode from %s: %s", self.client.base_url, err)

        try:
            self._cached_models = await self.client.async_get_models()
        except FalconPlayerError as err:
            _LOGGER.debug("Unable to fetch models from %s: %s", self.client.base_url, err)

        self._last_metadata_refresh = time.monotonic()

    async def async_refresh_test_mode(self) -> None:
        """Force an immediate refresh of the test mode state."""
        try:
            self._cached_test_mode = await self.client.async_get_test_mode()
        except FalconPlayerError as err:
            _LOGGER.debug("Unable to refresh test mode from %s: %s", self.client.base_url, err)

    async def _async_update_data(self) -> FalconPlayerData:
        """Fetch live status and periodically refresh metadata."""
        try:
            status = await self.client.async_get_status()
        except FalconPlayerConnectionError as err:
            raise UpdateFailed(f"Error connecting to Falcon Player: {err}") from err
        except FalconPlayerError as err:
            raise UpdateFailed(f"Error communicating with Falcon Player: {err}") from err

        now = time.monotonic()
        if (
            self._last_metadata_refresh == 0.0
            or (now - self._last_metadata_refresh) >= METADATA_REFRESH_INTERVAL
        ):
            await self._async_refresh_metadata()

        cur = status.get("current_playlist")
        if isinstance(cur, dict) and cur.get("playlist"):
            self.last_selected_playlist = str(cur["playlist"])

        if str(status.get("status_name") or "").lower() in ("playing", "paused"):
            self.preferred_repeat = bool(safe_int(status.get("repeat_mode"), 0))

        return FalconPlayerData(
            status=status,
            playlists=list(self._cached_playlists),
            playable_items=list(self._cached_playable_items),
            command_presets=list(self._cached_presets),
            test_mode=dict(self._cached_test_mode),
            models=list(self._cached_models),
            last_status_updated=dt_util.utcnow(),
        )
