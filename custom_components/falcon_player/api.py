"""Async REST API client for Falcon Player (FPP)."""

from __future__ import annotations

import json
from typing import Any
from urllib.parse import quote, urlsplit

import aiohttp

from .const import DEFAULT_TEST_MODE_CONFIG, DEFAULT_TIMEOUT


class FalconPlayerError(Exception):
    """Base exception for Falcon Player errors."""


class FalconPlayerConnectionError(FalconPlayerError):
    """Raised when the Falcon Player host cannot be reached."""


class FalconPlayerApiError(FalconPlayerError):
    """Raised when Falcon Player returns an error response."""


def normalize_host(raw_host: str) -> tuple[str, int | None, bool | None]:
    """Normalize a user-supplied host or URL into (host, port, use_ssl)."""
    value = raw_host.strip()
    if "://" in value:
        parsed = urlsplit(value)
        host = parsed.hostname or value
        use_ssl = parsed.scheme.lower() == "https"
        return host, parsed.port, use_ssl
    if "/" in value:
        parsed = urlsplit(f"http://{value}")
        return parsed.hostname or value, parsed.port, None
    return value, None, None


def safe_int(value: Any, default: int | None = None) -> int | None:
    """Safely parse integers returned as strings or numbers by FPP."""
    if value is None or isinstance(value, bool):
        return default
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return default


def safe_float(value: Any, default: float | None = None) -> float | None:
    """Safely parse floats returned as strings or numbers by FPP."""
    if value is None or isinstance(value, bool):
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


class FalconPlayerClient:
    """Client for communicating with the Falcon Player REST API."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        host: str,
        port: int = 80,
        use_ssl: bool = False,
        verify_ssl: bool = True,
        timeout: int = DEFAULT_TIMEOUT,
    ) -> None:
        """Initialize the Falcon Player API client."""
        self._session = session
        self.host = host
        self.port = port
        self.use_ssl = use_ssl
        self.verify_ssl = verify_ssl
        self._timeout = aiohttp.ClientTimeout(total=timeout)

        scheme = "https" if use_ssl else "http"
        default_port = 443 if use_ssl else 80
        host_fmt = f"[{host}]" if ":" in host and not host.startswith("[") else host
        if port == default_port:
            self.base_url = f"{scheme}://{host_fmt}"
        else:
            self.base_url = f"{scheme}://{host_fmt}:{port}"

    async def _request(
        self,
        method: str,
        path: str,
        *,
        json_body: Any = None,
        params: dict[str, Any] | None = None,
        allow_text: bool = False,
    ) -> Any:
        """Execute an HTTP request against the FPP REST API."""
        url = f"{self.base_url}{path}"
        ssl_param: bool | None = None if (not self.use_ssl or self.verify_ssl) else False
        try:
            async with self._session.request(
                method,
                url,
                json=json_body,
                params=params,
                timeout=self._timeout,
                ssl=ssl_param,
            ) as response:
                raw_text = await response.text()
                if response.status >= 400:
                    raise FalconPlayerApiError(
                        f"{method} {path} failed with HTTP {response.status}: "
                        f"{raw_text[:200].strip()}"
                    )
                if not raw_text.strip():
                    return {} if not allow_text else ""
                try:
                    data = json.loads(raw_text)
                except json.JSONDecodeError:
                    if allow_text:
                        return raw_text.strip()
                    raise FalconPlayerApiError(
                        f"{method} {path} returned invalid JSON: {raw_text[:200].strip()}"
                    ) from None
                self._check_fpp_error_payload(method, path, data)
                return data
        except FalconPlayerError:
            raise
        except TimeoutError as err:
            raise FalconPlayerConnectionError(
                f"Timed out connecting to Falcon Player at {self.base_url}"
            ) from err
        except aiohttp.ClientError as err:
            raise FalconPlayerConnectionError(
                f"Failed to connect to Falcon Player at {self.base_url}: "
                f"{err or err.__class__.__name__}"
            ) from err

    @staticmethod
    def _check_fpp_error_payload(method: str, path: str, data: Any) -> None:
        """Raise FalconPlayerApiError if FPP reports an application-level error."""
        if not isinstance(data, dict):
            return
        status = data.get("Status", data.get("status"))
        if isinstance(status, str) and status.lower() == "error":
            msg = data.get("Message") or data.get("message") or "Unknown FPP error"
            raise FalconPlayerApiError(f"{method} {path} returned error: {msg}")

    # ------------------------------------------------------------------
    # Read endpoints
    # ------------------------------------------------------------------

    async def async_get_status(self) -> dict[str, Any]:
        """Return live system and playback status from /api/system/status."""
        data = await self._request("GET", "/api/system/status")
        if not isinstance(data, dict):
            raise FalconPlayerApiError("Unexpected response format for system status")
        return data

    async def async_get_system_info(self) -> dict[str, Any]:
        """Return static system information from /api/system/info."""
        data = await self._request("GET", "/api/system/info")
        if not isinstance(data, dict):
            raise FalconPlayerApiError("Unexpected response format for system info")
        return data

    async def async_get_playlists(self) -> list[str]:
        """Return configured playlists from /api/playlists."""
        data = await self._request("GET", "/api/playlists")
        if isinstance(data, list):
            return [str(item) for item in data]
        return []

    async def async_get_playable_items(self) -> list[str]:
        """Return playlists and sequences from /api/playlists/playable."""
        data = await self._request("GET", "/api/playlists/playable")
        if isinstance(data, list):
            return [str(item) for item in data]
        return []

    async def async_get_sequences(self) -> list[str]:
        """Return sequence names from /api/sequence."""
        data = await self._request("GET", "/api/sequence")
        if isinstance(data, list):
            return [str(item) for item in data]
        return []

    async def async_get_command_presets(self) -> list[dict[str, Any]]:
        """Return configured command presets from /api/commandPresets."""
        data = await self._request("GET", "/api/commandPresets")
        if isinstance(data, dict) and isinstance(data.get("commands"), list):
            return [
                item
                for item in data["commands"]
                if isinstance(item, dict) and item.get("name")
            ]
        return []

    async def async_get_test_mode(self) -> dict[str, Any]:
        """Return test mode status from /api/testmode."""
        data = await self._request("GET", "/api/testmode")
        if isinstance(data, dict):
            return data
        return {"enabled": 0}

    async def async_get_models(self) -> list[str]:
        """Return pixel overlay model names from /api/models."""
        data = await self._request("GET", "/api/models")
        if isinstance(data, list):
            names: list[str] = []
            for item in data:
                if isinstance(item, dict) and item.get("Name"):
                    names.append(str(item["Name"]))
                elif isinstance(item, str):
                    names.append(item)
            return sorted(names)
        return []

    # ------------------------------------------------------------------
    # Command & playback control (POST forms for FPP 10.6 / 11+ support)
    # ------------------------------------------------------------------

    async def async_run_command(
        self, command: str, args: list[Any] | None = None
    ) -> Any:
        """Execute a named FPP command via POST /api/command/{command}."""
        encoded = quote(command, safe="")
        payload = [str(arg) if isinstance(arg, bool) else arg for arg in (args or [])]
        payload = [
            arg.lower() if isinstance(arg, str) and arg in ("True", "False") else arg
            for arg in payload
        ]
        return await self._request(
            "POST",
            f"/api/command/{encoded}",
            json_body=payload,
            allow_text=True,
        )

    async def async_start_playlist(
        self,
        name: str,
        *,
        repeat: bool = False,
        if_not_running: bool = False,
        schedule_protected: bool = False,
    ) -> Any:
        """Start a playlist or sequence using the Start Playlist command."""
        return await self.async_run_command(
            "Start Playlist",
            [
                name,
                "true" if repeat else "false",
                "true" if if_not_running else "false",
                "true" if schedule_protected else "false",
            ],
        )

    async def async_pause_playlist(self) -> Any:
        """Pause the currently running playlist."""
        return await self._request("POST", "/api/playlists/pause", allow_text=True)

    async def async_resume_playlist(self) -> Any:
        """Resume a paused playlist."""
        return await self._request("POST", "/api/playlists/resume", allow_text=True)

    async def async_stop_playlist(self) -> Any:
        """Immediately stop the currently running playlist."""
        return await self._request("POST", "/api/playlists/stop", allow_text=True)

    async def async_stop_gracefully(self) -> Any:
        """Gracefully stop the currently running playlist."""
        return await self._request(
            "POST", "/api/playlists/stopgracefully", allow_text=True
        )

    async def async_stop_gracefully_after_loop(self) -> Any:
        """Gracefully stop the currently running playlist at loop end."""
        return await self._request(
            "POST", "/api/playlists/stopgracefullyafterloop", allow_text=True
        )

    async def async_next_item(self) -> Any:
        """Advance to the next item in the running playlist."""
        return await self.async_run_command("Next Playlist Item")

    async def async_prev_item(self) -> Any:
        """Return to the previous item in the running playlist."""
        return await self.async_run_command("Prev Playlist Item")

    async def async_set_repeat(self, repeat: bool) -> Any:
        """Set repeat mode on the currently running playlist."""
        flag = "true" if repeat else "false"
        return await self._request(
            "POST", f"/api/playlist/repeat/{flag}", allow_text=True
        )

    async def async_set_volume(self, volume: int) -> Any:
        """Set system volume (0-100)."""
        level = max(0, min(100, int(round(volume))))
        return await self._request(
            "POST",
            "/api/system/volume",
            json_body={"volume": level},
            allow_text=True,
        )

    async def async_set_outputs(self, enabled: bool) -> Any:
        """Enable or disable channel outputs."""
        cmd = "Outputs On" if enabled else "Outputs Off"
        return await self.async_run_command(cmd)

    async def async_all_lights_off(self) -> Any:
        """Turn all lights off."""
        return await self.async_run_command("All Lights Off")

    async def async_trigger_preset(self, preset_name: str) -> Any:
        """Trigger a named FPP command preset."""
        return await self.async_run_command("Trigger Command Preset", [preset_name])

    async def async_set_test_mode(
        self,
        enabled: bool,
        channel_range: str | None = None,
        current_config: dict[str, Any] | None = None,
    ) -> Any:
        """Enable or disable FPP channel test mode."""
        if not enabled:
            return await self.async_run_command("Test Stop")
        payload = dict(DEFAULT_TEST_MODE_CONFIG)
        if current_config:
            for key in ("mode", "subMode", "cycleMS", "colorPattern", "channelSet", "channelSetType"):
                if key in current_config and current_config[key] is not None:
                    payload[key] = current_config[key]
        if "channelSet" not in payload or not payload["channelSet"]:
            payload["channelSet"] = _to_one_based_range(channel_range)
        payload["enabled"] = 1
        return await self._request(
            "POST", "/api/testmode", json_body=payload, allow_text=True
        )

    async def async_restart_fppd(self) -> Any:
        """Restart the FPPD daemon."""
        return await self._request("POST", "/api/system/fppd/restart", allow_text=True)

    async def async_reboot(self) -> Any:
        """Reboot the Falcon Player host OS."""
        return await self._request("POST", "/api/system/reboot", allow_text=True)

    async def async_shutdown(self) -> Any:
        """Shut down the Falcon Player host OS."""
        return await self._request("POST", "/api/system/shutdown", allow_text=True)

    # ------------------------------------------------------------------
    # Pixel overlay helpers
    # ------------------------------------------------------------------

    async def async_overlay_model_state(self, model: str, state: int) -> Any:
        """Set an overlay model's active state."""
        encoded = quote(model, safe="")
        return await self._request(
            "PUT",
            f"/api/overlays/model/{encoded}/state",
            json_body={"State": int(state)},
            allow_text=True,
        )

    async def async_overlay_model_fill(
        self, model: str, rgb: tuple[int, int, int] | list[int]
    ) -> Any:
        """Fill an overlay model with a solid RGB color."""
        encoded = quote(model, safe="")
        clamped = [max(0, min(255, int(c))) for c in rgb[:3]]
        return await self._request(
            "PUT",
            f"/api/overlays/model/{encoded}/fill",
            json_body={"RGB": clamped},
            allow_text=True,
        )

    async def async_overlay_model_clear(self, model: str) -> Any:
        """Clear an overlay model's pixel buffer."""
        encoded = quote(model, safe="")
        return await self._request(
            "GET",
            f"/api/overlays/model/{encoded}/clear",
            allow_text=True,
        )


def _to_one_based_range(channel_ranges: str | None) -> str:
    """Convert FPP 0-based channelRanges (e.g. '0-3791') to 1-based test range."""
    if not channel_ranges:
        return "1-512"
    first_range = channel_ranges.split(",")[0].strip()
    if "-" not in first_range:
        return "1-512"
    start_s, end_s = first_range.split("-", 1)
    start = safe_int(start_s)
    end = safe_int(end_s)
    if start is None or end is None or end < start:
        return "1-512"
    if start == 0:
        return f"1-{end + 1}"
    return f"{start}-{end}"
