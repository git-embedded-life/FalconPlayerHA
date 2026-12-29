"""The Falcon Player integration."""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PORT, CONF_SSL, CONF_VERIFY_SSL
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv, device_registry as dr
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import FalconPlayerClient, FalconPlayerError
from .const import (
    ATTR_ARGS,
    ATTR_CLEAR,
    ATTR_COMMAND,
    ATTR_IF_NOT_RUNNING,
    ATTR_MODE,
    ATTR_MODEL,
    ATTR_PLAYLIST,
    ATTR_PRESET_NAME,
    ATTR_REPEAT,
    ATTR_RGB,
    ATTR_SCHEDULE_PROTECTED,
    ATTR_STATE,
    CONF_SCAN_INTERVAL,
    DEFAULT_PORT,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_USE_SSL,
    DEFAULT_VERIFY_SSL,
    DOMAIN,
    PLATFORMS,
    SERVICE_RUN_COMMAND,
    SERVICE_SET_OVERLAY_MODEL,
    SERVICE_START_PLAYLIST,
    SERVICE_STOP,
    SERVICE_TRIGGER_PRESET,
    STOP_MODE_AFTER_LOOP,
    STOP_MODE_GRACEFUL,
    STOP_MODE_NOW,
)
from .coordinator import FalconPlayerDataUpdateCoordinator

_LOGGER = logging.getLogger(__name__)

type FalconPlayerConfigEntry = ConfigEntry[FalconPlayerDataUpdateCoordinator]

CONF_DEVICE_ID = "device_id"
CONF_CONFIG_ENTRY_ID = "config_entry_id"

_TARGET_FIELDS = {
    vol.Optional(CONF_DEVICE_ID): cv.string,
    vol.Optional(CONF_CONFIG_ENTRY_ID): cv.string,
}

SERVICE_START_PLAYLIST_SCHEMA = vol.Schema(
    {
        **_TARGET_FIELDS,
        vol.Required(ATTR_PLAYLIST): cv.string,
        vol.Optional(ATTR_REPEAT, default=False): cv.boolean,
        vol.Optional(ATTR_IF_NOT_RUNNING, default=False): cv.boolean,
        vol.Optional(ATTR_SCHEDULE_PROTECTED, default=False): cv.boolean,
    }
)

SERVICE_RUN_COMMAND_SCHEMA = vol.Schema(
    {
        **_TARGET_FIELDS,
        vol.Required(ATTR_COMMAND): cv.string,
        vol.Optional(ATTR_ARGS, default=[]): vol.All(cv.ensure_list, [object]),
    }
)

SERVICE_TRIGGER_PRESET_SCHEMA = vol.Schema(
    {
        **_TARGET_FIELDS,
        vol.Required(ATTR_PRESET_NAME): cv.string,
    }
)

SERVICE_STOP_SCHEMA = vol.Schema(
    {
        **_TARGET_FIELDS,
        vol.Optional(ATTR_MODE, default=STOP_MODE_GRACEFUL): vol.In(
            [STOP_MODE_NOW, STOP_MODE_GRACEFUL, STOP_MODE_AFTER_LOOP]
        ),
    }
)

SERVICE_SET_OVERLAY_MODEL_SCHEMA = vol.Schema(
    {
        **_TARGET_FIELDS,
        vol.Required(ATTR_MODEL): cv.string,
        vol.Optional(ATTR_STATE): vol.All(vol.Coerce(int), vol.Range(min=0, max=3)),
        vol.Optional(ATTR_RGB): vol.All(
            cv.ensure_list,
            vol.Length(min=3, max=3),
            [vol.All(vol.Coerce(int), vol.Range(min=0, max=255))],
        ),
        vol.Optional(ATTR_CLEAR, default=False): cv.boolean,
    }
)


def _resolve_coordinators(
    hass: HomeAssistant, call_data: dict[str, Any]
) -> list[FalconPlayerDataUpdateCoordinator]:
    """Resolve target Falcon Player coordinator(s) for a service call."""
    entries: list[FalconPlayerConfigEntry] = hass.config_entries.async_loaded_entries(
        DOMAIN
    )
    if not entries:
        raise ServiceValidationError("No Falcon Player integrations are loaded.")

    config_entry_id = call_data.get(CONF_CONFIG_ENTRY_ID)
    if config_entry_id:
        for entry in entries:
            if entry.entry_id == config_entry_id:
                return [entry.runtime_data]
        raise ServiceValidationError(
            f"Falcon Player config entry '{config_entry_id}' not found."
        )

    device_id = call_data.get(CONF_DEVICE_ID)
    if device_id:
        dev_reg = dr.async_get(hass)
        device = dev_reg.async_get(device_id)
        if not device:
            raise ServiceValidationError(f"Device '{device_id}' not found.")
        matched = [
            entry.runtime_data
            for entry in entries
            if entry.entry_id in device.config_entries
        ]
        if matched:
            return matched
        raise ServiceValidationError(
            f"Device '{device_id}' does not belong to a Falcon Player integration."
        )

    if len(entries) == 1:
        return [entries[0].runtime_data]

    raise ServiceValidationError(
        "Multiple Falcon Player devices are configured; specify 'device_id' or "
        "'config_entry_id'."
    )


def _async_register_services(hass: HomeAssistant) -> None:
    """Register domain-level services once."""
    if hass.services.has_service(DOMAIN, SERVICE_START_PLAYLIST):
        return

    async def _handle_start_playlist(call: ServiceCall) -> None:
        for coordinator in _resolve_coordinators(hass, call.data):
            try:
                await coordinator.client.async_start_playlist(
                    call.data[ATTR_PLAYLIST],
                    repeat=call.data[ATTR_REPEAT],
                    if_not_running=call.data[ATTR_IF_NOT_RUNNING],
                    schedule_protected=call.data[ATTR_SCHEDULE_PROTECTED],
                )
            except FalconPlayerError as err:
                raise HomeAssistantError(
                    f"Failed to start playlist '{call.data[ATTR_PLAYLIST]}': {err}"
                ) from err
            await coordinator.async_request_refresh()

    async def _handle_run_command(call: ServiceCall) -> None:
        for coordinator in _resolve_coordinators(hass, call.data):
            try:
                await coordinator.client.async_run_command(
                    call.data[ATTR_COMMAND], call.data[ATTR_ARGS]
                )
            except FalconPlayerError as err:
                raise HomeAssistantError(
                    f"Failed to run command '{call.data[ATTR_COMMAND]}': {err}"
                ) from err
            await coordinator.async_request_refresh()

    async def _handle_trigger_preset(call: ServiceCall) -> None:
        for coordinator in _resolve_coordinators(hass, call.data):
            try:
                await coordinator.client.async_trigger_preset(call.data[ATTR_PRESET_NAME])
            except FalconPlayerError as err:
                raise HomeAssistantError(
                    f"Failed to trigger preset '{call.data[ATTR_PRESET_NAME]}': {err}"
                ) from err
            await coordinator.async_request_refresh()

    async def _handle_stop(call: ServiceCall) -> None:
        mode = call.data[ATTR_MODE]
        for coordinator in _resolve_coordinators(hass, call.data):
            try:
                if mode == STOP_MODE_NOW:
                    await coordinator.client.async_stop_playlist()
                elif mode == STOP_MODE_AFTER_LOOP:
                    await coordinator.client.async_stop_gracefully_after_loop()
                else:
                    await coordinator.client.async_stop_gracefully()
            except FalconPlayerError as err:
                raise HomeAssistantError(
                    f"Failed to stop Falcon Player ({mode}): {err}"
                ) from err
            await coordinator.async_request_refresh()

    async def _handle_set_overlay_model(call: ServiceCall) -> None:
        model = call.data[ATTR_MODEL]
        state = call.data.get(ATTR_STATE)
        rgb = call.data.get(ATTR_RGB)
        clear = call.data.get(ATTR_CLEAR, False)
        for coordinator in _resolve_coordinators(hass, call.data):
            try:
                if state is not None:
                    await coordinator.client.async_overlay_model_state(model, state)
                if clear:
                    await coordinator.client.async_overlay_model_clear(model)
                elif rgb is not None:
                    await coordinator.client.async_overlay_model_fill(model, rgb)
            except FalconPlayerError as err:
                raise HomeAssistantError(
                    f"Failed to update overlay model '{model}': {err}"
                ) from err

    hass.services.async_register(
        DOMAIN,
        SERVICE_START_PLAYLIST,
        _handle_start_playlist,
        schema=SERVICE_START_PLAYLIST_SCHEMA,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_RUN_COMMAND,
        _handle_run_command,
        schema=SERVICE_RUN_COMMAND_SCHEMA,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_TRIGGER_PRESET,
        _handle_trigger_preset,
        schema=SERVICE_TRIGGER_PRESET_SCHEMA,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_STOP,
        _handle_stop,
        schema=SERVICE_STOP_SCHEMA,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_OVERLAY_MODEL,
        _handle_set_overlay_model,
        schema=SERVICE_SET_OVERLAY_MODEL_SCHEMA,
    )


async def async_setup_entry(
    hass: HomeAssistant, entry: FalconPlayerConfigEntry
) -> bool:
    """Set up Falcon Player from a config entry."""
    host = entry.data[CONF_HOST]
    port = entry.data.get(CONF_PORT, DEFAULT_PORT)
    use_ssl = entry.data.get(CONF_SSL, DEFAULT_USE_SSL)
    verify_ssl = entry.options.get(
        CONF_VERIFY_SSL, entry.data.get(CONF_VERIFY_SSL, DEFAULT_VERIFY_SSL)
    )
    scan_interval = entry.options.get(
        CONF_SCAN_INTERVAL, entry.data.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
    )

    session = async_get_clientsession(hass)
    client = FalconPlayerClient(
        session=session,
        host=host,
        port=port,
        use_ssl=use_ssl,
        verify_ssl=verify_ssl,
    )

    coordinator = FalconPlayerDataUpdateCoordinator(
        hass,
        client,
        name=entry.title,
        scan_interval=scan_interval,
    )
    await coordinator.async_config_entry_first_refresh()

    entry.runtime_data = coordinator
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))

    _async_register_services(hass)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def _async_update_listener(
    hass: HomeAssistant, entry: FalconPlayerConfigEntry
) -> None:
    """Reload the integration when options change."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(
    hass: HomeAssistant, entry: FalconPlayerConfigEntry
) -> bool:
    """Unload a Falcon Player config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok and not hass.config_entries.async_loaded_entries(DOMAIN):
        for service_name in (
            SERVICE_START_PLAYLIST,
            SERVICE_RUN_COMMAND,
            SERVICE_TRIGGER_PRESET,
            SERVICE_STOP,
            SERVICE_SET_OVERLAY_MODEL,
        ):
            if hass.services.has_service(DOMAIN, service_name):
                hass.services.async_remove(DOMAIN, service_name)
    return unload_ok
