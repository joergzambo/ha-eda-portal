"""Einrichtung über die Oberfläche."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.const import CONF_EMAIL, CONF_PASSWORD
from homeassistant.core import callback
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import EdaAuthError, EdaClient, EdaError
from .const import (
    CONF_BACKFILL_DAYS,
    CONF_COMMUNITY_ID,
    CONF_SCAN_HOURS,
    CONF_TIMESTAMPS_UTC,
    DEFAULT_BACKFILL_DAYS,
    DEFAULT_SCAN_HOURS,
    DEFAULT_TIMESTAMPS_UTC,
    DOMAIN,
)

USER_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_EMAIL): selector.TextSelector(
            selector.TextSelectorConfig(type=selector.TextSelectorType.EMAIL)),
        vol.Required(CONF_PASSWORD): selector.TextSelector(
            selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)),
    }
)


def _label(ec: dict[str, Any]) -> str:
    name = ec.get("name") or ec.get("ecid") or ec.get("id")
    return f"{name} ({ec['ecid']})" if ec.get("ecid") and ec.get("ecid") != name else str(name)


class EdaConfigFlow(ConfigFlow, domain=DOMAIN):
    """Config-Flow."""

    VERSION = 1

    def __init__(self) -> None:
        self._email: str | None = None
        self._password: str | None = None
        self._communities: list[dict[str, Any]] = []

    async def _login(self, email: str, password: str) -> list[dict[str, Any]]:
        client = EdaClient(async_get_clientsession(self.hass), email, password)
        await client.login()
        return await client.communities()

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                communities = await self._login(user_input[CONF_EMAIL], user_input[CONF_PASSWORD])
            except EdaAuthError:
                errors["base"] = "invalid_auth"
            except EdaError:
                errors["base"] = "cannot_connect"
            else:
                if not communities:
                    errors["base"] = "no_communities"
                else:
                    self._email = user_input[CONF_EMAIL]
                    self._password = user_input[CONF_PASSWORD]
                    self._communities = communities
                    if len(communities) == 1:
                        return await self._create(communities[0])
                    return await self.async_step_community()
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(USER_SCHEMA, user_input),
            errors=errors,
        )

    async def async_step_community(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            ec = next(c for c in self._communities if c["id"] == user_input[CONF_COMMUNITY_ID])
            return await self._create(ec)
        options = [selector.SelectOptionDict(value=c["id"], label=_label(c)) for c in self._communities]
        return self.async_show_form(
            step_id="community",
            data_schema=vol.Schema({vol.Required(CONF_COMMUNITY_ID): selector.SelectSelector(
                selector.SelectSelectorConfig(options=options))}),
        )

    async def _create(self, ec: dict[str, Any]) -> ConfigFlowResult:
        await self.async_set_unique_id(ec["id"])
        self._abort_if_unique_id_configured()
        return self.async_create_entry(
            title=f"EEG {ec.get('name') or ec['id']}",
            data={CONF_EMAIL: self._email, CONF_PASSWORD: self._password, CONF_COMMUNITY_ID: ec["id"]},
        )

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        entry = self._get_reauth_entry()
        if user_input is not None:
            try:
                await self._login(entry.data[CONF_EMAIL], user_input[CONF_PASSWORD])
            except EdaAuthError:
                errors["base"] = "invalid_auth"
            except EdaError:
                errors["base"] = "cannot_connect"
            else:
                return self.async_update_reload_and_abort(
                    entry, data_updates={CONF_PASSWORD: user_input[CONF_PASSWORD]})
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema({vol.Required(CONF_PASSWORD): selector.TextSelector(
                selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD))}),
            description_placeholders={"email": entry.data[CONF_EMAIL]},
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return EdaOptionsFlow()


class EdaOptionsFlow(OptionsFlow):
    """Optionen: Abrufintervall, Nachladezeitraum, Zeitzone."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        opts = self.config_entry.options
        schema = vol.Schema(
            {
                vol.Required(CONF_SCAN_HOURS, default=opts.get(CONF_SCAN_HOURS, DEFAULT_SCAN_HOURS)):
                    selector.NumberSelector(selector.NumberSelectorConfig(
                        min=1, max=24, step=1, unit_of_measurement="h",
                        mode=selector.NumberSelectorMode.BOX)),
                vol.Required(CONF_BACKFILL_DAYS,
                             default=opts.get(CONF_BACKFILL_DAYS, DEFAULT_BACKFILL_DAYS)):
                    selector.NumberSelector(selector.NumberSelectorConfig(
                        min=1, max=730, step=1, unit_of_measurement="d",
                        mode=selector.NumberSelectorMode.BOX)),
                vol.Required(CONF_TIMESTAMPS_UTC,
                             default=opts.get(CONF_TIMESTAMPS_UTC, DEFAULT_TIMESTAMPS_UTC)):
                    selector.BooleanSelector(),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
