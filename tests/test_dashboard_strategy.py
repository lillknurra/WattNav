"""Offline dashboard-strategy mapping and packaging regressions (HA mocked)."""
import importlib.util
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "custom_components/wattnav/dashboard.py"
FRONTEND_MODULE = ROOT / "custom_components/wattnav/frontend.py"


def load_dashboard_module():
    ws = types.SimpleNamespace(
        websocket_command=lambda schema: (lambda fn: fn),
        async_response=lambda fn: fn,
        async_register_command=Mock(),
    )
    modules = {
        "voluptuous": types.SimpleNamespace(Required=lambda *a, **k: a[0],
                                             Optional=lambda *a, **k: a[0],
                                             In=lambda x: x),
        "homeassistant": types.ModuleType("homeassistant"),
        "homeassistant.components": types.SimpleNamespace(websocket_api=ws),
        "homeassistant.helpers": types.SimpleNamespace(
            entity_registry=types.SimpleNamespace(async_get=lambda hass: hass.registry)
        ),
        "custom_components.wattnav.const": types.SimpleNamespace(DOMAIN="wattnav"),
    }
    package = types.ModuleType("custom_components.wattnav")
    package.__path__ = [str(MODULE.parent)]
    modules["custom_components"] = types.ModuleType("custom_components")
    modules["custom_components"].__path__ = [str(MODULE.parents[1])]
    modules["custom_components.wattnav"] = package
    spec = importlib.util.spec_from_file_location("custom_components.wattnav.dashboard", MODULE)
    module = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, modules):
        spec.loader.exec_module(module)
    return module


class Registry:
    def __init__(self, identities, disabled=()):
        self.identities = identities
        self.disabled = set(disabled)

    def async_get_entity_id(self, domain, platform, unique_id):
        return self.identities.get((domain, platform, unique_id))

    def async_get(self, entity_id):
        return types.SimpleNamespace(disabled_by="user" if entity_id in self.disabled else None)


def entry(provider, unique_id, entry_id, title, disabled_by=None):
    return types.SimpleNamespace(domain="wattnav", unique_id=unique_id, entry_id=entry_id,
                                 title=title, data={"provider": provider}, disabled_by=disabled_by)


class DashboardStrategyTests(unittest.TestCase):
    def setUp(self):
        self.module = load_dashboard_module()

    def test_registry_mapping_uses_stable_ids_and_dynamic_entry_counts(self):
        planning = entry("ev_advisory", "ev_advisory", "planning-entry", "Planner")
        charger1 = entry("easee", "charger-one", "entry-one", "Same name")
        charger2 = entry("easee", "charger-two", "entry-two", "Same name")
        identities = {}
        for key, (domain, identity) in self.module._PLANNING_IDS.items():
            uid = identity.removeprefix("ev_advisory_")
            identities[(domain, "wattnav", f"{planning.unique_id}_{uid}")] = f"{domain}.planner_{key}"
        for charger in (charger1, charger2):
            for key, (domain, identity) in self.module._CHARGER_SUFFIXES.items():
                uid = (f"{charger.entry_id}_{identity.removeprefix('entry_')}" if identity.startswith("entry_")
                       else f"{charger.unique_id}_{identity.removeprefix('unique_')}")
                identities[(domain, "wattnav", uid)] = f"{domain}.{charger.entry_id}_{key}"
        registry = Registry(identities)
        result = self.module.build_dashboard_data([planning, charger1, charger2], registry, "sv")
        self.assertEqual(len(result["chargers"]), 2)
        self.assertEqual(result["chargers"][0]["charger_id"], "entry-one")
        self.assertEqual(result["chargers"][1]["charger_id"], "entry-two")
        self.assertEqual(result["chargers"][0]["assignment"], "select.entry-one_assignment")
        self.assertIsNotNone(result["planning"])

    def test_missing_disabled_or_removed_entities_never_guess_a_mapping(self):
        charger = entry("easee", "charger-one", "entry-one", "Box")
        result = self.module.build_dashboard_data([charger], Registry({}), "en")
        self.assertEqual(result["chargers"], [])
        self.assertEqual(result["incomplete_chargers"], ["Box"])
        self.assertIsNone(result["planning"])
        self.assertEqual(result["language"], "en")
        renamed = Registry({("sensor", "wattnav", "charger_status"): "sensor.renamed_status"},
                           disabled={"sensor.renamed_status"})
        self.assertIsNone(self.module._lookup(renamed, "sensor", "charger_status"))

    def test_lastvakt_diagnostics_and_disabled_entries_are_optional(self):
        load = entry("equalizer", "meter", "meter-entry", "Load monitor")
        disabled = entry("easee", "disabled", "disabled-entry", "Inactive", "user")
        registry = Registry({
            ("sensor", "wattnav", "meter_current_l1"): "sensor.l1",
            ("sensor", "wattnav", "meter_source_quality"): "sensor.quality",
        })
        result = self.module.build_dashboard_data([load, disabled], registry)
        self.assertEqual(result["chargers"], [])
        self.assertEqual(result["lastvakt"]["current_l1"]["entity"], "sensor.l1")
        self.assertIn("sensor.quality", str(result["diagnostics"]))

    def test_frontend_strategy_is_packaged_and_uses_native_registration(self):
        integration = ROOT / "custom_components/wattnav"
        source = (integration / "www/dashboard-strategy.js").read_text()
        manifest = __import__("json").loads((integration / "manifest.json").read_text())
        self.assertEqual(manifest["version"], "0.3.4")
        self.assertTrue({"frontend", "http"}.issubset(manifest["dependencies"]))
        self.assertTrue((integration / "dashboard_generator.py").is_file())
        self.assertIn("window.customStrategies.push", source)
        self.assertIn("getCreateSuggestions", source)
        self.assertIn('registryDependencies = ["entities"]', source)
        self.assertIn('icon: "mdi:ev-station"', source)
        self.assertIn('type: "wattnav/dashboard/config"', source)

    def test_frontend_registration_is_shared_and_removed_after_last_entry(self):
        spec = importlib.util.spec_from_file_location("wattnav_frontend_test", FRONTEND_MODULE)
        frontend = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(frontend)
        hass = types.SimpleNamespace(data={})
        add, remove = Mock(), Mock()
        frontend.register_dashboard_resource(hass, "one", "/wattnav.js", add)
        frontend.register_dashboard_resource(hass, "two", "/wattnav.js", add)
        frontend.register_dashboard_resource(hass, "two", "/wattnav.js", add)
        add.assert_called_once_with(hass, "/wattnav.js")
        self.assertFalse(frontend.unregister_dashboard_resource(hass, "one", "/wattnav.js", remove))
        remove.assert_not_called()
        self.assertTrue(frontend.unregister_dashboard_resource(hass, "two", "/wattnav.js", remove))
        remove.assert_called_once_with(hass, "/wattnav.js")


if __name__ == "__main__":
    unittest.main()
