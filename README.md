# Falcon Player for Home Assistant

A custom Home Assistant integration for controlling and monitoring **Falcon Player (FPP)** via its built-in REST API (`local_polling`, zero external dependencies).

Built and tested against **FPP v10.6** (uses non-deprecated `POST` endpoints for FPP 11+ compatibility).

## Why REST API?

- **Zero setup on FPP**: Works out of the box with just the player's IP address or hostname.
- **Complete control**: Playback, playlists, sequences, repeat, volume, channel outputs, test mode, command presets, pixel overlay models, arbitrary FPP commands, and system actions.
- **Rich telemetry**: A single poll to `/api/system/status` retrieves playback state, elapsed/remaining time, scheduler status, next playlist, CPU temperature, CPU/memory/disk usage, uptime, and health flags.
- **Low overhead**: Playlists, command presets, models, and test mode refresh every 60 seconds rather than every status poll to keep Raspberry Pi hosts light.

> **Note on MQTT**: FPP also supports MQTT for push-based status updates if you configure FPP to connect to your Mosquitto broker. MQTT doesn't require polling, but it requires extra FPP configuration and exposes less structured metadata than `/api/system/status`. Using the REST API as the primary transport gives full functionality with minimal setup.

## Installation

Includes local brand icons and logos in `custom_components/falcon_player/brand/` (light and dark variants, automatically used by Home Assistant 2026.3+).

### Via HACS (Custom Repository)

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=git-embedded-life&repository=FalconPlayerHA&category=integration)

1. In Home Assistant, open **HACS → Integrations → ⋮ → Custom repositories**.
2. Add `https://github.com/git-embedded-life/FalconPlayerHA` with category **Integration**.
3. Install **Falcon Player** and restart Home Assistant.

### Manual

1. Copy `custom_components/falcon_player` into your Home Assistant `config/custom_components/` directory.
2. Restart Home Assistant.

## Configuration

[![Open your Home Assistant instance and start setting up a new integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=falcon_player)

1. Go to **Settings → Devices & Services → Add Integration**.
2. Search for **Falcon Player**.
3. Enter your FPP host/IP address (e.g. `192.168.105.10`), port (default `80`), SSL settings, and polling interval (default `5` seconds).

Multiple FPP instances are supported; each instance is uniquely identified by its FPP `uuid`. You can adjust polling interval and SSL verification in **Options**, or change host/port via **Reconfigure**.

## Entities Created

### Media Player
- Full playback control (`play`, `pause`, `stop`, `previous`, `next`, `volume`, `repeat`, `select_source`, `play_media`, `turn_on`, `turn_off`).
- `source_list` includes both playlists and `.fseq` sequences from `/api/playlists/playable`.
- Exposes `current_playlist`, `current_sequence`, `current_song`, `playlist_index`, `playlist_count`, `time_elapsed`, `time_remaining`, `mode`, `fppd_status`, `outputs_enabled`, `scheduler_status`, `next_playlist`, and `next_playlist_start_time` as attributes.

### Controls
- **Select**: `Playlist` (dropdown of configured playlists; selecting starts playback).
- **Number**: `Volume` (`0–100%` slider).
- **Switch**: `Channel outputs`, `Repeat` (applied immediately when running, or queued for the next playlist start when idle), `Test mode` (config category).
- **Buttons**:
  - `Stop gracefully`, `Stop after loop`, `Stop now`
  - `Next playlist item`, `Previous playlist item`
  - `All lights off`
  - `Restart FPPD` (config category)
  - `Reboot`, `Shutdown` (config category, disabled by default for safety)
  - One button per configured FPP **Command Preset** (e.g. `Preset: Home_Assistant_Play`). New presets are added automatically on refresh.

### Sensors & Binary Sensors
- Playback sensors: `Status`, `Current playlist`, `Current sequence`, `Time elapsed`, `Time remaining`, `Next playlist`, `Scheduler status`.
- Diagnostic sensors: `FPP mode`, `CPU temperature`, `CPU usage`, `Memory usage`, `Media disk free`, `Uptime` (disabled by default).
- Diagnostic binary sensors: `FPPD running`, `Scheduler enabled`, `Power issue`, `Restart required`, `Global pause`.

## Services (Actions)

- `falcon_player.start_playlist`: Start a playlist or `.fseq` sequence with optional `repeat`, `if_not_running`, and `schedule_protected` flags.
- `falcon_player.stop`: Stop playback with `mode` set to `graceful`, `after_loop`, or `now`.
- `falcon_player.trigger_preset`: Trigger any configured FPP command preset by name.
- `falcon_player.run_command`: Execute any named FPP command with a JSON array of `args` via `POST /api/command/{command}`.
- `falcon_player.set_overlay_model`: Set overlay model `state` (`0–3`), fill with `rgb` (`[R, G, B]`), or `clear` the buffer.

## License

GPL-3.0 — see [LICENSE](LICENSE).
