"""Constants for the Falcon Player integration."""

from __future__ import annotations

DOMAIN = "falcon_player"

CONF_SCAN_INTERVAL = "scan_interval"

DEFAULT_PORT = 80
DEFAULT_USE_SSL = False
DEFAULT_VERIFY_SSL = True
DEFAULT_SCAN_INTERVAL = 5
MIN_SCAN_INTERVAL = 1
MAX_SCAN_INTERVAL = 300
DEFAULT_TIMEOUT = 10

# Refresh playlists, command presets, and test mode less frequently than status
# to avoid unnecessary load on Raspberry Pi-based FPP hosts.
METADATA_REFRESH_INTERVAL = 60

PLATFORMS = [
    "binary_sensor",
    "button",
    "media_player",
    "number",
    "select",
    "sensor",
    "switch",
]

SERVICE_START_PLAYLIST = "start_playlist"
SERVICE_RUN_COMMAND = "run_command"
SERVICE_TRIGGER_PRESET = "trigger_preset"
SERVICE_STOP = "stop"
SERVICE_SET_OVERLAY_MODEL = "set_overlay_model"

ATTR_PLAYLIST = "playlist"
ATTR_REPEAT = "repeat"
ATTR_IF_NOT_RUNNING = "if_not_running"
ATTR_SCHEDULE_PROTECTED = "schedule_protected"
ATTR_COMMAND = "command"
ATTR_ARGS = "args"
ATTR_PRESET_NAME = "preset_name"
ATTR_MODE = "mode"
ATTR_MODEL = "model"
ATTR_STATE = "state"
ATTR_RGB = "rgb"
ATTR_CLEAR = "clear"

STOP_MODE_NOW = "now"
STOP_MODE_GRACEFUL = "graceful"
STOP_MODE_AFTER_LOOP = "after_loop"

DEFAULT_TEST_MODE_CONFIG = {
    "mode": "RGBChase",
    "subMode": "RGBChase-RGB",
    "cycleMS": 1000,
    "colorPattern": "FF000000FF000000FF",
    "enabled": 1,
    "channelSetType": "channelRange",
}
