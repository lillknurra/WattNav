"""Dashboard strategy mappings and its actual WebSocket handler (HA mocked)."""
import hashlib
import importlib.util
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "custom_components/wattnav/dashboard.py"
FRONTEND_MODULE = ROOT / "custom_components/wattnav/frontend.py"


class Unauthorized(Exception):
    pass


class Marker:
    def __init__(self, value=None, default=None):
        self.value, self.default = value, default

    def __hash__(self):
        return hash(self.value)

    def __eq__(self, other):
        if isinstance(other, Marker):
            return self.value == other.value and self.default == other.default
        return self.value == other


class Permission:
    def __init__(self, allowed=None):
        self.allowed = allowed

    def check_entity(self, entity_id, policy):
        if self.allowed is None:
            return True
        return entity_id in self.allowed


def load_dashboard_module():
    def websocket_command(schema):
        # Contract of HA 2026.11.0: the schema is a mapping with a literal
        # command string under the required "type" marker; decorators publish
        # that string for async_register_command to index.
        command = schema["type"]
        if not isinstance(command, str):
            raise TypeError("WebSocket command type must be a literal string")

        def decorate(handler):
            handler._ws_command = command
            handler._ws_schema = schema
            return handler
        return decorate

    def async_register_command(hass, handler):
        hass.data.setdefault("websocket_commands", {})[handler._ws_command] = (
            handler, handler._ws_schema
        )

    ws = types.SimpleNamespace(
        websocket_command=websocket_command,
        async_response=lambda fn: fn,
        async_register_command=async_register_command,
    )
    modules = {
        "probatio": types.SimpleNamespace(Required=lambda value: Marker(value),
                                          Optional=lambda value, default=None: Marker(value, default),
                                          In=lambda values: values),
        "homeassistant": types.ModuleType("homeassistant"),
        "homeassistant.auth": types.ModuleType("homeassistant.auth"),
        "homeassistant.auth.permissions": types.ModuleType("homeassistant.auth.permissions"),
        "homeassistant.auth.permissions.const": types.SimpleNamespace(POLICY_READ="read"),
        "homeassistant.components": types.SimpleNamespace(websocket_api=ws),
        "homeassistant.config_entries": types.SimpleNamespace(ConfigEntryState=types.SimpleNamespace(LOADED="loaded")),
        "homeassistant.exceptions": types.SimpleNamespace(Unauthorized=Unauthorized),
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
    def __init__(self, identities, disabled=(), wrong_entry=()):
        self.identities = identities
        self.disabled = set(disabled)
        self.wrong_entry = set(wrong_entry)

    def async_get_entity_id(self, domain, platform, unique_id):
        return self.identities.get((domain, platform, unique_id))

    def async_get(self, entity_id):
        config_entry_id = ("other-entry" if entity_id in self.wrong_entry
                           else self.record_entry_ids.get(entity_id))
        return types.SimpleNamespace(disabled_by="user" if entity_id in self.disabled else None,
                                     config_entry_id=config_entry_id)


class EntityRegistry(Registry):
    def __init__(self, identities, record_entry_ids=None, disabled=(), wrong_entry=()):
        super().__init__(identities, disabled, wrong_entry)
        self.record_entry_ids = record_entry_ids or {}


def entry(provider, unique_id, entry_id, title, *, state="loaded", disabled_by=None):
    return types.SimpleNamespace(domain="wattnav", unique_id=unique_id, entry_id=entry_id,
                                 title=title, data={"provider": provider}, state=state,
                                 disabled_by=disabled_by)


def registry_for_entries(module, entries):
    identities, record_entry_ids = {}, {}
    for item in entries:
        if item.data["provider"] == "ev_advisory":
            ids = {
                "status": ("sensor", "ev_advisory_status", "status"),
                "network_import": ("sensor", "ev_advisory_network_import", "network_import"),
                "actual_ev_power": ("sensor", "ev_advisory_actual_ev_power", "actual_ev_power"),
                "coverage": ("sensor", "ev_advisory_price_coverage", "price_coverage"),
                "budget": ("number", "ev_advisory_site_budget", "site_budget"),
                "horizon": ("select", "ev_advisory_planning_horizon", "planning_horizon"),
                "energy": ("sensor", "ev_advisory_energy", "energy"),
                "cost": ("sensor", "ev_advisory_cost", "cost"),
            }
            for key, (domain, _definition_unique, suffix) in ids.items():
                entity_id = f"{domain}.planner_{suffix}"
                identities[(domain, "wattnav", f"{item.unique_id}_{suffix}")] = entity_id
                record_entry_ids[entity_id] = item.entry_id
            checked_id = f"sensor.{item.entry_id.replace('-', '_')}_plan_checked"
            identities[("sensor", "wattnav", f"{item.unique_id}_checked")] = checked_id
            record_entry_ids[checked_id] = item.entry_id
        elif item.data["provider"] == "easee":
            # These literals reflect the real entity setup/unique-ID contracts
            # in select.py, sensor.py, binary_sensor.py, number.py, datetime.py,
            # and button.py; tests do not derive expected IDs from adapter maps.
            definitions = (
                ("select", f"{item.entry_id}_assignment", "assignment"),
                ("select", f"{item.entry_id}_strategy_control", "strategy"),
                ("select", f"{item.entry_id}_guest_mode_control", "guest_mode"),
                ("sensor", f"{item.unique_id}_assignment", "assignment_status"),
                ("sensor", f"{item.unique_id}_status", "charger_status"),
                ("sensor", f"{item.unique_id}_connection_diagnosis", "connection_diagnosis"),
                ("sensor", f"{item.unique_id}_power_kw", "charger_power"),
                ("sensor", f"{item.unique_id}_assigned_vehicle_soc", "assigned_soc"),
                ("binary_sensor", f"{item.unique_id}_plugged", "connected"),
                ("datetime", f"{item.entry_id}_departure", "deadline"),
                ("button", f"{item.entry_id}_confirm", "confirm"),
                ("button", f"{item.entry_id}_save_profile", "save_profile"),
                ("button", f"{item.entry_id}_remove", "remove_goal"),
                ("number", f"{item.entry_id}_target_pct", "target"),
                ("number", f"{item.entry_id}_capacity_kwh", "capacity"),
                ("number", f"{item.entry_id}_efficiency_pct", "efficiency"),
                ("number", f"{item.entry_id}_max_kw", "max_power"),
                ("number", f"{item.entry_id}_manual_soc", "manual_soc"),
                ("number", f"{item.entry_id}_simulation_power_cap", "charger_limit"),
                ("number", f"{item.entry_id}_guest_amount", "guest_amount"),
            )
            for domain, unique_id, _key in definitions:
                entity_id = f"{domain}.{item.entry_id.replace('-', '_')}_{_key}"
                identities[(domain, "wattnav", unique_id)] = entity_id
                record_entry_ids[entity_id] = item.entry_id
        elif item.data["provider"] == "equalizer":
            for suffix in ("current_l1", "current_l2", "current_l3", "import_kw", "export_kw",
                           "checked_at", "source_quality", "max_current_a"):
                unique_id = f"{item.unique_id}_{suffix}"
                entity_id = f"sensor.{item.entry_id.replace('-', '_')}_{suffix}"
                identities[("sensor", "wattnav", unique_id)] = entity_id
                record_entry_ids[entity_id] = item.entry_id
            for suffix in ("checked_at", "source_quality", "equalizer_limit_a"):
                unique_id = f"{item.unique_id}_{suffix}"
                entity_id = f"sensor.{item.entry_id.replace('-', '_')}_{suffix}"
                identities[("sensor", "wattnav", unique_id)] = entity_id
                record_entry_ids[entity_id] = item.entry_id
    return EntityRegistry(identities, record_entry_ids)


class DashboardStrategyTests(unittest.TestCase):
    def test_approved_brand_icon_png_is_unchanged(self):
        icon = ROOT / "custom_components/wattnav/brand/icon.png"
        digest = hashlib.sha256(icon.read_bytes()).hexdigest()
        self.assertEqual(digest, "8853e29a30e5ddf542e7411403d08bde65fdf8e357eb379c223a97aa5a9f3995")

    def setUp(self):
        self.module = load_dashboard_module()

    def test_mapping_keeps_partial_loaded_chargers_and_scales_0_1_3_and_many(self):
        for count in (0, 1, 3, 5):
            entries = [entry("easee", f"charger-{n}", f"entry-{n}", "Same name")
                       for n in range(count)]
            registry = registry_for_entries(self.module, entries)
            if count:
                # Optional entities missing does not remove a known charger.
                registry.identities.pop(("sensor", "wattnav", "charger-0_status"), None)
            result = self.module.build_dashboard_data(
                entries, registry, types.SimpleNamespace(permissions=Permission()))
            self.assertEqual(len(result["chargers"]), count)
            if count:
                self.assertEqual(result["chargers"][0]["assignment"], "select.entry_0_assignment")
                self.assertNotIn("charger_status", result["chargers"][0])

    def test_mapping_requires_loaded_entry_correct_registry_association_and_enabled_entities(self):
        loaded = entry("easee", "charger-a", "entry-a", "Box")
        initializing = entry("easee", "charger-b", "entry-b", "Private initializing", state="setup_in_progress")
        registry = registry_for_entries(self.module, [loaded])
        registry.disabled.add("select.entry_a_assignment")
        registry.wrong_entry.add("sensor.entry_a_charger_power")
        result = self.module.build_dashboard_data(
            [loaded, initializing], registry, types.SimpleNamespace(permissions=Permission()))
        self.assertEqual([x["charger_id"] for x in result["chargers"]], ["entry-a"])
        self.assertNotIn("assignment", result["chargers"][0])
        self.assertNotIn("charger_power", result["chargers"][0])

    def test_restricted_user_gets_only_readable_registry_entities(self):
        item = entry("easee", "charger-a", "entry-a", "Box")
        registry = registry_for_entries(self.module, [item])
        result = self.module.build_dashboard_data(
            [item], registry, types.SimpleNamespace(permissions=Permission({"select.entry_a_assignment", "sensor.entry_a_charger_status"}))
        )
        self.assertEqual(result["chargers"], [{"title": "Box", "charger_id": "entry-a",
                                                "assignment": "select.entry_a_assignment",
                                                "charger_status": "sensor.entry_a_charger_status",
                                                "diagnostics": [{"entity": "sensor.entry_a_charger_status",
                                                                 "name": "Laddboxstatus"}]}])
        self.assertNotIn("sensor.entry_a_charger_power", str(result))

    def test_real_websocket_handler_allows_admin_and_restricted_and_denies_missing_access(self):
        item = entry("easee", "charger-a", "entry-a", "Box")
        registry = registry_for_entries(self.module, [item])
        hass = types.SimpleNamespace(data={}, registry=registry,
            config_entries=types.SimpleNamespace(async_entries=lambda domain: [item]))
        self.module.async_register_dashboard_command(hass)
        command = "wattnav/dashboard/config"
        self.assertIn(command, hass.data["websocket_commands"])
        handler, schema = hass.data["websocket_commands"][command]
        self.assertEqual(schema["type"], command)
        admin = types.SimpleNamespace(permissions=Permission())
        connection = types.SimpleNamespace(user=admin, send_result=Mock())
        import asyncio
        frontend_message = {"type": command, "id": 1, "language": "en"}
        dispatched_handler, _ = hass.data["websocket_commands"][frontend_message["type"]]
        asyncio.run(dispatched_handler(hass, connection, frontend_message))
        self.assertEqual(connection.send_result.call_args.args[0], 1)
        self.assertIn("select.entry_a_assignment", str(connection.send_result.call_args.args[1]))

        limited = types.SimpleNamespace(permissions=Permission({"sensor.entry_a_charger_status"}))
        limited_connection = types.SimpleNamespace(user=limited, send_result=Mock())
        asyncio.run(handler(hass, limited_connection, {"id": 2, "language": "en"}))
        self.assertIn("sensor.entry_a_charger_status", str(limited_connection.send_result.call_args.args[1]))
        self.assertNotIn("select.entry_a_assignment", str(limited_connection.send_result.call_args.args[1]))

        denied = types.SimpleNamespace(permissions=Permission(set()))
        with self.assertRaises(Unauthorized):
            asyncio.run(handler(hass, types.SimpleNamespace(user=denied), {"id": 3, "language": "en"}))
        with self.assertRaises(Unauthorized):
            asyncio.run(handler(hass, types.SimpleNamespace(user=None), {"id": 4, "language": "en"}))

    def test_permission_exception_is_fail_closed(self):
        user = types.SimpleNamespace(permissions=types.SimpleNamespace(
            check_entity=Mock(side_effect=RuntimeError("denied"))))
        self.assertFalse(self.module._can_read(user, "sensor.private"))

    def test_planner_and_equalizer_maps_use_loaded_entry_ids_and_actual_unique_id_contracts(self):
        planner = entry("ev_advisory", "ev_advisory", "planner-entry", "Planner")
        load = entry("equalizer", "meter-device", "meter-entry", "Load monitor")
        charger = entry("easee", "charger-device", "charger-entry", "Box")
        registry = registry_for_entries(self.module, [planner, load, charger])
        result = self.module.build_dashboard_data(
            [planner, load, charger], registry, types.SimpleNamespace(permissions=Permission()))
        self.assertIn("status", result["planning"])
        self.assertEqual(result["lastvakt"]["current_l1"]["entity"], "sensor.meter_entry_current_l1")
        self.assertEqual(result["lastvakt"]["export_kw"]["entity"], "sensor.meter_entry_export_kw")
        self.assertIn("Load monitor · Senaste källkontroll", [item["name"] for item in result["diagnostics"]])
        self.assertIn("Senaste planberäkning", [item["name"] for item in result["diagnostics"]])
        self.assertIn("Import", [item["name"] for item in result["diagnostics"]])
        self.assertIn("Faktisk laddeffekt", [item["name"] for item in result["chargers"][0]["diagnostics"]])
        self.assertIn("Anslutningsdiagnostik", [item["name"] for item in result["chargers"][0]["diagnostics"]])

    def test_frontend_strategy_is_packaged_and_uses_native_registration(self):
        integration = ROOT / "custom_components/wattnav"
        source = (integration / "www/dashboard-strategy.js").read_text()
        manifest = __import__("json").loads((integration / "manifest.json").read_text())
        self.assertEqual(manifest["version"], "0.4.2")
        changelog = (ROOT / "CHANGELOG.md").read_text()
        release_notes = (ROOT / "docs/releases/release-notes-v0.4.2.md").read_text()
        self.assertIn("## 0.4.2 - 2027-01-02 (experimental prerelease)", changelog)
        self.assertIn("# WattNav 0.4.2 (experimental prerelease)", release_notes)
        self.assertTrue({"frontend", "http"}.issubset(manifest["dependencies"]))
        self.assertTrue((integration / "dashboard_generator.py").is_file())
        services = (integration / "services.yaml").read_text()
        self.assertIn("apply_ev_control:", services)
        self.assertIn("integration: wattnav", services)
        self.assertIn("assignment_generation:", services)
        self.assertIn("window.customStrategies.push", source)
        self.assertIn("getCreateSuggestions", source)
        self.assertIn('registryDependencies = ["entities"]', source)
        self.assertIn('wattnav:compass', source)
        self.assertIn('window.customIconsets.wattnav', source)
        self.assertIn('import "./dashboard-cards.js?v=0.4.2"', source)
        self.assertIn('type: "wattnav/dashboard/config"', source)
        cards = (integration / "www/dashboard-cards.js").read_text()
        for tag in ("wattnav-overview-card", "wattnav-charger-card", "wattnav-planner-card",
                    "wattnav-profile-card", "wattnav-lastvakt-card", "wattnav-diagnostics-card"):
            self.assertIn(tag, cards)
        self.assertIn('this._hass.entities?.[entity]?.platform !== "wattnav"', cards)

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
