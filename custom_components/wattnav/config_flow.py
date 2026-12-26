"""Volkswagen onboarding with explicit, guided portal request setup."""
from __future__ import annotations

import asyncio
import re
import aiohttp
import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.helpers.selector import (
    SelectOptionDict, SelectSelector, SelectSelectorConfig,
    TextSelector, TextSelectorConfig, TextSelectorType,
    EntitySelector, EntitySelectorConfig,
)

from homeassistant.core import callback
from homeassistant.helpers import entity_registry as er

from .const import DOMAIN, PORTAL
from .providers.easee import model as easee
from .providers.stellantis.model import SOURCE_DOMAINS, SOURCE_PLATFORM, validate_sources
from .providers.volkswagen.api import ApiError, AuthError, ConsentRequiredError, LoginFlowError
from .providers.volkswagen.client import make_client, new_session, request_identifier, validate_vin


def credentials_schema(defaults=None):
    defaults = defaults or {}
    fields = {
        vol.Required("email", default=defaults.get("email", "")): TextSelector(),
        vol.Required("password"): TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD)),
        vol.Required("country", default=defaults.get("country", "se")): str,
        vol.Required("language", default=defaults.get("language", "sv")): str,
    }
    return vol.Schema(fields)


def normalize(user_input):
    data = dict(user_input)
    data["email"] = data["email"].strip()
    for key in ("country", "language"):
        data[key] = data[key].strip().lower()
        if not re.fullmatch(r"[a-z]{2}", data[key]):
            raise ValueError("Invalid locale")
    return data


def error_key(err):
    if isinstance(err, ConsentRequiredError):
        return "consent_required"
    if isinstance(err, AuthError):
        return "invalid_auth"
    if isinstance(err, LoginFlowError):
        return "login_flow_changed"
    if isinstance(err, ValueError):
        return "invalid_input"
    return "cannot_connect"


async def get_vehicles(data):
    async with new_session() as session:
        client = make_client(session, data)
        async with asyncio.timeout(90):
            vehicles = await client.async_list_vehicles()
    valid = {}
    for item in vehicles:
        if not isinstance(item, dict):
            continue
        try:
            vin = validate_vin(str(item.get("vin", "")).upper())
        except ApiError:
            continue
        valid[vin] = str(item.get("nickname") or "Volkswagen")[:100]
    return valid


async def check_request(data, vin):
    async with new_session() as session:
        client = make_client(session, data)
        async with asyncio.timeout(90):
            return bool(await request_identifier(client, vin))


ERRORS = (ApiError, aiohttp.ClientError, TimeoutError, ValueError, TypeError, KeyError)


class WattNavConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def __init__(self):
        self._data = {}
        self._vehicles = {}
        self._vin = None
        self._detected = False

    async def async_step_user(self, user_input=None) -> ConfigFlowResult:
        if user_input is not None:
            if user_input.get("provider") == "easee":
                return await self.async_step_easee()
            if user_input.get("provider") == "stellantis":
                return await self.async_step_stellantis()
            if user_input.get("provider") == "volkswagen":
                return await self.async_step_volkswagen()
        return self.async_show_form(step_id="user", data_schema=vol.Schema({
            vol.Required("provider"): SelectSelector(SelectSelectorConfig(options=[
                SelectOptionDict(value="volkswagen", label="Volkswagen"),
                SelectOptionDict(value="stellantis", label="Peugeot / Stellantis (HA)"),
                SelectOptionDict(value="easee", label="Easee (HA)"),
            ]))
        }))

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return WattNavOptionsFlow()

    async def async_step_easee(self, user_input=None):
        errors = {}
        if user_input is not None:
            sources = {key: user_input[key] for key in easee.SOURCE_KEYS if user_input.get(key)}
            try:
                device_id = easee.validate_sources(sources, er.async_get(self.hass).async_get)
            except ValueError:
                errors["base"] = "invalid_easee_sources"
            else:
                await self.async_set_unique_id(f"easee_{device_id}")
                self._abort_if_unique_id_configured()
                nickname = user_input.get("nickname", "").strip()[:100] or "Easee"
                return self.async_create_entry(title=nickname, data={
                    "provider": "easee", "source_device": device_id,
                    "nickname": nickname, "sources": sources,
                })
        fields = {vol.Optional("nickname"): str}
        for key, (domain, _) in easee.SOURCE_KEYS.items():
            field = vol.Required(key) if key in easee.REQUIRED else vol.Optional(key)
            fields[field] = EntitySelector(EntitySelectorConfig(domain=domain, integration=easee.SOURCE_PLATFORM))
        return self.async_show_form(step_id="easee", data_schema=vol.Schema(fields), errors=errors)

    async def async_step_stellantis(self, user_input=None) -> ConfigFlowResult:
        errors = {}
        if user_input is not None:
            sources = {key: user_input[key] for key in SOURCE_DOMAINS if user_input.get(key)}
            try:
                device_id = validate_sources(sources, er.async_get(self.hass).async_get)
            except ValueError:
                errors["base"] = "invalid_stellantis_sources"
            else:
                await self.async_set_unique_id(f"stellantis_{device_id}")
                self._abort_if_unique_id_configured()
                nickname = user_input.get("nickname", "").strip()[:100] or "Peugeot"
                return self.async_create_entry(title=nickname, data={
                    "provider": "stellantis", "source_device": device_id,
                    "nickname": nickname, "sources": sources,
                })
        fields = {vol.Optional("nickname"): str}
        for key, domain in SOURCE_DOMAINS.items():
            field = vol.Required(key) if key == "soc" else vol.Optional(key)
            fields[field] = EntitySelector(EntitySelectorConfig(domain=domain, integration=SOURCE_PLATFORM))
        return self.async_show_form(step_id="stellantis", data_schema=vol.Schema(fields), errors=errors)

    async def async_step_volkswagen(self, user_input=None) -> ConfigFlowResult:
        errors = {}
        if user_input is not None:
            try:
                self._data = normalize(user_input)
                self._vehicles = await get_vehicles(self._data)
                if self._vehicles:
                    return await self.async_step_vehicle()
                errors["base"] = "no_vehicles"
            except ERRORS as err:
                errors["base"] = error_key(err)
        return self.async_show_form(step_id="volkswagen", data_schema=credentials_schema(self._data),
                                    errors=errors, description_placeholders={"portal": PORTAL})

    async def async_step_vehicle(self, user_input=None) -> ConfigFlowResult:
        errors = {}
        if user_input is not None:
            vin = user_input["vin"]
            if vin not in self._vehicles:
                errors["base"] = "invalid_input"
            else:
                await self.async_set_unique_id(f"volkswagen_{vin}")
                self._abort_if_unique_id_configured()
                self._vin = vin
                try:
                    self._detected = await check_request(self._data, self._vin)
                except ERRORS as err:
                    # A portal error must not be interpreted as proof no request exists.
                    self._detected = False
                    return self._subscription_form(error_key(err))
                return self._subscription_form()
        options = [SelectOptionDict(value=vin, label=f"{name} (…{vin[-6:]})") for vin, name in self._vehicles.items()]
        return self.async_show_form(step_id="vehicle", errors=errors,
                                    data_schema=vol.Schema({vol.Required("vin"): SelectSelector(SelectSelectorConfig(options=options))}))

    def _subscription_form(self, error=None):
        return self.async_show_form(
            step_id="subscription",
            data_schema=vol.Schema({
                vol.Required("confirm_portal_settings", default=False): bool,
                vol.Optional("finish_waiting", default=False): bool,
            }),
            description_placeholders={"portal": PORTAL, "request_status": "Identifier found" if self._detected else "Not verified"},
            errors={"base": error} if error else {},
        )

    async def async_step_subscription(self, user_input=None) -> ConfigFlowResult:
        if user_input is None:
            return self._subscription_form()
        if user_input.get("finish_waiting"):
            return self._save_vehicle()
        if not user_input.get("confirm_portal_settings"):
            return self._subscription_form("confirm_settings")
        try:
            self._detected = await check_request(self._data, self._vin)
        except ERRORS as err:
            return self._subscription_form(error_key(err))
        if not self._detected:
            return self._subscription_form("request_not_detected")
        return self._save_vehicle()

    def _save_vehicle(self):
        # No raw metadata, request tokens, subscription IDs or cookie jar saved.
        return self.async_create_entry(
            title=f"Volkswagen {self._vehicles[self._vin]}",
            data={**self._data, "provider": "volkswagen", "vin": self._vin, "nickname": self._vehicles[self._vin]},
        )

    async def async_step_reauth(self, entry_data):
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input=None):
        entry = self._get_reauth_entry()
        errors = {}
        if user_input is not None:
            try:
                data = normalize(user_input)
                vehicles = await get_vehicles(data)
                if entry.data["vin"] not in vehicles:
                    errors["base"] = "wrong_account"
                else:
                    return self.async_update_reload_and_abort(entry, data_updates=data)
            except ERRORS as err:
                errors["base"] = error_key(err)
        return self.async_show_form(step_id="reauth_confirm", errors=errors,
                                    description_placeholders={"portal": PORTAL},
                                    data_schema=credentials_schema(entry.data))


class WattNavOptionsFlow(OptionsFlow):
    """Only modify local charger association; never call a charger service."""

    async def async_step_init(self, user_input=None):
        if self.config_entry.data.get("provider") != "easee":
            return self.async_abort(reason="options_not_supported")
        entries = self.hass.config_entries.async_entries(DOMAIN)
        errors = {}
        options = [SelectOptionDict(value=easee.ASSIGNMENT_NONE, label="Unassigned / Ej tilldelad"),
                   SelectOptionDict(value=easee.ASSIGNMENT_GUEST, label="Guest / Okänd bil")]
        options.extend(SelectOptionDict(value=entry.entry_id, label=entry.title)
                       for entry in easee.vehicle_entries(entries).values())
        if user_input is not None:
            selection = user_input["assignment"]
            status, _ = easee.assignment_state(entries, self.config_entry, selection)
            if status in {"conflict", "missing_vehicle"}:
                errors["base"] = status
            else:
                return self.async_create_entry(title="", data={
                    **self.config_entry.options, "assignment": selection,
                })
        selected = self.config_entry.options.get("assignment", easee.ASSIGNMENT_NONE)
        if selected not in {option["value"] for option in options}:
            selected = easee.ASSIGNMENT_NONE
        return self.async_show_form(step_id="init", errors=errors, data_schema=vol.Schema({
            vol.Required("assignment", default=selected): SelectSelector(
                SelectSelectorConfig(options=options)),
        }))
