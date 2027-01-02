"""Volkswagen onboarding with explicit, guided portal request setup."""
from __future__ import annotations

import asyncio
import re
import aiohttp
import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult, OptionsFlowWithReload
from homeassistant.helpers.selector import (
    SelectOptionDict, SelectSelector, SelectSelectorConfig, SelectSelectorMode,
    TextSelector, TextSelectorConfig, TextSelectorType,
    EntitySelector, EntitySelectorConfig, DateTimeSelector, NumberSelector, NumberSelectorConfig, NumberSelectorMode,
    ActionSelector, BooleanSelector,
)

from homeassistant.core import callback
from homeassistant.helpers import device_registry as dr, entity_registry as er

from .const import DOMAIN, PORTAL
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from .energy.ev_inputs import (validate_settings, charger_entries, validate_goal,
                               MAX_GOALS, ChargeLimitError, iso_time,
                               local_departure, vehicle_profile)
from .energy.nordpool import configured_areas, eligible_entries
from .providers.easee import model as easee
from .providers.equalizer import model as equalizer
from .providers.sources import effective_sources, updated_source_options
from .providers.stellantis.model import SOURCE_DOMAINS, SOURCE_PLATFORM, validate_sources
from .energy.resource import RESOURCE_SOURCES, validate_resource_sources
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


DEFAULT_NAMES = {"easee": "Easee", "stellantis": "Peugeot", "equalizer": "Easee Equalizer"}
RESOURCE_NAMES = {
    "solar": ("Solar production", "Solproduktion"),
    "battery": ("Battery", "Batteri"),
    "household_load": ("Household load", "Hushållslast"),
}
RESOURCE_CATEGORIES = {
    "vehicles": ("volkswagen", "stellantis"),
    "chargers": ("easee", "equalizer"),
    "solar": ("solar",),
    "battery": ("battery",),
    "household_load": ("household_load",),
}
RESOURCE_CATEGORY_LABELS = {
    "vehicles": (
        ("Volkswagen", "Volkswagen"),
        ("Peugeot / Stellantis (HA)", "Peugeot / Stellantis (HA)"),
    ),
    "chargers": (
        ("Easee (HA)", "Easee (HA)"),
        ("Easee Equalizer / Lastvakt (HA)", "Easee Equalizer / Lastvakt (HA)"),
    ),
    "solar": (("Add solar production", "Lägg till solproduktion"),),
    "battery": (("Add battery", "Lägg till batteri"),),
    "household_load": (("Add household load", "Lägg till hushållslast"),),
}


def source_spec(provider):
    if provider == "stellantis":
        return SOURCE_DOMAINS, {"soc"}, SOURCE_PLATFORM
    if provider in RESOURCE_SOURCES:
        return ({key: "sensor" for key in RESOURCE_SOURCES[provider]},
                {key for key, (_, required) in RESOURCE_SOURCES[provider].items() if required},
                None)
    model = easee if provider == "easee" else equalizer
    return {key: domain for key, (domain, _) in model.SOURCE_KEYS.items()}, model.REQUIRED, model.SOURCE_PLATFORM


def resource_default_name(hass, provider):
    language = getattr(hass.config, "language", "en")
    locale_index = int(isinstance(language, str) and language.lower().split("-")[0] == "sv")
    return RESOURCE_NAMES[provider][locale_index]


def selected_sources(provider, user_input):
    domains, _, _ = source_spec(provider)
    return {key: user_input[key] for key in domains if user_input.get(key)}


def source_schema(provider, nickname=False):
    domains, required, platform = source_spec(provider)
    fields = {vol.Optional("nickname"): str} if nickname else {}
    for key, domain in domains.items():
        field = vol.Required(key) if key in required else vol.Optional(key)
        fields[field] = EntitySelector(EntitySelectorConfig(
            domain=domain, **({"integration": platform} if platform else {})))
    return vol.Schema(fields)


def resource_category_schema(hass):
    """Return separate dropdowns for each resource family."""
    def select(options):
        return SelectSelector(SelectSelectorConfig(options=options, mode=SelectSelectorMode.DROPDOWN))

    language = getattr(hass.config, "language", "en")
    locale_index = int(isinstance(language, str) and language.lower().split("-")[0] == "sv")
    def options(category, values):
        return [
            SelectOptionDict(value=value,
                             label=RESOURCE_CATEGORY_LABELS[category][index][locale_index])
            for index, value in enumerate(values)
        ]

    return vol.Schema({
        vol.Optional("vehicles"): select(options("vehicles", RESOURCE_CATEGORIES["vehicles"])),
        vol.Optional("chargers"): select(options("chargers", RESOURCE_CATEGORIES["chargers"])),
        vol.Optional("solar"): select(options("solar", RESOURCE_CATEGORIES["solar"])),
        vol.Optional("battery"): select(options("battery", RESOURCE_CATEGORIES["battery"])),
        vol.Optional("household_load"): select(
            options("household_load", RESOURCE_CATEGORIES["household_load"])),
    })


def validate_ha_sources(hass, provider, sources):
    lookup = er.async_get(hass).async_get
    if provider == "stellantis":
        return validate_sources(sources, lookup)
    if provider == "equalizer":
        return equalizer.validate_sources(sources, lookup, dr.async_get(hass).async_get)
    if provider in RESOURCE_SOURCES:
        return validate_resource_sources(provider, sources, lookup)
    return easee.validate_sources(sources, lookup)


class WattNavConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def __init__(self):
        self._data = {}
        self._vehicles = {}
        self._vin = None
        self._detected = False

    async def async_step_user(self, user_input=None) -> ConfigFlowResult:
        entries = self.hass.config_entries.async_entries(DOMAIN)
        if not any(entry.data.get("provider") == "ev_advisory" for entry in entries):
            # The planner is WattNav's singleton root. It is created on the
            # first integration setup; source devices are added in later flows.
            await self.async_set_unique_id("ev_advisory")
            self._abort_if_unique_id_configured()
            return self.async_create_entry(title="WattNav EV planning", data={
                "provider": "ev_advisory", "settings": {}})
        if user_input is not None:
            selected = [provider for category, providers in RESOURCE_CATEGORIES.items()
                        if user_input.get(category) for provider in providers
                        if user_input.get(category) == provider]
            if len(selected) == 1:
                return await getattr(self, f"async_step_{selected[0]}")()
            if len(selected) > 1:
                return await self._source_category_form("select_one_category")
            return await self._source_category_form("select_one_category")
        return self.async_show_form(step_id="user", data_schema=resource_category_schema(self.hass))

    async def _source_category_form(self, error=None):
        return self.async_show_form(step_id="user", data_schema=resource_category_schema(self.hass),
                                    errors={"base": error} if error else {})

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return WattNavOptionsFlow()

    async def async_step_easee(self, user_input=None):
        return await self._ha_source_step("easee", user_input)

    async def async_step_equalizer(self, user_input=None):
        return await self._ha_source_step("equalizer", user_input)

    async def async_step_stellantis(self, user_input=None):
        return await self._ha_source_step("stellantis", user_input)

    async def async_step_solar(self, user_input=None):
        return await self._ha_source_step("solar", user_input)

    async def async_step_battery(self, user_input=None):
        return await self._ha_source_step("battery", user_input)

    async def async_step_household_load(self, user_input=None):
        return await self._ha_source_step("household_load", user_input)

    async def _ha_source_step(self, provider, user_input):
        errors = {}
        if user_input is not None:
            sources = selected_sources(provider, user_input)
            try:
                device_id = validate_ha_sources(self.hass, provider, sources)
            except ValueError:
                errors["base"] = f"invalid_{provider}_sources"
            else:
                await self.async_set_unique_id(f"{provider}_{device_id}")
                self._abort_if_unique_id_configured()
                nickname = user_input.get("nickname", "").strip()[:100]
                if not nickname:
                    nickname = (resource_default_name(self.hass, provider)
                                if provider in RESOURCE_NAMES else
                                DEFAULT_NAMES.get(provider, provider.replace("_", " ").title()))
                return self.async_create_entry(title=nickname, data={
                    "provider": provider, "source_device": device_id,
                    "nickname": nickname, "sources": sources,
                })
        return self.async_show_form(step_id=provider, data_schema=source_schema(provider, nickname=True),
                                    errors=errors)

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


def planner_settings(hass, user_input, existing=None):
    data = dict(user_input)
    data.setdefault("horizon_hours", (existing or {}).get("horizon_hours", 48))
    if data.get("price_format") == "nordpool":
        entries = eligible_entries(hass, str(data.get("price_area", "")).strip().upper())
        if len(entries) != 1:
            raise ValueError("Select an area of exactly one active Nord Pool entry")
        data["price_source"] = entries[0].entry_id
    return validate_settings(data, hass.config.time_zone)


def number(minimum, maximum, step=1, unit=None):
    config = {"min": minimum, "max": maximum, "step": step, "mode": NumberSelectorMode.BOX}
    if unit:
        config["unit_of_measurement"] = unit
    return NumberSelector(NumberSelectorConfig(**config))


# Explicit human-readable fallback labels are kept in sync with the shipped
# selector translations. HA still uses translation_key for the frontend locale.
# This avoids showing raw option tokens while a freshly updated frontend loads.
PLANNER_LABELS = {
    "planner_price_format": {
        "nordpool": ("Nord Pool (official HA integration)", "Nord Pool (officiell HA-integration)"),
        "explicit": ("WattNav price attributes (SEK/kWh)", "WattNav-prisattribut (SEK/kWh)"),
        "raw_spot": ("Raw spot prices excl. VAT", "Råa spotpriser exkl. moms"),
    },
    "planner_guest_mode": {
        "energy": ("Energy (kWh)", "Energi (kWh)"),
        "duration": ("Duration at selected power (h)", "Tid vid vald effekt (h)"),
    },
}


def planner_selector(hass, key):
    language = getattr(hass.config, "language", "en")
    index = int(isinstance(language, str) and language.lower().split("-")[0] == "sv")
    return SelectSelector(SelectSelectorConfig(
        options=[SelectOptionDict(value=value, label=labels[index])
                 for value, labels in PLANNER_LABELS[key].items()],
        translation_key=key))


def planner_schema(hass):
    areas = configured_areas(hass)
    return vol.Schema({
        vol.Required("price_format", default="nordpool" if areas else "explicit"): planner_selector(hass, "planner_price_format"),
        vol.Required("price_area", **({"default": areas[0]} if len(areas) == 1 else {})): TextSelector(),
        vol.Optional("price_source"): EntitySelector(EntitySelectorConfig(domain="sensor")),
        vol.Required("site_kw", default=11): number(.1, 100, .1, "kW"),
    })


def goal_schema(hass, known):
    fields = {
        vol.Required("max_kw", default=11): number(.1, 100, .1, "kW"),
        vol.Optional("departure"): DateTimeSelector(),
        vol.Required("required", default=False): bool,
        vol.Required("confirm", default=False): bool,
    }
    if known:
        fields.update({
            vol.Required("capacity_kwh"): number(1, 250, .1, "kWh"),
            vol.Required("efficiency_pct", default=90): number(50, 100, 1, "%"),
            vol.Required("target_pct", default=80): number(0, 100, 1, "%"),
            vol.Optional("manual_soc"): number(0, 100, 1, "%"),
        })
    else:
        fields.update({
            vol.Required("guest_mode"): planner_selector(hass, "planner_guest_mode"),
            vol.Required("guest_amount"): number(.1, 250, .1),
        })
    return vol.Schema(fields)


class WattNavOptionsFlow(OptionsFlowWithReload):
    """Modify local source mappings and association; reload only this entry."""

    async def async_step_init(self, user_input=None):
        provider = self.config_entry.data.get("provider")
        if provider == "ev_advisory":
            return await self.async_step_planner_menu(user_input)
        if provider == "easee":
            return self.async_show_menu(step_id="init", menu_options=[
                "assignment", "easee_sources", "easee_control_actions"])
        if provider in ("stellantis", "equalizer", *RESOURCE_SOURCES):
            return await self._source_step(provider, None)
        return self.async_abort(reason="options_not_supported")

    async def async_step_planner_menu(self, user_input=None):
        """HA dispatches a menu using its returned step_id; keep a real handler."""
        if self.config_entry.data.get("provider") != "ev_advisory":
            return self.async_abort(reason="options_not_supported")
        menu_options = ["planner_settings"]
        if any(entry.data.get("provider") == "easee" for entry in self._planner_entries()):
            menu_options.append("planner_control")
        return self.async_show_menu(step_id="planner_menu", menu_options=menu_options)

    async def async_step_planner_control(self, user_input=None):
        """Explicit global opt-in/disable for automatic Easee commands."""
        if self.config_entry.data.get("provider") != "ev_advisory":
            return self.async_abort(reason="options_not_supported")
        if not any(entry.data.get("provider") == "easee" for entry in self._planner_entries()):
            return self.async_abort(reason="no_planner_chargers")
        if user_input is not None:
            return self.async_create_entry(title="", data={
                **self.config_entry.options,
                "easee_control_enabled": user_input.get("easee_control_enabled") is True,
            })
        return self.async_show_form(step_id="planner_control", data_schema=vol.Schema({
            vol.Required("easee_control_enabled", default=(
                self.config_entry.options.get("easee_control_enabled", False) is True
            )): BooleanSelector(),
        }))

    def _planner_entries(self):
        return self.hass.config_entries.async_entries(DOMAIN)

    async def async_step_planner_settings(self, user_input=None):
        if self.config_entry.data.get("provider") != "ev_advisory":
            return self.async_abort(reason="options_not_supported")
        errors = {}
        if user_input is not None:
            try:
                settings = planner_settings(self.hass, user_input,
                    self.config_entry.options.get("settings", self.config_entry.data.get("settings", {})))
            except (ValueError, KeyError, TypeError):
                errors["base"] = "invalid_planner_settings"
            else:
                return self.async_create_entry(title="", data={**self.config_entry.options,
                    "settings": settings})
        current = self.config_entry.options.get("settings", self.config_entry.data.get("settings", {}))
        return self.async_show_form(step_id="planner_settings", errors=errors,
            data_schema=self.add_suggested_values_to_schema(planner_schema(self.hass), {
                **{k: v for k, v in current.items()
                   if not (k == "price_source" and current.get("price_format") == "nordpool")}
            }))

    async def async_step_planner_select(self, user_input=None):
        if self.config_entry.data.get("provider") != "ev_advisory":
            return self.async_abort(reason="options_not_supported")
        entries = self._planner_entries()
        chargers = charger_entries(entries)
        errors = {}
        if user_input is not None:
            charger_id = user_input.get("charger")
            charger = chargers.get(charger_id)
            goals = self.config_entry.options.get("goals", {})
            if charger is not None and (charger_id in goals or len(goals) < MAX_GOALS):
                from .energy.assignment_store import get_assignment_store
                assignments = get_assignment_store(self.hass)
                await assignments.async_load()
                current_assignment = assignments.assignment(charger_id)
                status, _ = easee.assignment_state(entries, charger,
                    current_assignment.vehicle_id, assignments.snapshot())
                if status in {"known", "guest"}:
                    self._planner_charger = charger_id
                    self._planner_assignment = current_assignment.vehicle_id
                    self._planner_assignment_generation = current_assignment.generation
                    return await self._planner_goal(status == "known", None)
            errors["base"] = "invalid_planner_charger"
        if not chargers:
            return self.async_abort(reason="no_planner_chargers")
        return self.async_show_form(step_id="planner_select", errors=errors, data_schema=vol.Schema({
            vol.Required("charger"): SelectSelector(SelectSelectorConfig(options=[
                SelectOptionDict(value=k, label=c.title) for k, c in chargers.items()]))}))

    async def async_step_planner_known(self, user_input=None):
        return await self._planner_goal(True, user_input)

    async def async_step_planner_guest(self, user_input=None):
        return await self._planner_goal(False, user_input)

    async def _planner_goal(self, known, user_input):
        if self.config_entry.data.get("provider") != "ev_advisory":
            return self.async_abort(reason="options_not_supported")
        entries = self._planner_entries()
        charger_id = getattr(self, "_planner_charger", None)
        charger = charger_entries(entries).get(charger_id)
        if charger is None:
            return self.async_abort(reason="invalid_planner_charger")
        from .energy.assignment_store import get_assignment_store
        assignment_store = get_assignment_store(self.hass)
        await assignment_store.async_load()
        current_assignment = assignment_store.assignment(charger_id)
        assignments = assignment_store.snapshot()
        if (current_assignment.vehicle_id != getattr(self, "_planner_assignment", None)
                or current_assignment.generation != getattr(self, "_planner_assignment_generation", None)):
            return self.async_abort(reason="invalid_planner_charger")
        status, _ = easee.assignment_state(entries, charger, current_assignment.vehicle_id, assignments)
        if status != ("known" if known else "guest"):
            return self.async_abort(reason="invalid_planner_charger")
        goals = dict(self.config_entry.options.get("goals", {}))
        profiles = dict(self.config_entry.options.get("profiles", {}))
        errors = {}
        if user_input is not None:
            try:
                if charger_id not in goals and len(goals) >= MAX_GOALS:
                    raise ValueError("Too many goals")
                goal = validate_goal(user_input, charger, entries, datetime.now(timezone.utc), known,
                                     self.hass.config.time_zone,
                                     assignment=current_assignment.vehicle_id,
                                     assignment_generation=current_assignment.generation,
                                     assignments=assignments)
            except ChargeLimitError:
                errors["base"] = "planner_charge_limit"
            except (ValueError, TypeError, KeyError):
                errors["base"] = "invalid_planner_goal"
            else:
                goals[charger_id] = goal
                if known:
                    vehicle_id = goal["assignment"]
                    profiles[vehicle_id] = {
                        **profiles.get(vehicle_id, {}),
                        **vehicle_profile(goal, self.hass.config.time_zone),
                    }
                return self.async_create_entry(title="", data={**self.config_entry.options,
                    "goals": goals, "profiles": profiles})
        # Physical confirmation and manual SOC are never reused as defaults.
        previous = goals.get(charger_id, {})
        if previous.get("assignment") != self._planner_assignment:
            previous = {}
        suggested = {**(profiles.get(self._planner_assignment, {}) if known else {}), **previous}
        for key in ("confirmed_at", "manual_soc", "assignment", "confirm", "guest_amount"):
            suggested.pop(key, None)
        # Reuse a future deadline; otherwise suggest the saved local clock
        # for the next occurrence. This never creates a confirmed session.
        zone = ZoneInfo(self.hass.config.time_zone)
        now = datetime.now(timezone.utc)
        clock = suggested.pop("departure_clock", None)
        departure = suggested.pop("departure", None)
        if departure and iso_time(departure) > now:
            suggested["departure"] = iso_time(departure).astimezone(zone).strftime("%Y-%m-%d %H:%M:%S")
        elif clock:
            local_now = now.astimezone(zone)
            for offset in (0, 1):
                candidate = f"{(local_now.date() + timedelta(days=offset)).isoformat()} {clock}"
                try:
                    if local_departure(candidate, zone.key) > now:
                        suggested["departure"] = candidate
                        break
                except ValueError:
                    continue
        schema = self.add_suggested_values_to_schema(goal_schema(self.hass, known), suggested)
        return self.async_show_form(step_id="planner_known" if known else "planner_guest",
                                    errors=errors, data_schema=schema)

    async def async_step_planner_remove(self, user_input=None):
        if self.config_entry.data.get("provider") != "ev_advisory":
            return self.async_abort(reason="options_not_supported")
        goals = dict(self.config_entry.options.get("goals", {}))
        if not goals:
            return self.async_abort(reason="no_planner_goals")
        if user_input is not None and user_input.get("charger") in goals:
            goals.pop(user_input["charger"])
            return self.async_create_entry(title="", data={**self.config_entry.options, "goals": goals})
        chargers = charger_entries(self._planner_entries())
        return self.async_show_form(step_id="planner_remove", data_schema=vol.Schema({
            vol.Required("charger"): SelectSelector(SelectSelectorConfig(options=[
                SelectOptionDict(value=k, label=chargers[k].title if k in chargers else "Removed charger")
                for k in goals]))}))

    async def async_step_easee_sources(self, user_input=None):
        return await self._source_step("easee", user_input)

    async def async_step_easee_control_actions(self, user_input=None):
        """Select one start and one stop service action for this exact charger."""
        if self.config_entry.data.get("provider") != "easee":
            return self.async_abort(reason="options_not_supported")
        errors = {}
        if user_input is not None:
            try:
                from .energy.easee_control import validate_direct_action
                for key in ("start", "stop"):
                    validate_direct_action(self.hass, self.config_entry, user_input[key])
            except (ValueError, KeyError, TypeError):
                errors["base"] = "invalid_easee_control_action"
            else:
                return self.async_create_entry(title="", data={
                    **self.config_entry.options,
                    "control_actions": {key: user_input[key] for key in ("start", "stop")},
                })
        current = self.config_entry.options.get("control_actions", {})
        return self.async_show_form(step_id="easee_control_actions", errors=errors,
            data_schema=self.add_suggested_values_to_schema(vol.Schema({
                vol.Required("start"): ActionSelector(),
                vol.Required("stop"): ActionSelector(),
            }), current))

    async def async_step_stellantis_sources(self, user_input=None):
        return await self._source_step("stellantis", user_input)

    async def async_step_equalizer_sources(self, user_input=None):
        return await self._source_step("equalizer", user_input)

    async def async_step_solar_sources(self, user_input=None):
        return await self._source_step("solar", user_input)

    async def async_step_battery_sources(self, user_input=None):
        return await self._source_step("battery", user_input)

    async def async_step_household_load_sources(self, user_input=None):
        return await self._source_step("household_load", user_input)

    async def _source_step(self, provider, user_input):
        if self.config_entry.data.get("provider") != provider:
            return self.async_abort(reason="options_not_supported")
        errors = {}
        if user_input is not None:
            try:
                options = updated_source_options(
                    self.config_entry, selected_sources(provider, user_input),
                    lambda sources: validate_ha_sources(self.hass, provider, sources),
                    allow_source_device_change=provider in RESOURCE_SOURCES,
                )
            except ValueError:
                errors["base"] = f"invalid_{provider}_sources"
            else:
                return self.async_create_entry(title="", data=options)
        schema = self.add_suggested_values_to_schema(
            source_schema(provider), effective_sources(self.config_entry))
        return self.async_show_form(step_id=f"{provider}_sources", errors=errors, data_schema=schema)

    async def async_step_assignment(self, user_input=None):
        if self.config_entry.data.get("provider") != "easee":
            return self.async_abort(reason="options_not_supported")
        entries = self.hass.config_entries.async_entries(DOMAIN)
        errors = {}
        options = [SelectOptionDict(value=easee.ASSIGNMENT_GUEST, label="Guest / Okänd bil")]
        options.extend(SelectOptionDict(value=entry.entry_id, label=entry.title)
                       for entry in easee.vehicle_entries(entries).values())
        if user_input is not None:
            selection = user_input["assignment"]
            try:
                from .energy.assignment_store import get_assignment_store
                changed = await get_assignment_store(self.hass).async_assign(
                    self.config_entry.entry_id, selection)
            except ValueError:
                errors["base"] = "invalid_assignment"
            else:
                for entry in entries:
                    if entry.entry_id in changed and getattr(entry, "runtime_data", None):
                        await entry.runtime_data.async_request_refresh()
                return self.async_create_entry(title="", data=self.config_entry.options)
        from .energy.assignment_store import get_assignment_store
        store = get_assignment_store(self.hass)
        await store.async_load()
        selected = store.assignment(self.config_entry.entry_id).vehicle_id
        option_values = {option["value"] for option in options}
        assignment_field = (vol.Required("assignment", default=selected)
                            if selected in option_values else vol.Required("assignment"))
        return self.async_show_form(step_id="assignment", errors=errors, data_schema=vol.Schema({
            assignment_field: SelectSelector(
                SelectSelectorConfig(options=options)),
        }))
