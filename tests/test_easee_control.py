"""Offline safety tests for opt-in Easee action routing; no physical HA calls."""
from datetime import datetime, timedelta, timezone
import importlib
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import AsyncMock, Mock, call, patch

ROOT = Path(__file__).resolve().parents[1] / "custom_components/wattnav"
package = types.ModuleType("offline_wattnav_easee_control")
package.__path__ = [str(ROOT)]
sys.modules[package.__name__] = package
REGISTRY = types.ModuleType("homeassistant.helpers.entity_registry")
HOMEASSISTANT = types.ModuleType("homeassistant")
HELPERS = types.ModuleType("homeassistant.helpers")
EVENT = types.ModuleType("homeassistant.helpers.event")
EVENT.async_track_point_in_utc_time = Mock(return_value=lambda: None)
HELPERS.entity_registry = REGISTRY
HA_MODULES = {"homeassistant": HOMEASSISTANT, "homeassistant.helpers": HELPERS,
              "homeassistant.helpers.event": EVENT,
              "homeassistant.helpers.entity_registry": REGISTRY}


def load_control():
    with patch.dict(sys.modules, {
        **HA_MODULES,
    }):
        return importlib.import_module(package.__name__ + ".energy.easee_control")


control = load_control()
model = importlib.import_module(package.__name__ + ".providers.easee.model")


class EaseeControlTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.now = datetime.now(timezone.utc)
        self.start_action = [{"action": "easee.start_charging",
                              "target": {"entity_id": "switch.charger"}}]
        self.stop_action = [{"action": "easee.stop_charging",
                             "target": {"entity_id": "switch.charger"}}]

    def snapshot(self, status="awaiting_start", power=0, seen=None, pilot="b"):
        seen = seen or self.now
        values = {"status": status, "power_kw": power, "pilot": pilot, "online": True}
        return model.ChargerSnapshot({key: model.Observation(value, seen)
                                      for key, value in values.items()},
                                     seen, online_required=True, pilot_required=True)

    def make_hass(self, charger):
        hass = types.SimpleNamespace(
            data={},
            config_entries=types.SimpleNamespace(async_entries=lambda _domain: [charger]),
            services=types.SimpleNamespace(async_call=AsyncMock(),
                                           has_service=lambda _domain, _service: True),
            async_create_task=lambda task: task,
        )
        entity_registry = types.SimpleNamespace(
            async_get=lambda _hass: types.SimpleNamespace(async_get=lambda _entity_id:
                types.SimpleNamespace(device_id="easee-device")))
        REGISTRY.async_get = entity_registry.async_get
        return hass

    def charger(self, snapshot=None, actions=None):
        return types.SimpleNamespace(
            entry_id="charger-1", data={"provider": "easee", "source_device": "easee-device"},
            options={control.CONTROL_ACTIONS: actions or {"start": self.start_action,
                                                         "stop": self.stop_action}},
            disabled_by=None,
            runtime_data=types.SimpleNamespace(data=snapshot or self.snapshot()),
        )

    def test_only_one_direct_target_service_action_is_accepted(self):
        self.assertEqual(control.direct_action(self.start_action),
                         ("easee", "start_charging", "switch.charger"))
        invalid = [
            [],
            [*self.start_action, *self.stop_action],
            [{"action": "script.turn_on", "target": {"entity_id": "script.start"}}],
            [{"action": "easee.start_charging", "target": {
                "entity_id": ["switch.charger", "switch.other"]}}],
            [{"action": "easee.start_charging", "target": {"entity_id": "switch.charger"},
              "data": {"minutes": 10}}],
            [{"action": "{{ states('input_text.action') }}",
              "target": {"entity_id": "switch.charger"}}],
        ]
        for action in invalid:
            with self.subTest(action=action), self.assertRaises(ValueError):
                control.direct_action(action)

    def test_action_must_be_registered_on_same_charger_device(self):
        charger = self.charger()
        hass = self.make_hass(charger)
        with patch.dict(sys.modules, HA_MODULES):
            self.assertEqual(control.validate_direct_action(hass, charger, self.start_action),
                             {"domain": "easee", "service": "start_charging",
                              "entity_id": "switch.charger"})
            REGISTRY.async_get = lambda _hass: types.SimpleNamespace(
                async_get=lambda _entity_id: types.SimpleNamespace(device_id="other-device"))
            with self.assertRaises(ValueError):
                control.validate_direct_action(hass, charger, self.start_action)

    def test_current_feedback_requires_recent_paired_status_and_power(self):
        self.assertEqual(control.current_feedback(self.snapshot(), self.now), "idle")
        self.assertEqual(control.current_feedback(
            self.snapshot("charging", 3.2), self.now), "charging")
        self.assertEqual(control.current_feedback(
            self.snapshot("disconnected", 0, pilot="a"), self.now), "disconnected")
        self.assertEqual(control.current_feedback(
            self.snapshot(seen=self.now - timedelta(minutes=11)), self.now), "unknown")
        offline = model.ChargerSnapshot({
            "status": model.Observation("awaiting_start", self.now),
            "power_kw": model.Observation(0, self.now),
            "pilot": model.Observation("b", self.now),
            "online": model.Observation(False, self.now),
        }, self.now, True, True)
        self.assertEqual(control.current_feedback(offline, self.now), "unknown")
        missing_power = model.ChargerSnapshot({
            "status": model.Observation("awaiting_start", self.now),
            "pilot": model.Observation("b", self.now)}, self.now, True, True)
        self.assertEqual(control.current_feedback(missing_power, self.now), "unknown")
        mismatched = self.snapshot("awaiting_start", 0, pilot="a")
        self.assertEqual(control.current_feedback(mismatched, self.now), "disconnected")

    async def test_dispatch_is_opt_in_routes_one_action_and_does_not_retry(self):
        charger = self.charger()
        plan_entry = types.SimpleNamespace(options={control.CONTROL_ENABLED: True})
        hass = self.make_hass(charger)
        hass.config_entries.async_entries = lambda _domain: [charger] if _domain == "wattnav" else []
        controller = control.EaseePlanController(hass, plan_entry)
        with patch.dict(sys.modules, HA_MODULES):
            await controller._async_apply("charger-1", True, self.now)
        hass.services.async_call.assert_awaited_once_with(
            "easee", "start_charging", {"entity_id": "switch.charger"}, blocking=True)
        self.assertEqual(hass.data[control.CONTROL_STATE_DATA]["charger-1"]["status"],
                         "request_sent")
        with patch.dict(sys.modules, HA_MODULES):
            await controller._async_apply("charger-1", True, self.now)
        self.assertEqual(hass.services.async_call.await_count, 1)

    async def test_plan_quarters_dispatch_the_matching_start_and_stop_actions(self):
        class FrozenDateTime(datetime):
            current = None

            @classmethod
            def now(cls, tz=None):
                return cls.current

        start = self.now.replace(minute=(self.now.minute // 15) * 15,
                                 second=0, microsecond=0)
        start_slot = start + timedelta(minutes=15)
        stop_slot = start + timedelta(minutes=30)
        FrozenDateTime.current = start
        charger = self.charger(self.snapshot(seen=start_slot))
        hass = self.make_hass(charger)
        plan_entry = types.SimpleNamespace(options={control.CONTROL_ENABLED: True})
        hass.config_entries.async_entries = lambda _domain: [charger] if _domain == "wattnav" else []
        controller = control.EaseePlanController(hass, plan_entry)
        plan = types.SimpleNamespace(
            checked_at=start,
            details=({"charger_id": "charger-1", "alias": "EV 1"},),
            result=types.SimpleNamespace(
                usable_price_slots=2,
                allocations=(types.SimpleNamespace(alias="EV 1", start=start_slot),)),
            prices=types.SimpleNamespace(slots=(
                types.SimpleNamespace(start=start_slot, interval=object()),
                types.SimpleNamespace(start=stop_slot, interval=object()),
            )),
        )

        with patch.object(control, "datetime", FrozenDateTime), patch.dict(sys.modules, HA_MODULES):
            await controller.async_set_plan(plan)
            self.assertTrue(controller.schedule[start_slot]["charger-1"])
            self.assertFalse(controller.schedule[stop_slot]["charger-1"])

            FrozenDateTime.current = start_slot
            await controller.async_dispatch_slot(start_slot)
            FrozenDateTime.current = stop_slot
            charger.runtime_data.data = self.snapshot("charging", 2, seen=stop_slot)
            await controller.async_dispatch_slot(stop_slot)
            await controller.close()

        self.assertEqual(hass.services.async_call.await_args_list, [
            call("easee", "start_charging", {"entity_id": "switch.charger"}, blocking=True),
            call("easee", "stop_charging", {"entity_id": "switch.charger"}, blocking=True),
        ])

    async def test_disabled_missing_action_or_unknown_feedback_never_calls_service(self):
        for enabled, actions, snapshot in (
            (False, {"start": self.start_action, "stop": self.stop_action}, self.snapshot()),
            (True, {"stop": self.stop_action}, self.snapshot()),
            (True, {"start": self.start_action, "stop": self.stop_action},
             self.snapshot(seen=self.now - timedelta(minutes=11))),
            (True, {"start": self.start_action, "stop": self.stop_action},
             self.snapshot("disconnected", 0, pilot="a")),
            (True, {"start": self.start_action, "stop": self.stop_action},
             self.snapshot("awaiting_start", 0, pilot="a")),
        ):
            with self.subTest(enabled=enabled, actions=actions, snapshot=snapshot):
                charger = self.charger(snapshot, actions)
                hass = self.make_hass(charger)
                plan_entry = types.SimpleNamespace(options={control.CONTROL_ENABLED: enabled})
                controller = control.EaseePlanController(hass, plan_entry)
                with patch.dict(sys.modules, HA_MODULES):
                    await controller._async_apply("charger-1", True, self.now)
                hass.services.async_call.assert_not_awaited()

    async def test_service_failure_is_reported_without_retry(self):
        charger = self.charger()
        hass = self.make_hass(charger)
        hass.services.async_call.side_effect = RuntimeError("synthetic failure")
        controller = control.EaseePlanController(
            hass, types.SimpleNamespace(options={control.CONTROL_ENABLED: True}))
        with patch.dict(sys.modules, HA_MODULES):
            await controller._async_apply("charger-1", True, self.now)
            await controller._async_apply("charger-1", True, self.now)
        self.assertEqual(hass.services.async_call.await_count, 1)
        self.assertEqual(hass.data[control.CONTROL_STATE_DATA]["charger-1"]["status"],
                         "feedback_unconfirmed")

    def test_mismatch_feedback_can_recover_when_observation_matches(self):
        charger = self.charger()
        hass = self.make_hass(charger)
        controller = control.EaseePlanController(
            hass, types.SimpleNamespace(options={control.CONTROL_ENABLED: True}))
        hass.data[control.CONTROL_STATE_DATA] = {"charger-1": {
            "status": "feedback_mismatch", "desired": True,
            "observed": "idle", "requested_at": (self.now - timedelta(minutes=3)).isoformat()}}
        controller.async_refresh_feedback("charger-1", self.snapshot("charging", 2))
        self.assertEqual(hass.data[control.CONTROL_STATE_DATA]["charger-1"]["status"],
                         "start_observed")

    async def test_plan_replacement_preserves_active_quarter_and_schedules_stop_on_gap(self):
        charger = self.charger()
        hass = self.make_hass(charger)
        controller = control.EaseePlanController(
            hass, types.SimpleNamespace(options={control.CONTROL_ENABLED: True}))
        current = control._slot_start(datetime.now(timezone.utc))
        controller.schedule[current] = {"charger-1": True}
        checked = datetime.now(timezone.utc)
        next_slot = checked.replace(minute=(checked.minute // 15 + 1) * 15 % 60,
                                    second=0, microsecond=0)
        if checked.minute // 15 == 3:
            next_slot = next_slot.replace(hour=(checked.hour + 1) % 24)
        snapshot = types.SimpleNamespace(checked_at=checked, details=(), result=None, prices=None)
        await controller.async_set_plan(snapshot)
        self.assertTrue(controller.schedule[current]["charger-1"])
        self.assertFalse(controller.schedule[next_slot]["charger-1"])
        await controller.close()

    async def test_unpriced_quarter_and_plan_horizon_schedule_stop(self):
        charger = self.charger()
        hass = self.make_hass(charger)
        controller = control.EaseePlanController(
            hass, types.SimpleNamespace(options={control.CONTROL_ENABLED: True}))
        checked = datetime.now(timezone.utc)
        first_future = checked.replace(minute=(checked.minute // 15 + 1) * 15 % 60,
                                       second=0, microsecond=0)
        if checked.minute // 15 == 3:
            first_future = first_future.replace(hour=(checked.hour + 1) % 24)
        last_slot = first_future + timedelta(minutes=15)
        result = types.SimpleNamespace(usable_price_slots=1, allocations=[])
        prices = types.SimpleNamespace(slots=[
            types.SimpleNamespace(start=first_future, interval=None),
            types.SimpleNamespace(start=last_slot, interval=object()),
        ])
        snapshot = types.SimpleNamespace(checked_at=checked, details=({"charger_id": "charger-1"},),
                                         result=result, prices=prices)
        await controller.async_set_plan(snapshot)
        self.assertFalse(controller.schedule[first_future]["charger-1"])
        self.assertFalse(controller.schedule[last_slot + timedelta(minutes=15)]["charger-1"])
        await controller.close()


if __name__ == "__main__":
    unittest.main()
