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
                     "target_soc": Reading(100, seen, "field_timestamp"),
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

    async def test_profile_wins_over_stale_session_after_two_assignment_moves(self):
        # A: 80% confirmation, then move to B, confirm the newer 90% profile,
        # then move back. The first charger still has a matching vehicle ID but
        # its goal belongs to an older assignment generation.
        controls.set_draft(self.hass, "charger-a", "target_pct", 80)
        await controls.confirm_goal(self.hass, self.first)
        original_goal = self.ev.options["goals"]["charger-a"]
        original_goal["manual_soc"] = 43  # model an older session-specific value
        self.assertEqual(original_goal["assignment_generation"], 0)

        await self.store.async_assign("charger-b", "vehicle")
        controls.get_draft(self.hass, self.second)
        controls.set_draft(self.hass, "charger-b", "target_pct", 90)
        controls.set_draft(self.hass, "charger-b", "strategy", "finish_by")
        from datetime import datetime, timedelta, timezone
        departure = (datetime.now(timezone.utc) + timedelta(hours=2)).replace(microsecond=0)
        controls.set_draft(self.hass, "charger-b", "departure", departure.isoformat())
        await controls.confirm_goal(self.hass, self.second)

        latest_profile = self.ev.options["profiles"]["vehicle"]
        self.assertEqual(latest_profile["target_pct"], 90)
        self.assertEqual(latest_profile["strategy"], "finish_by")
        self.assertEqual(latest_profile["departure_clock"], departure.strftime("%H:%M:%S"))
        self.assertNotIn("manual_soc", latest_profile)

        await self.store.async_assign("charger-a", "vehicle")
        returned = controls.get_draft(self.hass, self.first)

        self.assertEqual(returned["assignment_generation"], 2)
        self.assertEqual(returned["target_pct"], 90)
        self.assertEqual(returned["strategy"], "finish_by")
        self.assertEqual(returned["departure_clock"], departure.strftime("%H:%M:%S"))
        self.assertIsNotNone(returned["departure"])
        self.assertNotIn("manual_soc", returned)
        self.assertNotIn("confirmed_at", returned)
        self.assertNotIn("confirmation_basis", returned)
        self.assertEqual(original_goal["target_pct"], 80)
        self.assertEqual(original_goal["assignment_generation"], 0)

    async def test_legacy_goal_without_generation_remains_compatible(self):
        self.ev.options["goals"]["charger-a"] = {
            "assignment": "vehicle", "target_pct": 75, "max_kw": 6,
            "capacity_kwh": 40, "efficiency_pct": 90, "strategy": "asap",
            "required": False, "departure": "", "confirmed_at": "legacy-session",
        }
        draft = controls.get_draft(self.hass, self.first)
        self.assertEqual(draft["target_pct"], 75)
        self.assertEqual(draft["strategy"], "asap")
        self.assertNotIn("confirmed_at", draft)

    async def test_v032_goal_is_generation_zero_and_cannot_override_new_profile(self):
        from datetime import datetime, timedelta, timezone
        # A v0.3.2-style goal has an assignment but no assignment generation.
        self.ev.options["goals"]["charger-a"] = {
            "assignment": "vehicle", "target_pct": 80, "max_kw": 7.2,
            "capacity_kwh": 40, "efficiency_pct": 90, "strategy": "economic",
            "required": False, "departure": "", "confirmed_at": "old-session",
            "confirmation_basis": "manual_estimate", "manual_soc": 43,
        }
        self.assertNotIn("assignment_generation", self.ev.options["goals"]["charger-a"])

        await self.store.async_assign("charger-b", "vehicle")
        controls.get_draft(self.hass, self.second)
        controls.set_draft(self.hass, "charger-b", "target_pct", 90)
        controls.set_draft(self.hass, "charger-b", "strategy", "finish_by")
        departure = (datetime.now(timezone.utc) + timedelta(hours=2)).replace(microsecond=0)
        controls.set_draft(self.hass, "charger-b", "departure", departure.isoformat())
        await controls.confirm_goal(self.hass, self.second)
        latest_profile = self.ev.options["profiles"]["vehicle"]

        await self.store.async_assign("charger-a", "vehicle")
        draft = controls.get_draft(self.hass, self.first)

        self.assertEqual(draft["assignment_generation"], 2)
        self.assertEqual(draft["target_pct"], latest_profile["target_pct"])
        self.assertEqual(draft["target_pct"], 90)
        self.assertEqual(draft["strategy"], "finish_by")
        self.assertEqual(draft["departure_clock"], latest_profile["departure_clock"])
        self.assertIsNotNone(draft["departure"])
        for session_key in ("confirmed_at", "manual_soc", "confirmation_basis"):
            self.assertNotIn(session_key, draft)
        self.assertEqual(self.ev.options["goals"]["charger-a"]["target_pct"], 80)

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
