"""Config flow for Falcon Player integration."""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.const import CONF_HOST, CONF_PORT, CONF_SSL, CONF_VERIFY_SSL
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import (
    FalconPlayerApiError,
    FalconPlayerClient,
    FalconPlayerConnectionError,
    normalize_host,
)
from .const import (
    CONF_SCAN_INTERVAL,
    DEFAULT_PORT,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_USE_SSL,
    DEFAULT_VERIFY_SSL,
    DOMAIN,
    MAX_SCAN_INTERVAL,
    MIN_SCAN_INTERVAL,
)

_LOGGER = logging.getLogger(__name__)


def _build_user_schema(defaults: dict[str, Any] | None = None) -> vol.Schema:
    defaults = defaults or {}
    return vol.Schema(
        {
            vol.Required(CONF_HOST, default=defaults.get(CONF_HOST, "")): str,
            vol.Optional(
                CONF_PORT, default=defaults.get(CONF_PORT, DEFAULT_PORT)
            ): vol.All(vol.Coerce(int), vol.Range(min=1, max=65535)),
            vol.Optional(
                CONF_SSL, default=defaults.get(CONF_SSL, DEFAULT_USE_SSL)
            ): bool,
            vol.Optional(
                CONF_VERIFY_SSL,
                default=defaults.get(CONF_VERIFY_SSL, DEFAULT_VERIFY_SSL),
            ): bool,
            vol.Optional(
                CONF_SCAN_INTERVAL,
                default=defaults.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
            ): vol.All(
                vol.Coerce(int),
                vol.Range(min=MIN_SCAN_INTERVAL, max=MAX_SCAN_INTERVAL),
            ),
        }
    )


class FalconPlayerConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Falcon Player."""

    VERSION = 1

    async def _async_validate_input(
        self, user_input: dict[str, Any]
    ) -> tuple[dict[str, Any], dict[str, Any], dict[str, str]]:
        """Validate connection details and return normalized data, status, errors."""
        errors: dict[str, str] = {}
        host, parsed_port, parsed_ssl = normalize_host(user_input[CONF_HOST])

        use_ssl = user_input.get(CONF_SSL, DEFAULT_USE_SSL)
        if parsed_ssl is not None:
            use_ssl = parsed_ssl

        port = user_input.get(CONF_PORT, DEFAULT_PORT)
        if parsed_port is not None:
            port = parsed_port
        elif parsed_ssl is True and port == DEFAULT_PORT:
            port = 443

        verify_ssl = user_input.get(CONF_VERIFY_SSL, DEFAULT_VERIFY_SSL)
        scan_interval = user_input.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)

        data = {
            CONF_HOST: host,
            CONF_PORT: port,
            CONF_SSL: use_ssl,
            CONF_VERIFY_SSL: verify_ssl,
            CONF_SCAN_INTERVAL: scan_interval,
        }

        if not host:
            errors[CONF_HOST] = "invalid_host"
            return data, {}, errors

        session = async_get_clientsession(self.hass)
        client = FalconPlayerClient(
            session=session,
            host=host,
            port=port,
            use_ssl=use_ssl,
            verify_ssl=verify_ssl,
        )

        try:
            status = await client.async_get_status()
        except FalconPlayerConnectionError:
            errors["base"] = "cannot_connect"
            return data, {}, errors
        except FalconPlayerApiError:
            errors["base"] = "invalid_response"
            return data, {}, errors
        except Exception:  # pragma: no cover - defensive logging
            _LOGGER.exception("Unexpected error validating Falcon Player at %s", host)
            errors["base"] = "unknown"
            return data, {}, errors

        return data, status, errors

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the initial step."""
        errors: dict[str, str] = {}
        if user_input is not None:
            data, status, errors = await self._async_validate_input(user_input)
            if not errors:
                adv = status.get("advancedView") if isinstance(status.get("advancedView"), dict) else {}
                unique_id = (
                    status.get("uuid")
                    or adv.get("uuid")
                    or f"{data[CONF_HOST]}:{data[CONF_PORT]}"
                )
                await self.async_set_unique_id(str(unique_id))
                self._abort_if_unique_id_configured(updates=data)

                host_name = (
                    status.get("host_name")
                    or adv.get("HostName")
                    or data[CONF_HOST]
                )
                title = f"{host_name} ({data[CONF_HOST]})" if host_name != data[CONF_HOST] else str(host_name)
                return self.async_create_entry(title=title, data=data)

        return self.async_show_form(
            step_id="user",
            data_schema=_build_user_schema(user_input),
            errors=errors,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle reconfiguration of an existing Falcon Player entry."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            data, status, errors = await self._async_validate_input(user_input)
            if not errors:
                adv = status.get("advancedView") if isinstance(status.get("advancedView"), dict) else {}
                unique_id = status.get("uuid") or adv.get("uuid")
                if unique_id:
                    await self.async_set_unique_id(str(unique_id))
                    self._abort_if_unique_id_mismatch()
                return self.async_update_reload_and_abort(entry, data_updates=data)

        defaults = {**entry.data, **entry.options, **(user_input or {})}
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=_build_user_schema(defaults),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Return the options flow handler."""
        return FalconPlayerOptionsFlow()


class FalconPlayerOptionsFlow(OptionsFlow):
    """Handle options for an existing Falcon Player config entry."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Manage Falcon Player options."""
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)

        current_interval = self.config_entry.options.get(
            CONF_SCAN_INTERVAL,
            self.config_entry.data.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
        )
        current_verify = self.config_entry.options.get(
            CONF_VERIFY_SSL,
            self.config_entry.data.get(CONF_VERIFY_SSL, DEFAULT_VERIFY_SSL),
        )

        schema = vol.Schema(
            {
                vol.Optional(
                    CONF_SCAN_INTERVAL, default=current_interval
                ): vol.All(
                    vol.Coerce(int),
                    vol.Range(min=MIN_SCAN_INTERVAL, max=MAX_SCAN_INTERVAL),
                ),
                vol.Optional(CONF_VERIFY_SSL, default=current_verify): bool,
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
