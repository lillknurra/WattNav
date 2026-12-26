"""Offline regression for dynamic entity discovery (HA registry mocked)."""
import importlib.util
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "custom_components/wattnav/entity.py"


class EntityDiscoveryTests(unittest.TestCase):
    def test_discovery_migration_late_fields_reload_and_user_disable(self):
        registry = Mock()
        records = {
            "sensor.old_range": types.SimpleNamespace(disabled_by=None),
            "sensor.old_soc": types.SimpleNamespace(disabled_by="user"),
        }
        registry.async_get_entity_id.side_effect = lambda domain, platform, uid: {
            "vehicle_range_km": "sensor.old_range", "vehicle_soc": "sensor.old_soc"
        }.get(uid)
        registry.async_get.side_effect = records.get
        registry.async_update_entity.side_effect = (
            lambda entity_id, disabled_by: setattr(records[entity_id], "disabled_by", disabled_by)
        )
        er = types.SimpleNamespace(async_get=lambda hass: registry,
                                   RegistryEntryDisabler=types.SimpleNamespace(INTEGRATION="integration"))
        modules = {
            "homeassistant": types.ModuleType("homeassistant"),
            "homeassistant.helpers": types.SimpleNamespace(entity_registry=er),
            "homeassistant.helpers.device_registry": types.SimpleNamespace(DeviceInfo=object),
            "homeassistant.helpers.update_coordinator": types.SimpleNamespace(CoordinatorEntity=object),
            "offline_wattnav": types.ModuleType("offline_wattnav"),
            "offline_wattnav.const": types.SimpleNamespace(DOMAIN="wattnav", PORTAL=""),
        }
        spec = importlib.util.spec_from_file_location("offline_wattnav.entity", MODULE)
        module = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, modules):
            spec.loader.exec_module(module)
        coordinator = Mock()
        coordinator.capabilities = {"soc"}
        coordinator.data = types.SimpleNamespace(status="data_received")
        unsubscribe = Mock()
        coordinator.async_add_listener.return_value = unsubscribe
        entry = types.SimpleNamespace(runtime_data=coordinator, unique_id="vehicle", async_on_unload=Mock())
        add = Mock()
        factories = {key: lambda key=key: key for key in ("soc", "range_km", "target_soc")}
        module.setup_discovered_entities(None, entry, add, "sensor", factories, {"soc", "range_km"})
        add.assert_called_once_with(["soc"])
        self.assertEqual(records["sensor.old_range"].disabled_by, "integration")
        self.assertEqual(records["sensor.old_soc"].disabled_by, "user")
        entry.async_on_unload.assert_called_once_with(unsubscribe)
        discover = coordinator.async_add_listener.call_args.args[0]
        coordinator.capabilities |= {"range_km", "target_soc"}
        discover()
        self.assertEqual(records["sensor.old_range"].disabled_by, None)
        add.assert_called_with(["range_km", "target_soc"])
        discover()
        self.assertEqual(add.call_count, 2)
        coordinator.data = types.SimpleNamespace(status="waiting_for_data")
        discover()
        self.assertEqual(add.call_count, 2)
        # Recreated platform adds previously supported sensors even during a data gap.
        on_reload = Mock()
        module.setup_discovered_entities(None, entry, on_reload, "sensor", factories, {"soc", "range_km"})
        on_reload.assert_called_once_with(["range_km", "soc", "target_soc"])
        module.reconcile_configured_entities(None, entry, "sensor", {"soc", "range_km"}, set())
        self.assertEqual(records["sensor.old_range"].disabled_by, "integration")
        self.assertEqual(records["sensor.old_soc"].disabled_by, "user")
        module.reconcile_configured_entities(None, entry, "sensor", {"soc", "range_km"}, {"soc", "range_km"})
        self.assertIsNone(records["sensor.old_range"].disabled_by)
        self.assertEqual(records["sensor.old_soc"].disabled_by, "user")


if __name__ == "__main__":
    unittest.main()
