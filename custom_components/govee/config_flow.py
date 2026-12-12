"""Config flow for Govee integration."""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    BooleanSelector,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .api import GoveeApiClient, GoveeApiError, GoveeAuthError
from .const import (
    CONF_API_KEY,
    CONF_EMAIL,
    CONF_ENABLE_SCENES,
    CONF_IGNORE_GROUPS,
    CONF_PASSWORD,
    CONF_SCAN_INTERVAL,
    DEFAULT_ENABLE_SCENES,
    DEFAULT_IGNORE_GROUPS,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    MAX_SCAN_INTERVAL,
    MIN_SCAN_INTERVAL,
)

_LOGGER = logging.getLogger(__name__)


class GoveeConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Govee."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the initial configuration step."""
        errors: dict[str, str] = {}

        if user_input is not None:
            api_key = user_input[CONF_API_KEY].strip()
            email = (user_input.get(CONF_EMAIL) or "").strip()
            password = user_input.get(CONF_PASSWORD) or ""
            ignore_groups = user_input.get(CONF_IGNORE_GROUPS, DEFAULT_IGNORE_GROUPS)

            session = async_get_clientsession(self.hass)
            client = GoveeApiClient(
                session=session,
                api_key=api_key,
                email=email or None,
                password=password or None,
                ignore_groups=ignore_groups,
            )

            try:
                devices = await client.async_validate_api_key()
            except GoveeAuthError:
                errors["base"] = "invalid_auth"
            except GoveeApiError as err:
                _LOGGER.error("Failed to connect to Govee API: %s", err)
                errors["base"] = "cannot_connect"
            except Exception as err:  # noqa: BLE001
                _LOGGER.exception("Unexpected error during Govee setup: %s", err)
                errors["base"] = "unknown"
            else:
                unique_id = email.lower() if email else api_key[:12]
                await self.async_set_unique_id(unique_id)
                self._abort_if_unique_id_configured()

                title = f"Govee ({email})" if email else f"Govee ({len(devices)} cihaz)"
                return self.async_create_entry(
                    title=title,
                    data={
                        CONF_API_KEY: api_key,
                        CONF_EMAIL: email,
                        CONF_PASSWORD: password,
                    },
                    options={
                        CONF_SCAN_INTERVAL: user_input.get(
                            CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL
                        ),
                        CONF_IGNORE_GROUPS: ignore_groups,
                        CONF_ENABLE_SCENES: user_input.get(
                            CONF_ENABLE_SCENES, DEFAULT_ENABLE_SCENES
                        ),
                    },
                )

        data_schema = vol.Schema(
            {
                vol.Required(CONF_API_KEY): TextSelector(
                    TextSelectorConfig(type=TextSelectorType.PASSWORD)
                ),
                vol.Optional(CONF_EMAIL, default=""): TextSelector(
                    TextSelectorConfig(type=TextSelectorType.EMAIL)
                ),
                vol.Optional(CONF_PASSWORD, default=""): TextSelector(
                    TextSelectorConfig(type=TextSelectorType.PASSWORD)
                ),
                vol.Optional(
                    CONF_SCAN_INTERVAL, default=DEFAULT_SCAN_INTERVAL
                ): NumberSelector(
                    NumberSelectorConfig(
                        min=MIN_SCAN_INTERVAL,
                        max=MAX_SCAN_INTERVAL,
                        step=5,
                        unit_of_measurement="s",
                        mode=NumberSelectorMode.BOX,
                    )
                ),
                vol.Optional(
                    CONF_IGNORE_GROUPS, default=DEFAULT_IGNORE_GROUPS
                ): BooleanSelector(),
                vol.Optional(
                    CONF_ENABLE_SCENES, default=DEFAULT_ENABLE_SCENES
                ): BooleanSelector(),
            }
        )

        return self.async_show_form(
            step_id="user",
            data_schema=data_schema,
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Return the options flow handler."""
        return GoveeOptionsFlowHandler(config_entry)


class GoveeOptionsFlowHandler(OptionsFlow):
    """Handle options flow for Govee."""

    def __init__(self, config_entry: ConfigEntry) -> None:
        self._config_entry = config_entry

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Manage the Govee options."""
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)

        current_interval = self._config_entry.options.get(
            CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL
        )
        current_ignore_groups = self._config_entry.options.get(
            CONF_IGNORE_GROUPS, DEFAULT_IGNORE_GROUPS
        )
        current_enable_scenes = self._config_entry.options.get(
            CONF_ENABLE_SCENES, DEFAULT_ENABLE_SCENES
        )

        schema = vol.Schema(
            {
                vol.Optional(
                    CONF_SCAN_INTERVAL, default=current_interval
                ): NumberSelector(
                    NumberSelectorConfig(
                        min=MIN_SCAN_INTERVAL,
                        max=MAX_SCAN_INTERVAL,
                        step=5,
                        unit_of_measurement="s",
                        mode=NumberSelectorMode.BOX,
                    )
                ),
                vol.Optional(
                    CONF_IGNORE_GROUPS, default=current_ignore_groups
                ): BooleanSelector(),
                vol.Optional(
                    CONF_ENABLE_SCENES, default=current_enable_scenes
                ): BooleanSelector(),
            }
        )

        return self.async_show_form(step_id="init", data_schema=schema)
