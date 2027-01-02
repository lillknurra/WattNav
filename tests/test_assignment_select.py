"""Exercise the actual AssignmentSelect entity against synthetic entries."""
from copy import deepcopy
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1] / "custom_components/wattnav"
package = types.ModuleType("offline_wattnav_assignment_select")
package.__path__ = [str(ROOT)]
sys.modules[package.__name__] = package


class EntityStub:
    def __init__(self):
        self.state_writes = 0

    async def async_added_to_hass(self):
        return None

    async def async_will_remove_from_hass(self):
        return None

    def async_write_ha_state(self):
        self.state_writes += 1


class SelectEntityStub(EntityStub):
    @property
    def available(self):
        return True


class MemoryStorage:
    def __init__(self):
        self.data = None

    async def async_load(self):
        return deepcopy(self.data)

    async def async_save(self, data):
        self.data = deepcopy(data)


def load_entity_module():
    select = types.ModuleType("homeassistant.components.select")
    select.SelectEntity = SelectEntityStub
    device_registry = types.ModuleType("homeassistant.helpers.device_registry")
    device_registry.DeviceInfo = lambda **kwargs: kwargs
    entity = types.ModuleType("homeassistant.helpers.entity")
    entity.Entity = EntityStub
    entity_category = types.ModuleType("homeassistant.helpers.entity")
    entity_category.EntityCategory = types.SimpleNamespace(CONFIG="config")
    ha_components = types.ModuleType("homeassistant.components")
    ha_helpers = types.ModuleType("homeassistant.helpers")
    modules = {
        "homeassistant": types.ModuleType("homeassistant"),
        "homeassistant.components": ha_components,
        "homeassistant.components.select": select,
        "homeassistant.helpers": ha_helpers,
        "homeassistant.helpers.device_registry": device_registry,
        "homeassistant.helpers.entity": entity_category,
        "homeassistant.helpers.entity_registry": types.ModuleType("homeassistant.helpers.entity_registry"),
    }
    entity_category.Entity = EntityStub
    with patch.dict(sys.modules, modules):
        return __import__(package.__name__ + ".select", fromlist=["AssignmentSelect"])


select_module = load_entity_module()
from offline_wattnav_assignment_select.energy.assignment_store import AssignmentStore


def charger(key, vehicle=None):
    return types.SimpleNamespace(entry_id=key, unique_id=key, title=f"Charger {key}",
                                 data={"provider": "easee"},
                                 options={} if vehicle is None else {"assignment": vehicle},
                                 disabled_by=None)


def car(key, title, provider="volkswagen"):
    return types.SimpleNamespace(entry_id=key, unique_id=key, title=title,
                                 data={"provider": provider}, options={}, disabled_by=None)


class AssignmentSelectTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.entries = [charger("a"), charger("b"), charger("c")]
        self.storage = MemoryStorage()
        self.store = AssignmentStore(self.storage, lambda: self.entries)
        await self.store.async_load()
        self.hass = types.SimpleNamespace(
            data={"wattnav.vehicle_assignments": self.store},
            config=types.SimpleNamespace(language="en"),
            config_entries=types.SimpleNamespace(async_entries=lambda _: self.entries),
        )

    async def entities(self):
        values = {entry.entry_id: select_module.AssignmentSelect(self.hass, entry)
                  for entry in self.entries if entry.data["provider"] == "easee"}
        for item in values.values():
            item.hass = self.hass
            item.state_writes = 0
            await item.async_added_to_hass()
        return values

    async def test_auto_created_planner_horizon_has_a_safe_default(self):
        entry = types.SimpleNamespace(data={"provider": "ev_advisory"}, options={})
        horizon = select_module.HorizonSelect(self.hass, entry)
        self.assertEqual(horizon.current_option, "48")

    def labels(self, entity):
        return entity.options

    async def test_only_guest_and_registered_vehicles_are_offered(self):
        entity = (await self.entities())["a"]
        self.assertEqual(self.labels(entity), ["Guest / unknown"])
        self.hass.config.language = "sv"
        self.assertEqual(self.labels(entity), ["Gästbil / okänd"])

    async def test_legacy_unassigned_assignment_is_not_rewritten_or_mapped(self):
        entity = (await self.entities())["a"]
        self.assertEqual(self.store.assignment("a").vehicle_id, "unassigned")
        self.assertNotIn("Unassigned", entity.options)
        self.assertIsNone(entity.current_option)
        self.assertEqual(self.store.assignment("a").vehicle_id, "unassigned")

    async def test_single_registered_vehicle_is_offered_without_disambiguation(self):
        self.entries.append(car("only", "Only vehicle"))
        entity = (await self.entities())["a"]
        self.assertIn("Only vehicle", entity.options)
        self.assertEqual(entity._options_map["Only vehicle"], "only")

    async def test_one_and_multiple_registered_vehicles_are_selectable(self):
        self.entries.extend([car("one", "One"), car("two", "Two", "stellantis")])
        entity = (await self.entities())["a"]
        self.assertIn("One", entity.options)
        self.assertIn("Two", entity.options)
        self.assertEqual(entity._options_map["One"], "one")
        self.assertEqual(entity._options_map["Two"], "two")

    async def test_identical_vehicle_names_receive_unique_stable_labels(self):
        self.entries.extend([car("b-car", "Same"), car("a-car", "Same")])
        entity = (await self.entities())["a"]
        names = [name for name in entity.options if name.startswith("Same")]
        self.assertEqual(names, ["Same (vehicle 1)", "Same (vehicle 2)"])
        self.assertEqual({entity._options_map[name] for name in names}, {"a-car", "b-car"})

    async def test_guest_label_collision_does_not_hide_or_alias_a_vehicle(self):
        self.entries.extend([car("one", "Unassigned"), car("two", "Guest / unknown")])
        entity = (await self.entities())["a"]
        self.assertEqual(len(entity.options), len(set(entity.options)))
        self.assertEqual(entity._options_map["Guest / unknown"], "guest")
        self.assertEqual(entity._options_map["Unassigned"], "one")
        self.assertEqual(entity._options_map["Guest / unknown (vehicle 2)"], "two")

    async def test_swedish_collision_options_and_current_assignment(self):
        self.entries.extend([car("v", "Ej tilldelad")])
        self.entries[0].options["assignment"] = "v"
        self.hass.config.language = "sv"
        entity = (await self.entities())["a"]
        self.assertEqual(entity.current_option, "Ej tilldelad")
        self.assertEqual(entity._options_map["Gästbil / okänd"], "guest")

    async def test_all_registered_cars_remain_selectable_when_already_assigned(self):
        self.entries.extend([car("one", "One"), car("two", "Two")])
        await self.store.async_assign("a", "one")
        await self.store.async_assign("b", "two")
        entity = (await self.entities())["c"]
        _ = entity.options
        self.assertEqual(entity._options_map["One"], "one")
        self.assertEqual(entity._options_map["Two"], "two")

    async def test_entity_action_swaps_assignment_and_refreshes_both_selects(self):
        self.entries.extend([car("one", "One"), car("two", "Two")])
        await self.store.async_assign("a", "one")
        await self.store.async_assign("b", "two")
        entities = await self.entities()
        class PublishedSignal:
            state_writes = 0

            def async_write_ha_state(self):
                self.state_writes += 1

        signals = {key: PublishedSignal() for key in ("a", "b")}
        self.hass.data["wattnav.charger_signal_entities"] = {
            key: [signal] for key, signal in signals.items()
        }
        before = {key: item.state_writes for key, item in entities.items()}

        await entities["a"].async_select_option("Two")

        self.assertEqual(self.store.assignment("a").vehicle_id, "two")
        self.assertEqual(self.store.assignment("b").vehicle_id, "one")
        self.assertEqual(entities["a"].current_option, "Two")
        self.assertEqual(entities["b"].current_option, "One")
        self.assertEqual(entities["a"].state_writes, before["a"] + 1)
        self.assertEqual(entities["b"].state_writes, before["b"] + 1)
        self.assertEqual(entities["c"].state_writes, before["c"])
        self.assertEqual((signals["a"].state_writes, signals["b"].state_writes), (1, 1))

    async def test_assignment_metadata_exposes_stable_identity_and_generation(self):
        self.entries.append(car("one", "Same display name"))
        await self.store.async_assign("a", "one")
        entity = (await self.entities())["a"]
        self.assertEqual(entity.extra_state_attributes, {
            "wattnav_assignment_id": "one", "wattnav_assignment_generation": 1,
            "wattnav_assignment_status": "known",
        })


if __name__ == "__main__":
    unittest.main()
