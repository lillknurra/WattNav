"""Exercise the actual options-flow routing with offline HA/selector doubles."""
import importlib
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import patch, Mock

ROOT = Path(__file__).resolve().parents[1] / "custom_components/wattnav"


class FlowBase:
    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__()

    def async_show_menu(self, **kwargs):
        return {"type": "menu", **kwargs}

    def async_show_form(self, **kwargs):
        return {"type": "form", **kwargs}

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
    selector = types.SimpleNamespace(**{key: dict for key in (
        "SelectOptionDict", "SelectSelectorConfig", "TextSelectorConfig", "EntitySelectorConfig")},
        SelectSelector=lambda x: x, TextSelector=lambda x=None: x,
        EntitySelector=lambda x: x, TextSelectorType=types.SimpleNamespace(PASSWORD="password"))
    modules = {
        package.__name__: package,
        "homeassistant": types.ModuleType("homeassistant"),
        "homeassistant.config_entries": types.SimpleNamespace(
            ConfigFlow=FlowBase, ConfigFlowResult=dict, OptionsFlowWithReload=FlowBase),
        "homeassistant.core": types.SimpleNamespace(callback=lambda x: x),
        "homeassistant.helpers": types.SimpleNamespace(
            entity_registry=Mock(), device_registry=Mock()),
        "homeassistant.helpers.selector": selector,
        "voluptuous": types.SimpleNamespace(Required=lambda key, **kw: key,
                                             Optional=lambda key, **kw: key, Schema=lambda x: x),
    }
    with patch.dict(sys.modules, modules):
        return importlib.import_module(package.__name__ + ".config_flow")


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
                    self.assertEqual(init["menu_options"], ["assignment", "easee_sources"])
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

    async def test_wrong_provider_and_vw_options_abort(self):
        module = load_flow()
        flow = module.WattNavOptionsFlow()
        flow.config_entry = types.SimpleNamespace(data={"provider": "volkswagen"})
        self.assertEqual((await flow.async_step_init())["reason"], "options_not_supported")
        self.assertEqual((await flow.async_step_easee_sources())["reason"], "options_not_supported")
