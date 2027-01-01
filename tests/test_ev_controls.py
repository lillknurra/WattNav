"""Dashboard goal confirmation keeps only validated vehicle-scoped settings."""
import asyncio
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


def permission_stubs():
    permissions = types.ModuleType("homeassistant.auth.permissions.const")
    permissions.POLICY_CONTROL = "control"
    exceptions = types.ModuleType("homeassistant.exceptions")
    exceptions.Unauthorized = type("PermissionDenied", (Exception,), {})
    exceptions.UnknownUser = type("UnknownUser", (Exception,), {})
    return {
        "homeassistant": types.ModuleType("homeassistant"),
        "homeassistant.auth": types.ModuleType("homeassistant.auth"),
        "homeassistant.auth.permissions": types.ModuleType("homeassistant.auth.permissions"),
        "homeassistant.auth.permissions.const": permissions,
        "homeassistant.exceptions": exceptions,
    }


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


class WaitingLock:
    """Deterministically pause an options update before its commit section."""

    def __init__(self):
        self.waiting = asyncio.Event()
        self.release = asyncio.Event()

    async def __aenter__(self):
        self.waiting.set()
        await self.release.wait()

    async def __aexit__(self, *_):
        return False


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
        self.assertNotIn("manual_soc", controls.draft_for(self.hass, "charger-a"))
        self.assertNotIn("guest_amount", controls.draft_for(self.hass, "charger-a"))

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

    async def test_guest_asap_confirmation_does_not_send_or_require_a_need_amount(self):
        await self.store.async_assign("charger-b", "guest")
        controls.get_draft(self.hass, self.second)
        controls.set_draft(self.hass, "charger-b", "strategy", "asap")
        controls.set_draft(self.hass, "charger-b", "guest_amount", None)

        await controls.confirm_goal(self.hass, self.second)

        goal = self.ev.options["goals"]["charger-b"]
        self.assertEqual(goal["strategy"], "asap")
        self.assertEqual(goal["confirmation_basis"], "open_ended_asap")
        self.assertNotIn("guest_amount", goal)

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

    async def test_assignment_bound_draft_rejects_a_queued_old_generation(self):
        from offline_wattnav_ev_controls.energy.frontend_services import async_apply_ev_control

        calls = []

        class DraftControl:
            entity_id = "number.wattnav_charger_a_target"
            charger = self.first

            async def async_set_native_value(inner, value, expected):
                calls.append((value, expected))
                controls.set_draft(self.hass, "charger-a", "target_pct", value, expected)

            def async_write_ha_state(inner):
                return None

        self.hass.data.setdefault("wattnav.control_entities", {})["charger-a"] = [DraftControl()]
        old_assignment = {"id": "vehicle", "generation": 0}
        await self.store.async_assign("charger-a", "unassigned")
        await self.store.async_assign("charger-a", "vehicle")

        call = types.SimpleNamespace(hass=self.hass, data={
            "entity_id": "number.wattnav_charger_a_target", "action": "set_value",
            "value": 76, "assignment_id": old_assignment["id"],
            "assignment_generation": old_assignment["generation"],
        }, context=types.SimpleNamespace(user_id="synthetic-user"))
        self.hass.auth = types.SimpleNamespace(async_get_user=AsyncMock(return_value=
            types.SimpleNamespace(permissions=types.SimpleNamespace(
                check_entity=lambda _entity_id, _permission: True))))
        with patch.dict(sys.modules, permission_stubs()):
            with self.assertRaisesRegex(ValueError, "WATTNAV_CONTROL:assignment_changed"):
                await async_apply_ev_control(call)
        self.assertEqual(calls, [])
        self.assertEqual(self.store.assignment("charger-a").generation, 2)

    async def test_assignment_bound_service_dispatches_only_registered_wattnav_entities(self):
        from offline_wattnav_ev_controls.energy.frontend_services import async_apply_ev_control

        calls = []

        class DraftControl:
            entity_id = "number.wattnav_charger_a_target"
            charger = self.first

            async def async_set_native_value(inner, value, expected):
                calls.append((value, expected))
                controls.set_draft(self.hass, "charger-a", "target_pct", value, expected)

            def async_write_ha_state(inner):
                return None

        self.hass.data.setdefault("wattnav.control_entities", {})["charger-a"] = [DraftControl()]
        base = {"action": "set_value", "value": 76,
                "assignment_id": "vehicle", "assignment_generation": 0}
        valid = types.SimpleNamespace(hass=self.hass, data={
            **base, "entity_id": "number.wattnav_charger_a_target"},
            context=types.SimpleNamespace(user_id="synthetic-user"))
        self.hass.auth = types.SimpleNamespace(async_get_user=AsyncMock(return_value=
            types.SimpleNamespace(permissions=types.SimpleNamespace(
                check_entity=lambda _entity_id, _permission: True))))
        with patch.dict(sys.modules, permission_stubs()):
            await async_apply_ev_control(valid)
        self.assertEqual(calls, [(76, {"id": "vehicle", "generation": 0})])
        self.assertEqual(controls.get_draft(self.hass, self.first)["target_pct"], 76)

        external = types.SimpleNamespace(hass=self.hass, data={
            **base, "entity_id": "number.external_target"},
            context=types.SimpleNamespace(user_id="synthetic-user"))
        with self.assertRaisesRegex(ValueError, "WATTNAV_CONTROL:invalid_input"):
            await async_apply_ev_control(external)

    async def test_assignment_bound_service_preserves_entity_control_permissions(self):
        from offline_wattnav_ev_controls.energy.frontend_services import async_apply_ev_control

        class PermissionDenied(Exception):
            def __init__(self, **kwargs):
                self.details = kwargs

        const = types.ModuleType("homeassistant.auth.permissions.const")
        const.POLICY_CONTROL = "control"
        exceptions = types.ModuleType("homeassistant.exceptions")
        exceptions.Unauthorized = PermissionDenied
        exceptions.UnknownUser = PermissionDenied
        modules = {
            "homeassistant": types.ModuleType("homeassistant"),
            "homeassistant.auth": types.ModuleType("homeassistant.auth"),
            "homeassistant.auth.permissions": types.ModuleType("homeassistant.auth.permissions"),
            "homeassistant.auth.permissions.const": const,
            "homeassistant.exceptions": exceptions,
        }
        control = types.SimpleNamespace(entity_id="number.wattnav_charger_a_target",
                                        charger=self.first)
        self.hass.data.setdefault("wattnav.control_entities", {})["charger-a"] = [control]
        self.hass.auth = types.SimpleNamespace(async_get_user=AsyncMock(return_value=
            types.SimpleNamespace(permissions=types.SimpleNamespace(
                check_entity=lambda entity_id, permission: False))))
        call = types.SimpleNamespace(hass=self.hass,
            context=types.SimpleNamespace(user_id="synthetic-user"), data={
                "entity_id": control.entity_id, "action": "set_value", "value": 76,
                "assignment_id": "vehicle", "assignment_generation": 0,
            })

        with patch.dict(sys.modules, modules):
            with self.assertRaisesRegex(ValueError, "WATTNAV_CONTROL:permission_denied") as raised:
                await async_apply_ev_control(call)
        self.assertIsInstance(raised.exception.__cause__, PermissionDenied)
        self.hass.auth.async_get_user.reset_mock()
        call.context.user_id = None
        with patch.dict(sys.modules, modules):
            with self.assertRaisesRegex(ValueError, "WATTNAV_CONTROL:permission_denied"):
                await async_apply_ev_control(call)
        self.hass.auth.async_get_user.assert_not_awaited()

    def test_dashboard_service_registration_is_idempotent(self):
        from offline_wattnav_ev_controls.energy.frontend_services import (
            SERVICE_APPLY_EV_CONTROL, async_register_frontend_services,
        )
        registered = {}

        class Services:
            def has_service(inner, domain, name):
                return (domain, name) in registered

            def async_register(inner, domain, name, handler):
                registered[(domain, name)] = handler

        hass = types.SimpleNamespace(services=Services())
        async_register_frontend_services(hass)
        async_register_frontend_services(hass)
        self.assertEqual(list(registered), [("wattnav", SERVICE_APPLY_EV_CONTROL)])

    async def test_goal_and_profile_actions_reject_stale_generation_before_mutation(self):
        old_assignment = {"id": "vehicle", "generation": 0}
        controls.set_draft(self.hass, "charger-a", "target_pct", 72)
        await self.store.async_assign("charger-a", "unassigned")
        await self.store.async_assign("charger-a", "vehicle")

        with self.assertRaisesRegex(ValueError, "assignment_changed"):
            await controls.confirm_goal(self.hass, self.first, old_assignment)
        with self.assertRaisesRegex(ValueError, "assignment_changed"):
            await controls.save_profile(self.hass, self.first, old_assignment)
        with self.assertRaisesRegex(ValueError, "assignment_changed"):
            await controls.remove_goal(self.hass, "charger-a", old_assignment)
        self.assertNotIn("charger-a", self.ev.options["goals"])
        self.assertEqual(self.ev.options["profiles"]["vehicle"]["target_pct"], 80)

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

    def pause_planning_refresh(self):
        started = asyncio.Event()
        release = asyncio.Event()

        async def refresh():
            started.set()
            await release.wait()

        self.ev.runtime_data = types.SimpleNamespace(async_request_refresh=refresh)
        return started, release

    def add_second_vehicle(self):
        from datetime import datetime, timezone
        seen = datetime.now(timezone.utc)
        vehicle = entry("vehicle-b", "volkswagen", title="Synthetic vehicle B",
                        snapshot=Snapshot("data_received", readings={
                            "soc": Reading(55, seen, "field_timestamp"),
                            "target_soc": Reading(100, seen, "field_timestamp"),
                        }))
        self.entries.append(vehicle)
        return vehicle

    async def test_delayed_remove_does_not_clear_new_vehicle_draft(self):
        self.add_second_vehicle()
        self.ev.options["goals"]["charger-a"] = {"assignment": "vehicle"}
        controls.set_draft(self.hass, "charger-a", "target_pct", 78)
        started, release = self.pause_planning_refresh()

        operation = asyncio.create_task(controls.remove_goal(self.hass, "charger-a"))
        await started.wait()
        await self.store.async_assign("charger-a", "vehicle-b")
        controls.set_draft(self.hass, "charger-a", "target_pct", 92)
        controls.set_draft(self.hass, "charger-a", "manual_soc", 61)
        release.set()
        await operation

        draft = controls.draft_for(self.hass, "charger-a")
        self.assertEqual(draft["_assignment"], "vehicle-b")
        self.assertEqual(draft["_assignment_generation"], 1)
        self.assertEqual(draft["target_pct"], 92)
        self.assertEqual(draft["manual_soc"], 61)
        self.assertNotIn("charger-a", self.ev.options["goals"])

    async def test_delayed_confirm_preserves_new_vehicle_session_values(self):
        self.add_second_vehicle()
        controls.set_draft(self.hass, "charger-a", "target_pct", 75)
        controls.set_draft(self.hass, "charger-a", "manual_soc", 44)
        started, release = self.pause_planning_refresh()

        operation = asyncio.create_task(controls.confirm_goal(self.hass, self.first))
        await started.wait()
        await self.store.async_assign("charger-a", "vehicle-b")
        controls.set_draft(self.hass, "charger-a", "target_pct", 92)
        controls.set_draft(self.hass, "charger-a", "manual_soc", 61)
        controls.set_draft(self.hass, "charger-a", "guest_amount", 11)
        release.set()
        await operation

        draft = controls.draft_for(self.hass, "charger-a")
        self.assertEqual(draft["_assignment"], "vehicle-b")
        self.assertEqual(draft["_assignment_generation"], 1)
        self.assertEqual(draft["target_pct"], 92)
        self.assertEqual(draft["manual_soc"], 61)
        self.assertEqual(draft["guest_amount"], 11)
        self.assertEqual(self.ev.options["goals"]["charger-a"]["assignment"], "vehicle")

    async def test_assignment_change_while_confirmation_waits_for_commit_is_rejected(self):
        controls.set_draft(self.hass, "charger-a", "target_pct", 75)
        before_profile = deepcopy(self.ev.options["profiles"]["vehicle"])
        lock = WaitingLock()
        self.hass.data.setdefault("wattnav.options_locks", {})["ev"] = lock
        operation = asyncio.create_task(controls.confirm_goal(
            self.hass, self.first, {"id": "vehicle", "generation": 0}))
        await lock.waiting.wait()
        await self.store.async_assign("charger-a", "unassigned")
        lock.release.set()
        with self.assertRaisesRegex(ValueError, "assignment_changed"):
            await operation
        self.assertNotIn("charger-a", self.ev.options["goals"])
        self.assertEqual(self.ev.options["profiles"]["vehicle"], before_profile)

    async def test_new_same_generation_input_survives_delayed_remove(self):
        self.ev.options["goals"]["charger-a"] = {"assignment": "vehicle"}
        controls.set_draft(self.hass, "charger-a", "target_pct", 78)
        lock = WaitingLock()
        self.hass.data.setdefault("wattnav.options_locks", {})["ev"] = lock

        operation = asyncio.create_task(controls.remove_goal(self.hass, "charger-a"))
        await lock.waiting.wait()
        controls.set_draft(self.hass, "charger-a", "target_pct", 92)
        controls.set_draft(self.hass, "charger-a", "manual_soc", 61)
        lock.release.set()
        await operation

        draft = controls.draft_for(self.hass, "charger-a")
        self.assertEqual(draft["target_pct"], 92)
        self.assertEqual(draft["manual_soc"], 61)
        self.assertNotIn("charger-a", self.ev.options["goals"])

    async def test_new_same_generation_session_input_survives_delayed_confirm(self):
        controls.set_draft(self.hass, "charger-a", "target_pct", 75)
        controls.set_draft(self.hass, "charger-a", "manual_soc", 44)
        lock = WaitingLock()
        self.hass.data.setdefault("wattnav.options_locks", {})["ev"] = lock

        operation = asyncio.create_task(controls.confirm_goal(self.hass, self.first))
        await lock.waiting.wait()
        controls.set_draft(self.hass, "charger-a", "manual_soc", 61)
        controls.set_draft(self.hass, "charger-a", "guest_amount", 11)
        lock.release.set()
        await operation

        draft = controls.draft_for(self.hass, "charger-a")
        self.assertEqual(draft["manual_soc"], 61)
        self.assertEqual(draft["guest_amount"], 11)
        self.assertEqual(self.ev.options["goals"]["charger-a"]["target_pct"], 75)

    async def test_assignment_away_and_back_preserves_new_generation_draft(self):
        self.ev.options["goals"]["charger-a"] = {"assignment": "vehicle"}
        controls.set_draft(self.hass, "charger-a", "target_pct", 78)
        lock = WaitingLock()
        self.hass.data.setdefault("wattnav.options_locks", {})["ev"] = lock

        operation = asyncio.create_task(controls.remove_goal(self.hass, "charger-a"))
        await lock.waiting.wait()
        await self.store.async_assign("charger-a", "unassigned")
        await self.store.async_assign("charger-a", "vehicle")
        controls.set_draft(self.hass, "charger-a", "target_pct", 92)
        lock.release.set()
        with self.assertRaisesRegex(ValueError, "assignment_changed"):
            await operation

        self.assertEqual(self.store.assignment("charger-a").generation, 2)
        draft = controls.draft_for(self.hass, "charger-a")
        self.assertEqual(draft["_assignment_generation"], 2)
        self.assertEqual(draft["target_pct"], 92)
        self.assertIn("charger-a", self.ev.options["goals"])

    async def test_failed_options_update_does_not_clear_remove_draft(self):
        self.ev.options["goals"]["charger-a"] = {"assignment": "vehicle"}
        controls.set_draft(self.hass, "charger-a", "target_pct", 92)
        controls.set_draft(self.hass, "charger-a", "manual_soc", 61)

        def fail_update(*_args, **_kwargs):
            raise RuntimeError("synthetic options write failure")

        self.hass.config_entries.async_update_entry = fail_update
        with self.assertRaisesRegex(RuntimeError, "synthetic options write failure"):
            await controls.remove_goal(self.hass, "charger-a")

        draft = controls.draft_for(self.hass, "charger-a")
        self.assertEqual(draft["target_pct"], 92)
        self.assertEqual(draft["manual_soc"], 61)

    async def test_successful_remove_clears_unchanged_draft(self):
        self.ev.options["goals"]["charger-a"] = {"assignment": "vehicle"}
        controls.set_draft(self.hass, "charger-a", "target_pct", 92)
        controls.set_draft(self.hass, "charger-a", "manual_soc", 61)

        await controls.remove_goal(self.hass, "charger-a")

        self.assertEqual(controls.draft_for(self.hass, "charger-a"), {})
        self.assertNotIn("charger-a", self.ev.options["goals"])

    async def test_failed_confirmation_does_not_clear_session_draft(self):
        controls.set_draft(self.hass, "charger-a", "target_pct", 75)
        controls.set_draft(self.hass, "charger-a", "manual_soc", 44)

        def fail_update(*_args, **_kwargs):
            raise RuntimeError("synthetic options write failure")

        self.hass.config_entries.async_update_entry = fail_update
        with self.assertRaisesRegex(RuntimeError, "synthetic options write failure"):
            await controls.confirm_goal(self.hass, self.first)

        draft = controls.draft_for(self.hass, "charger-a")
        self.assertEqual(draft["manual_soc"], 44)
        self.assertNotIn("charger-a", self.ev.options["goals"])

    async def test_time_only_deadline_dispatch_preserves_assignment_guard(self):
        from offline_wattnav_ev_controls.energy.frontend_services import async_apply_ev_control

        calls = []

        class DeadlineControl:
            entity_id = "datetime.wattnav_charger_a_deadline"
            charger = self.first

            async def async_set_time(inner, value, expected):
                calls.append((value, expected))

            def async_write_ha_state(inner):
                return None

        control = DeadlineControl()
        self.hass.data.setdefault("wattnav.control_entities", {})["charger-a"] = [control]
        self.hass.auth = types.SimpleNamespace(async_get_user=AsyncMock(return_value=
            types.SimpleNamespace(permissions=types.SimpleNamespace(
                check_entity=lambda _entity_id, _permission: True))))
        expected = {"id": "vehicle", "generation": 0}
        call = types.SimpleNamespace(hass=self.hass,
            context=types.SimpleNamespace(user_id="synthetic-user"), data={
                "entity_id": control.entity_id, "action": "set_value", "time": "08:15",
                "assignment_id": expected["id"],
                "assignment_generation": expected["generation"],
            })

        with patch.dict(sys.modules, permission_stubs()):
            await async_apply_ev_control(call)

        self.assertEqual(calls, [("08:15", expected)])

    async def test_goal_rejection_reason_survives_actual_frontend_service_dispatch(self):
        from offline_wattnav_ev_controls.energy.frontend_services import async_apply_ev_control

        class ConfirmControl:
            entity_id = "button.wattnav_charger_a_confirm"
            charger = self.first

            async def async_press(inner, expected):
                await controls.confirm_goal(self.hass, self.first, expected)

            def async_write_ha_state(inner):
                return None

        control = ConfirmControl()
        self.hass.data.setdefault("wattnav.control_entities", {})["charger-a"] = [control]
        self.hass.auth = types.SimpleNamespace(async_get_user=AsyncMock(return_value=
            types.SimpleNamespace(permissions=types.SimpleNamespace(
                check_entity=lambda _entity_id, _permission: True))))

        def call(expected):
            return types.SimpleNamespace(hass=self.hass,
                context=types.SimpleNamespace(user_id="synthetic-user"), data={
                    "entity_id": control.entity_id, "action": "press",
                    "assignment_id": expected["id"],
                    "assignment_generation": expected["generation"],
                })

        with patch.dict(sys.modules, permission_stubs()):
            await self.store.async_assign("charger-a", "unassigned")
            unassigned = {"id": "unassigned", "generation": 1}
            with self.assertRaisesRegex(ValueError, "WATTNAV_CONTROL:missing_assignment"):
                await async_apply_ev_control(call(unassigned))
            self.assertNotIn("charger-a", self.ev.options["goals"])

            await self.store.async_assign("charger-a", "vehicle")
            current = {"id": "vehicle", "generation": 2}
            with self.assertRaisesRegex(ValueError, "WATTNAV_CONTROL:missing_capacity"):
                controls.set_draft(self.hass, "charger-a", "capacity_kwh", None, current)
                await async_apply_ev_control(call(current))
            self.assertNotIn("charger-a", self.ev.options["goals"])

            from datetime import datetime, timezone
            now = datetime.now(timezone.utc)
            controls.set_draft(self.hass, "charger-a", "capacity_kwh", 40, current)
            self.first.runtime_data.data = ChargerSnapshot({
                "status": Observation("disconnected", now),
                "pilot": Observation("a", now), "online": Observation(True, now),
                "power_kw": Observation(0, now),
            }, now, True, True)
            with self.assertRaisesRegex(ValueError, "WATTNAV_CONTROL:vehicle_not_connected"):
                await async_apply_ev_control(call(current))

            self.first.runtime_data.data = None
            with self.assertRaisesRegex(ValueError, "WATTNAV_CONTROL:connection_unknown"):
                await async_apply_ev_control(call(current))

            self.first.runtime_data.data = ChargerSnapshot({
                "status": Observation("awaiting_start", now),
                "pilot": Observation("b", now), "online": Observation(True, now),
                "power_kw": Observation(0, now),
            }, now, True, True)
            vehicle_snapshot = self.vehicle.runtime_data.data
            self.vehicle.runtime_data.data = None
            controls.set_draft(self.hass, "charger-a", "manual_soc", None, current)
            with self.assertRaisesRegex(ValueError, "WATTNAV_CONTROL:missing_soc"):
                await async_apply_ev_control(call(current))

            self.vehicle.runtime_data.data = vehicle_snapshot
            controls.set_draft(self.hass, "charger-a", "strategy", "finish_by", current)
            controls.set_draft(self.hass, "charger-a", "departure", None, current)
            with self.assertRaisesRegex(ValueError, "WATTNAV_CONTROL:missing_deadline"):
                await async_apply_ev_control(call(current))

            async def fail_local(_expected):
                raise RuntimeError("synthetic private detail")
            control.async_press = fail_local
            with self.assertRaisesRegex(ValueError, "WATTNAV_CONTROL:service_failure"):
                await async_apply_ev_control(call(current))

            with self.assertRaisesRegex(ValueError, "WATTNAV_CONTROL:assignment_changed"):
                await async_apply_ev_control(call({"id": "vehicle", "generation": 0}))


if __name__ == "__main__":
    unittest.main()
