"""Dashboard goal confirmation keeps only validated vehicle-scoped settings."""
from copy import deepcopy
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import AsyncMock, patch

ROOT = Path(__file__).resolve().parents[1] / "custom_components/wattnav"
package = types.ModuleType("offline_wattnav_ev_controls")
package.__path__ = [str(ROOT)]
sys.modules[package.__name__] = package


class EntityStub:
    async def async_will_remove_from_hass(self):
        return None


def load_controls():
    device_registry = types.ModuleType("homeassistant.helpers.device_registry")
    device_registry.DeviceInfo = lambda **kwargs: kwargs
    entity = types.ModuleType("homeassistant.helpers.entity")
    entity.Entity = EntityStub
    modules = {
        "homeassistant": types.ModuleType("homeassistant"),
        "homeassistant.helpers": types.ModuleType("homeassistant.helpers"),
        "homeassistant.helpers.device_registry": device_registry,
        "homeassistant.helpers.entity": entity,
    }
    with patch.dict(sys.modules, modules):
        return __import__(package.__name__ + ".energy.controls", fromlist=["confirm_goal"])


controls = load_controls()
from offline_wattnav_ev_controls.energy.assignment_store import AssignmentStore
from offline_wattnav_ev_controls.energy.ev_inputs import vehicle_profile
from offline_wattnav_ev_controls.providers.easee.model import ChargerSnapshot, Observation
from offline_wattnav_ev_controls.providers.volkswagen.model import Reading, Snapshot


class MemoryStorage:
    def __init__(self):
        self.data = None

    async def async_load(self):
        return deepcopy(self.data)

    async def async_save(self, data):
        self.data = deepcopy(data)


def entry(key, provider, *, title=None, options=None, snapshot=None, data=None):
    runtime = None if snapshot is None else types.SimpleNamespace(
        data=snapshot, last_update_success=True, async_request_refresh=AsyncMock())
    return types.SimpleNamespace(entry_id=key, unique_id=key, title=title or key,
                                 data={"provider": provider, **(data or {})},
                                 options=options or {}, disabled_by=None, runtime_data=runtime)


def make_charger(key, assignment):
    from datetime import datetime, timezone
    seen = datetime.now(timezone.utc)
    values = {"status": "awaiting_start", "pilot": "b", "online": True, "power_kw": 0}
    snapshot = ChargerSnapshot({name: Observation(value, seen) for name, value in values.items()},
                               seen, True, True)
    return entry(key, "easee", title=f"Charger {key}",
                 options={"assignment": assignment}, snapshot=snapshot)


def make_vehicle():
    from datetime import datetime, timezone
    seen = datetime.now(timezone.utc)
    return entry("vehicle", "volkswagen", title="Synthetic vehicle",
                 snapshot=Snapshot("data_received", readings={
                     "soc": Reading(50, seen, "field_timestamp"),
                     "target_soc": Reading(80, seen, "field_timestamp"),
                 }))


class VehicleProfilePersistenceTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.ev = entry("ev", "ev_advisory", data={"settings": {"market_zone": "UTC"}},
                        options={"settings": {"market_zone": "UTC"}, "goals": {},
                                 "profiles": {"vehicle": {
                                     "target_pct": 80, "capacity_kwh": 40,
                                     "max_kw": 7.2, "efficiency_pct": 90,
                                     "strategy": "economic", "departure_clock": "07:30:00",
                                 }}})
        self.first = make_charger("charger-a", "vehicle")
        self.second = make_charger("charger-b", "unassigned")
        self.vehicle = make_vehicle()
        self.entries = [self.ev, self.first, self.second, self.vehicle]
        self.store = AssignmentStore(MemoryStorage(), lambda: self.entries)
        await self.store.async_load()

        def update_entry(entry_to_update, *, options):
            entry_to_update.options = options

        self.hass = types.SimpleNamespace(
            data={"wattnav.vehicle_assignments": self.store},
            config=types.SimpleNamespace(time_zone="UTC"),
            config_entries=types.SimpleNamespace(
                async_entries=lambda _: self.entries, async_update_entry=update_entry),
        )

    async def test_confirmation_saves_validated_vehicle_profile_and_swap_keeps_it(self):
        controls.get_draft(self.hass, self.first)
        controls.set_draft(self.hass, "charger-a", "target_pct", 70)
        controls.set_draft(self.hass, "charger-a", "manual_soc", 42)
        controls.set_draft(self.hass, "charger-a", "guest_amount", 9)

        await controls.confirm_goal(self.hass, self.first)

        profile = self.ev.options["profiles"]["vehicle"]
        self.assertEqual(profile, {
            "target_pct": 70, "capacity_kwh": 40, "max_kw": 7.2,
            "efficiency_pct": 90, "strategy": "economic",
            "departure_clock": "07:30:00",
        })
        self.assertNotIn("manual_soc", profile)
        self.assertNotIn("guest_amount", profile)
        self.assertNotIn("confirmed_at", profile)
        self.assertNotIn("manual_soc", controls.get_draft(self.hass, self.first))
        self.assertIsNone(controls.get_draft(self.hass, self.first).get("guest_amount"))

        old_goal = self.ev.options["goals"]["charger-a"]
        self.assertEqual(old_goal["target_pct"], 70)
        self.assertEqual(old_goal["assignment_generation"], 0)
        await self.store.async_assign("charger-b", "vehicle")

        self.assertEqual(self.store.assignment("charger-a").vehicle_id, "unassigned")
        self.assertEqual(self.store.assignment("charger-b").vehicle_id, "vehicle")
        self.assertEqual(self.store.assignment("charger-b").generation, 1)
        self.assertNotEqual(old_goal["assignment_generation"],
                            self.store.assignment("charger-b").generation)
        moved_draft = controls.get_draft(self.hass, self.second)
        self.assertEqual(moved_draft["target_pct"], 70)
        self.assertEqual(moved_draft["capacity_kwh"], 40)
        self.assertEqual(moved_draft["max_kw"], 7.2)
        self.assertEqual(moved_draft["efficiency_pct"], 90)
        self.assertEqual(moved_draft["departure_clock"], "07:30:00")
        self.assertNotIn("manual_soc", moved_draft)
        self.assertIsNone(moved_draft.get("guest_amount"))

    async def test_profile_button_path_uses_shared_validated_profile_contract(self):
        from datetime import datetime, timedelta, timezone
        departure = (datetime.now(timezone.utc) + timedelta(hours=2)).isoformat()
        for key, value in {
            "target_pct": 72, "capacity_kwh": 45, "max_kw": 9,
            "efficiency_pct": 87, "strategy": "finish_by", "departure": departure,
            "manual_soc": 34, "guest_amount": 15,
        }.items():
            controls.set_draft(self.hass, "charger-a", key, value)

        await controls.save_profile(self.hass, self.first)

        profile = self.ev.options["profiles"]["vehicle"]
        self.assertEqual(profile["target_pct"], 72)
        self.assertEqual(profile["capacity_kwh"], 45)
        self.assertEqual(profile["max_kw"], 9)
        self.assertEqual(profile["efficiency_pct"], 87)
        self.assertEqual(profile["strategy"], "finish_by")
        self.assertIn("departure_clock", profile)
        self.assertNotIn("manual_soc", profile)
        self.assertNotIn("guest_amount", profile)
        controls.set_draft(self.hass, "charger-a", "target_pct", 101)
        with self.assertRaises(ValueError):
            await controls.save_profile(self.hass, self.first)

    def test_profile_validator_never_accepts_session_only_fields(self):
        result = vehicle_profile({
            "target_pct": 75, "capacity_kwh": 50, "max_kw": 11,
            "efficiency_pct": 88, "strategy": "finish_by",
            "departure": "2027-01-15T07:30:00+00:00",
            "manual_soc": 34, "guest_amount": 12, "confirmed_at": "synthetic",
        }, "UTC")
        self.assertEqual(result, {
            "target_pct": 75, "capacity_kwh": 50, "max_kw": 11,
            "efficiency_pct": 88, "strategy": "finish_by",
            "departure_clock": "07:30:00",
        })
        for invalid in ({"strategy": "unknown"}, {"strategy": "finish_by"}):
            with self.assertRaises((ValueError, TypeError)):
                vehicle_profile({
                    "target_pct": 80, "capacity_kwh": 40, "max_kw": 7,
                    "efficiency_pct": 90, **invalid,
                }, "UTC")


if __name__ == "__main__":
    unittest.main()
