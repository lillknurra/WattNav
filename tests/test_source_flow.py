"""Exercise the actual options-flow routing with offline HA/selector doubles."""
import importlib
import json
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import patch, Mock

ROOT = Path(__file__).resolve().parents[1] / "custom_components/wattnav"


class FlowBase:
    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__()

    async def async_set_unique_id(self, value):
        self.unique_id = value

    def _abort_if_unique_id_configured(self):
        pass

    def _require_step(self, step_id):
        # Mirror HA's dispatch contract; previously this double accepted
        # a menu step without a handler and missed the runtime failure.
        if not callable(getattr(self, f"async_step_{step_id}", None)):
            raise ValueError(f"Handler doesn't support step {step_id}")

    def async_show_menu(self, **kwargs):
        self._require_step(kwargs["step_id"])
        for step in kwargs["menu_options"]:
            self._require_step(step)
        return {"type": "menu", **kwargs}

    def async_show_form(self, **kwargs):
        self._require_step(kwargs["step_id"])
        return {"type": "form", **kwargs}

    async def dispatch(self, result, input_data):
        step = result["step_id"]
        self._require_step(step)
        if result["type"] == "menu":
            step = input_data["next_step_id"]
            if step not in result["menu_options"]:
                raise ValueError("Invalid menu choice")
            input_data = None
        return await getattr(self, f"async_step_{step}")(input_data)

    def async_create_entry(self, **kwargs):
        return {"type": "create_entry", **kwargs}

    def async_abort(self, **kwargs):
        return {"type": "abort", **kwargs}

    def add_suggested_values_to_schema(self, schema, suggested):
        self.suggested = suggested
        return schema


def load_flow():
    package = types.ModuleType("offline_wattnav_source_flow")
    package.__path__ = [str(ROOT)]
    energy_package = types.ModuleType(package.__name__ + ".energy")
    energy_package.__path__ = [str(ROOT / "energy")]
    assignment_store = types.ModuleType(package.__name__ + ".energy.assignment_store")

    class AssignmentStore:
        """Use legacy synthetic entry options as the migrated store fallback."""
        def __init__(self, hass):
            self.hass = hass

        async def async_load(self):
            return None

        def assignment(self, charger_id):
            entries = self.hass.config_entries.async_entries("wattnav")
            charger = next(entry for entry in entries if entry.entry_id == charger_id)
            return types.SimpleNamespace(
                vehicle_id=charger.options.get("assignment", "unassigned"), generation=0)

        def snapshot(self):
            entries = self.hass.config_entries.async_entries("wattnav")
            return {entry.entry_id: types.SimpleNamespace(
                vehicle_id=entry.options.get("assignment", "unassigned"), generation=0)
                for entry in entries if entry.data.get("provider") == "easee"}

        async def async_assign(self, charger_id, selection):
            entries = self.hass.config_entries.async_entries("wattnav")
            charger = next(entry for entry in entries if entry.entry_id == charger_id)
            charger.options["assignment"] = selection
            return frozenset({charger_id})

    assignment_store.get_assignment_store = AssignmentStore
    selector = types.SimpleNamespace(**{key: dict for key in (
        "SelectOptionDict", "SelectSelectorConfig", "TextSelectorConfig", "EntitySelectorConfig", "NumberSelectorConfig")},
        SelectSelector=lambda x: x, TextSelector=lambda x=None: x,
        EntitySelector=lambda x: x, DateTimeSelector=lambda: "datetime", NumberSelector=lambda x: x,
        ActionSelector=lambda x=None: x, BooleanSelector=lambda x=None: x,
        SelectSelectorMode=types.SimpleNamespace(DROPDOWN="dropdown", LIST="list"),
        NumberSelectorMode=types.SimpleNamespace(BOX="box"),
        TextSelectorType=types.SimpleNamespace(PASSWORD="password"))
    modules = {
        package.__name__: package,
        energy_package.__name__: energy_package,
        assignment_store.__name__: assignment_store,
        "homeassistant": types.ModuleType("homeassistant"),
        "homeassistant.config_entries": types.SimpleNamespace(
            ConfigFlow=FlowBase, ConfigFlowResult=dict, OptionsFlowWithReload=FlowBase),
        "homeassistant.core": types.SimpleNamespace(callback=lambda x: x),
        "homeassistant.helpers": types.SimpleNamespace(
            entity_registry=Mock(), device_registry=Mock()),
        "homeassistant.helpers.event": types.SimpleNamespace(
            async_track_point_in_utc_time=Mock(return_value=lambda: None)),
        "homeassistant.helpers.selector": selector,
        "voluptuous": types.SimpleNamespace(Required=lambda key, **kw: key,
                                             Optional=lambda key, **kw: key, Schema=lambda x: x,
                                             Coerce=lambda x: x, In=lambda x: x),
    }
    with patch.dict(sys.modules, modules):
        flow = importlib.import_module(package.__name__ + ".config_flow")
    # Later async-step calls perform lazy imports. Keep only the offline
    # package aliases alive so those imports do not need HA installed.
    sys.modules[package.__name__] = package
    sys.modules[energy_package.__name__] = energy_package
    sys.modules[assignment_store.__name__] = assignment_store
    return flow


class SourceFlowTests(unittest.IsolatedAsyncioTestCase):
    async def test_source_menus_and_same_device_edit(self):
        module = load_flow()
        for provider, old, updated in (
            ("easee", {"status": "sensor.status", "power_kw": "sensor.power"},
             {"status": "sensor.status", "power_kw": "sensor.power", "pilot": "sensor.pilot"}),
            ("stellantis", {"soc": "sensor.soc"}, {"soc": "sensor.soc", "range_km": "sensor.range"}),
            ("equalizer", {"import_kw": "sensor.import", "export_kw": "sensor.export"},
             {"import_kw": "sensor.import", "export_kw": "sensor.export", "current": "sensor.current"}),
        ):
            with self.subTest(provider=provider):
                flow = module.WattNavOptionsFlow()
                flow.config_entry = types.SimpleNamespace(
                    data={"provider": provider, "source_device": "original", "sources": old},
                    options={"assignment": "guest"})
                flow.hass = Mock()
                init = await flow.async_step_init()
                if provider == "easee":
                    self.assertEqual(init["menu_options"], [
                        "assignment", "easee_sources", "easee_control_actions"])
                step = getattr(flow, f"async_step_{provider}_sources")
                form = await step()
                self.assertEqual(form["step_id"], f"{provider}_sources")
                self.assertEqual(flow.suggested, old)
                with patch.object(module, "validate_ha_sources", return_value="original"):
                    result = await step(updated)
                self.assertEqual(result["data"], {"assignment": "guest", "sources": updated})
                flow.config_entry.options = result["data"]
                with patch.object(module, "validate_ha_sources", return_value="other"):
                    invalid = await step(updated)
                self.assertEqual(invalid["errors"]["base"], f"invalid_{provider}_sources")
                self.assertEqual(flow.config_entry.options["sources"], updated)
                with patch.object(module, "validate_ha_sources", return_value="original"):
                    removed = await step(old)
                self.assertEqual(removed["data"]["sources"], old)
                self.assertEqual(removed["data"]["assignment"], "guest")

    async def test_resource_source_options_can_be_rebound_across_devices(self):
        module = load_flow()
        flow = module.WattNavOptionsFlow()
        flow.config_entry = types.SimpleNamespace(
            data={"provider": "solar", "source_device": "original-device",
                  "sources": {"pv_power": "sensor.pv"}}, options={"other": True})
        flow.hass = Mock()
        updated = {"pv_power": "sensor.pv", "pv_measured_at": "sensor.clock"}
        with patch.object(module, "validate_ha_sources", return_value="clock-device"):
            result = await flow.async_step_solar_sources(updated)
        self.assertEqual(result["data"], {"other": True, "sources": updated})

    async def test_easee_action_configuration_accepts_only_validated_pair(self):
        module = load_flow()
        flow = module.WattNavOptionsFlow()
        flow.config_entry = types.SimpleNamespace(
            data={"provider": "easee", "source_device": "charger-device"},
            options={"assignment": "guest"})
        flow.hass = Mock()
        actions = {"start": [{"action": "easee.start_charging"}],
                   "stop": [{"action": "easee.stop_charging"}]}
        hass = types.ModuleType("homeassistant")
        helpers = types.ModuleType("homeassistant.helpers")
        helpers.entity_registry = Mock()
        event = types.ModuleType("homeassistant.helpers.event")
        event.async_track_point_in_utc_time = Mock(return_value=lambda: None)
        with patch.dict(sys.modules, {"homeassistant": hass, "homeassistant.helpers": helpers,
                                      "homeassistant.helpers.event": event}):
            control_module = importlib.import_module(
                "offline_wattnav_source_flow.energy.easee_control")
            with patch.object(control_module, "validate_direct_action") as validate:
                form = await flow.async_step_easee_control_actions()
                self.assertEqual(form["step_id"], "easee_control_actions")
                saved = await flow.async_step_easee_control_actions(actions)
                self.assertEqual(saved["data"], {"assignment": "guest", "control_actions": actions})
                self.assertEqual(validate.call_count, 2)
                validate.reset_mock(side_effect=True)
                validate.side_effect = ValueError("different charger device")
                rejected = await flow.async_step_easee_control_actions(actions)
                self.assertEqual(rejected["errors"]["base"], "invalid_easee_control_action")

    async def test_automatic_control_is_disabled_by_default_and_can_be_disabled(self):
        module = load_flow()
        flow = module.WattNavOptionsFlow()
        flow.config_entry = types.SimpleNamespace(
            data={"provider": "ev_advisory"}, options={"goals": {"charger": {"private": True}}})
        flow.hass = types.SimpleNamespace(config_entries=types.SimpleNamespace(
            async_entries=lambda _: [types.SimpleNamespace(data={"provider": "easee"})]))
        form = await flow.async_step_planner_control()
        self.assertFalse(form["data_schema"]["easee_control_enabled"])
        saved = await flow.async_step_planner_control({"easee_control_enabled": True})
        self.assertTrue(saved["data"]["easee_control_enabled"])
        flow.config_entry.options = saved["data"]
        saved = await flow.async_step_planner_control({"easee_control_enabled": False})
        self.assertFalse(saved["data"]["easee_control_enabled"])
        self.assertEqual(saved["data"]["goals"], {"charger": {"private": True}})

    async def test_wrong_provider_and_vw_options_abort(self):
        module = load_flow()
        flow = module.WattNavOptionsFlow()
        flow.config_entry = types.SimpleNamespace(data={"provider": "volkswagen"})
        self.assertEqual((await flow.async_step_init())["reason"], "options_not_supported")
        self.assertEqual((await flow.async_step_easee_sources())["reason"], "options_not_supported")


class PlannerFlowTests(unittest.IsolatedAsyncioTestCase):
    async def test_planner_is_created_once_and_resource_categories_are_dropdowns(self):
        module = load_flow()
        entries = []
        flow = module.WattNavConfigFlow()
        flow.hass = types.SimpleNamespace(config=types.SimpleNamespace(time_zone="Europe/Stockholm", language="sv-SE"),
            config_entries=types.SimpleNamespace(async_entries=lambda _: entries), services=types.SimpleNamespace(has_service=lambda *_: False))
        created = await flow.async_step_user()
        self.assertEqual(flow.unique_id, "ev_advisory")
        self.assertEqual(created["data"], {"provider": "ev_advisory", "settings": {}})
        entries.append(types.SimpleNamespace(data=created["data"], entry_id="planner"))

        add = module.WattNavConfigFlow()
        add.hass = flow.hass
        form = await add.async_step_user()
        self.assertEqual(form["step_id"], "user")
        self.assertEqual(set(form["data_schema"]), {
            "vehicles", "chargers", "solar", "battery", "household_load"})
        self.assertTrue(all(schema["mode"] == "dropdown"
                            for schema in form["data_schema"].values()))
        self.assertEqual(form["data_schema"]["solar"]["options"][0]["label"],
                         "Lägg till solproduktion")
        solar = await add.async_step_user({"solar": "solar"})
        self.assertEqual(solar["step_id"], "solar")
        self.assertEqual(set(solar["data_schema"]), {
            "nickname", "pv_power", "pv_measured_at"})
        bad = await add.async_step_user({"solar": "solar", "battery": "battery"})
        self.assertEqual(bad["errors"]["base"], "select_one_category")

    async def test_planner_settings_and_control_visibility(self):
        module = load_flow()
        data = {"price_source": "sensor.synthetic", "price_area": "XX1",
                "price_format": "explicit", "site_kw": 4}
        entry = types.SimpleNamespace(data={"provider": "ev_advisory", "settings": {}},
                                      options={"goals": {"charger": {"private": True}}})
        easee = types.SimpleNamespace(data={"provider": "easee"})
        entries = [entry]
        flow = module.WattNavConfigFlow()
        flow.hass = types.SimpleNamespace(config=types.SimpleNamespace(time_zone="Europe/Stockholm", language="sv-SE"),
            config_entries=types.SimpleNamespace(async_entries=lambda _: entries), services=types.SimpleNamespace(has_service=lambda *_: False))
        menu = module.WattNavOptionsFlow()
        menu.config_entry = entry
        menu.hass = flow.hass
        self.assertEqual((await menu.async_step_init())["menu_options"], ["planner_settings"])
        entries.append(easee)
        self.assertEqual((await menu.async_step_init())["menu_options"], ["planner_settings", "planner_control"])

        settings = module.planner_settings(flow.hass, data)
        self.assertEqual(settings["site_kw"], 4)
        self.assertEqual(settings["horizon_hours"], 48)
        menu.config_entry = types.SimpleNamespace(data={"provider": "ev_advisory", "settings": settings},
            options={"goals": {"charger": {"private": True}}})
        option = module.WattNavOptionsFlow()
        option.hass = flow.hass
        option.config_entry = menu.config_entry
        menu = await option.async_step_init()
        self.assertEqual(menu["menu_options"], ["planner_settings", "planner_control"])
        self.assertEqual(await option.async_step_planner_menu(), menu)
        form = await option.dispatch(menu, {"next_step_id": "planner_settings"})
        self.assertEqual(form["step_id"], "planner_settings")
        edit = await option.dispatch(form, {**data, "site_kw": 5})
        self.assertEqual(edit["data"]["settings"]["site_kw"], 5)
        self.assertEqual(edit["data"]["goals"], option.config_entry.options["goals"])
        self.assertEqual(option.config_entry.data["settings"]["site_kw"], 4)
        self.assertEqual(edit["data"]["settings"]["horizon_hours"], 48)
        bad = await option.async_step_planner_settings({**data, "site_kw": 0})
        self.assertEqual(bad["errors"]["base"], "invalid_planner_settings")

    async def test_guest_goal_confirm_remove_and_assignment_guard(self):
        from datetime import datetime, timedelta, timezone
        from test_ev_advisory import charger, guest_input
        module = load_flow()
        now = datetime.now(timezone.utc)
        c = charger("A", seen=now)
        option = module.WattNavOptionsFlow()
        option.config_entry = types.SimpleNamespace(data={"provider":"ev_advisory"}, options={})
        option.hass = types.SimpleNamespace(config_entries=types.SimpleNamespace(async_entries=lambda _: [c]), config=types.SimpleNamespace(time_zone="Europe/Stockholm"))
        select = await option.async_step_planner_select()
        form = await option.dispatch(select, {"charger": "A"})
        self.assertEqual(form["step_id"], "planner_guest")
        data = guest_input(departure=(now + timedelta(hours=2)).isoformat())
        invalid = await option.async_step_planner_guest({**data, "confirm":False})
        self.assertEqual(invalid["errors"]["base"], "invalid_planner_goal")
        saved = await option.dispatch(form, data)
        self.assertEqual(saved["data"]["goals"]["A"]["assignment"], "guest")
        option.config_entry.options = saved["data"]
        remove = await option.async_step_planner_remove()
        result = await option.dispatch(remove, {"charger": "A"})
        self.assertEqual(result["data"]["goals"], {})
        c.options["assignment"] = "unassigned"
        self.assertEqual((await option.async_step_planner_guest(data))["reason"], "invalid_planner_charger")

    async def test_known_profile_saved_without_reusing_manual_confirmation(self):
        from datetime import datetime, timedelta, timezone
        from test_ev_advisory import charger, known_input, vehicle
        module = load_flow()
        now = datetime.now(timezone.utc)
        c = charger("A", "V", seen=now)
        v = vehicle("V", "ha_observation", None)
        option = module.WattNavOptionsFlow()
        option.config_entry = types.SimpleNamespace(data={"provider":"ev_advisory"}, options={})
        option.hass = types.SimpleNamespace(config_entries=types.SimpleNamespace(async_entries=lambda _: [c,v]), config=types.SimpleNamespace(time_zone="Europe/Stockholm"))
        select = await option.async_step_planner_select()
        form = await option.dispatch(select, {"charger": "A"})
        self.assertEqual(form["step_id"], "planner_known")
        data = known_input(departure=(now + timedelta(hours=2)).isoformat(), manual_soc=50)
        rejected = await option.async_step_planner_known({**data, "target_pct": 90})
        self.assertEqual(rejected["errors"]["base"], "planner_charge_limit")
        saved = await option.dispatch(form, data)
        self.assertEqual(saved["data"]["profiles"]["V"]["capacity_kwh"], 40)
        option.config_entry.options = saved["data"]
        await option.async_step_planner_select({"charger":"A"})
        self.assertEqual(option.suggested["capacity_kwh"], 40)
        self.assertNotIn("manual_soc", option.suggested)
        self.assertNotIn("confirm", option.suggested)

    async def test_native_nordpool_discovery_and_settings(self):
        module = load_flow()
        data = {"price_area":"SE4","price_format":"nordpool","site_kw":11,"horizon_hours":"48"}
        flow = module.WattNavConfigFlow()
        flow.hass = types.SimpleNamespace(config=types.SimpleNamespace(time_zone="Europe/Stockholm"))
        with patch.object(module, "configured_areas", return_value=("SE4",)), patch.object(
                module, "eligible_entries", return_value=(types.SimpleNamespace(entry_id="synthetic-entry"),)):
            result = module.planner_settings(flow.hass, data)
            self.assertEqual(result["price_source"], "synthetic-entry")
            self.assertEqual(result["horizon_hours"], 48)
            opt = module.WattNavOptionsFlow()
            opt.hass = flow.hass
            old = {"price_area":"SE4","price_format":"explicit","price_source":"sensor.synthetic",
                   "market_zone":"Europe/Stockholm","site_kw":7,"horizon_hours":24}
            opt.config_entry = types.SimpleNamespace(data={"provider":"ev_advisory","settings":old},
                options={"profiles":{"synthetic-car":{"target_pct":75}},"goals":{}})
            edited = await opt.async_step_planner_settings(data)
            self.assertEqual(edited["data"]["profiles"], opt.config_entry.options["profiles"])
            self.assertEqual(edited["data"]["settings"]["price_source"], "synthetic-entry")
            self.assertEqual(opt.config_entry.data["settings"], old)
        with patch.object(module, "configured_areas", return_value=("SE4",)), patch.object(
                module, "eligible_entries", return_value=()):
            with self.assertRaises(ValueError):
                module.planner_settings(flow.hass, data)

    async def test_planner_selector_fallbacks_match_translations(self):
        module = load_flow()
        for language, expected in (("sv-SE", "sv"), ("en", "en"), ("de", "en")):
            hass = types.SimpleNamespace(config=types.SimpleNamespace(language=language))
            translations = json.loads((ROOT / "translations" / f"{expected}.json").read_text())
            for key in ("planner_price_format", "planner_guest_mode"):
                selector = module.planner_selector(hass, key)
                self.assertEqual(selector["translation_key"], key)
                self.assertEqual({o["value"]: o["label"] for o in selector["options"]},
                                 translations["selector"][key]["options"])

    async def test_planner_menu_rejects_nonplanner_entry(self):
        module = load_flow()
        option = module.WattNavOptionsFlow()
        option.config_entry = types.SimpleNamespace(data={"provider": "easee"})
        self.assertEqual((await option.async_step_planner_menu())["reason"], "options_not_supported")
