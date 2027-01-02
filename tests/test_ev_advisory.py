"""HA-independent adapter/regression cases; all data synthetic."""
import asyncio
import importlib
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1] / "custom_components/wattnav"
sys.path.insert(0, str(ROOT / "providers"))
package = types.ModuleType("offline_ev_advisory")
package.__path__ = [str(ROOT)]
sys.modules[package.__name__] = package

from offline_ev_advisory.energy.ev_inputs import (
    validate_settings, validate_goal, price_horizon, prepare_scenario, known_need, actual_ev_power,
    ChargeLimitError, GoalValidationError, local_departure, local_time_deadline)
from offline_ev_advisory.energy.ev_runtime import simulate, display_attributes, redacted
from offline_ev_advisory.providers.easee.model import (
    SOURCE_KEYS, ChargerSnapshot, Observation)
from offline_ev_advisory.providers.volkswagen.model import Snapshot, Reading
from volkswagen.client import Reader


class SyntheticDatasetClient:
    """Minimal dataset transport for exercising Reader.refresh end to end."""
    def __init__(self):
        self.datasets = []
        self.payloads = {}
        self.downloads = []

    async def async_get_metadata(self, _vin):
        return {"Identifier": "synthetic-id"}

    async def async_list_datasets(self, _vin, _identifier):
        return self.datasets

    async def async_download_dataset_raw(self, _vin, _identifier, name):
        self.downloads.append(name)
        return self.payloads[name]

    @staticmethod
    def parse_dataset_zip(payload, _name):
        return payload

UTC = timezone.utc
NOW = datetime(2027, 1, 15, 0, 0, tzinfo=UTC)


def entry(key, provider, data=None, options=None, snapshot=None):
    return types.SimpleNamespace(entry_id=key, title="Local " + key, data={"provider": provider, **(data or {})},
                                 options=options or {}, disabled_by=None,
                                 runtime_data=types.SimpleNamespace(last_update_success=True, data=snapshot))


def charger(key, vehicle="guest", plugged=True, seen=NOW):
    values = {"status": "awaiting_start" if plugged else "disconnected", "pilot": "b" if plugged else "a",
              "online": True, "power_kw": 0}
    snapshot = ChargerSnapshot({k: Observation(v, seen) for k, v in values.items()}, seen, True, True)
    return entry(key, "easee", options={"assignment": vehicle}, snapshot=snapshot)


def easee_observations(times, *, status="awaiting_authorization", power=0,
                       pilot="b", online=True, pilot_required=True,
                       online_required=True, changed_times=None):
    values = {"status": status, "power_kw": power}
    if pilot_required:
        values["pilot"] = pilot
    if online_required:
        values["online"] = online
    changed_times = changed_times or times
    return ChargerSnapshot({key: Observation(value, times.get(key, NOW),
                                              changed_times.get(key, NOW))
                            for key, value in values.items()},
                           max(times.values(), default=NOW), online_required, pilot_required)


def easee_entry(snapshot, assignment="V"):
    sources = {"pilot": "sensor.synthetic_pilot"}
    if snapshot is not None and not snapshot.pilot_required:
        sources = {}
    return entry("A", "easee", options={"assignment": assignment, "sources": sources},
                 snapshot=snapshot)


def vehicle(key, source="field_timestamp", measured_at=NOW, value=50,
            observed_at=None, reported_at=None, provider="volkswagen"):
    return entry(key, provider, snapshot=Snapshot("data_received", readings={
        "soc": Reading(value, measured_at, source, observed_at=observed_at,
                       reported_at=reported_at),
        "target_soc": Reading(80, measured_at, source)}))


def settings(fmt="explicit", site_kw=4):
    return validate_settings({"price_source": "sensor.synthetic", "price_area": "XX1", "price_format": fmt,
                              "site_kw": site_kw, "horizon_hours": 24}, "Europe/Stockholm")


def price_state(fmt="explicit", unit="SEK/kWh", observed=NOW, n=8, base=NOW):
    base = base.replace(minute=base.minute // 15 * 15, second=0, microsecond=0)
    if base < observed:
        base += timedelta(minutes=15)
    rows = []
    for i in range(n):
        start = base + timedelta(minutes=15*i)
        end = start + timedelta(minutes=15)
        row = {"start": start.isoformat(), "end": end.isoformat()}
        row.update({"spot_sek_kwh": i/10, "buy_sek_kwh": i/10 + 1} if fmt=="explicit" else {"value": i/10})
        rows.append(row)
    attrs = {"wattnav_prices": rows, "wattnav_price_unit": unit} if fmt=="explicit" else {
        "raw_today": rows, "raw_tomorrow": [], "unit_of_measurement": unit}
    return types.SimpleNamespace(state="0.5", attributes=attrs, last_reported=observed, last_updated=observed)


def guest_input(**kwargs):
    return {"confirm": True, "max_kw": 4, "guest_mode": "energy", "guest_amount": 3,
            "required": True, "departure": (NOW + timedelta(hours=2)).isoformat(), **kwargs}


def known_input(**kwargs):
    return {"confirm": True, "max_kw": 4, "capacity_kwh": 40, "efficiency_pct": 80,
            "target_pct": 60, "required": True, "departure": (NOW + timedelta(hours=2)).isoformat(), **kwargs}


class AdapterTests(unittest.TestCase):
    def test_easee_conflict_then_republished_old_connected_values_stays_paused(self):
        vehicle_entry = vehicle("V")
        initial = easee_entry(easee_observations({key: NOW for key in
            ("status", "power_kw", "pilot", "online")}))
        goal = validate_goal(known_input(), initial, [initial, vehicle_entry], NOW, True)
        invalidated, paused = set(), {}

        first = simulate([initial, vehicle_entry], {"A": goal}, settings(),
                         price_state(observed=NOW, base=NOW), NOW,
                         invalidated, paused=paused)
        self.assertTrue(any(a.alias == "EV 1" and a.kwh > 0 for a in first.result.allocations))

        conflict_at = NOW + timedelta(minutes=1)
        conflict_times = {key: conflict_at for key in ("status", "power_kw", "pilot", "online")}
        conflict = simulate([easee_entry(easee_observations(
            conflict_times, status="error", pilot="c")), vehicle_entry], {"A": goal}, settings(),
            price_state(observed=conflict_at, base=conflict_at), conflict_at,
            invalidated, paused=paused)
        self.assertEqual(conflict.details[0]["status"], "connection_paused")
        self.assertEqual(conflict.result.allocations, ())
        self.assertEqual(conflict.details[0]["confirmed_at"], goal["confirmed_at"])

        replay_at = conflict_at + timedelta(minutes=1)
        replay_times = {key: replay_at for key in conflict_times}
        replay = simulate([easee_entry(easee_observations(
            replay_times, changed_times=replay_times)), vehicle_entry], {"A": goal}, settings(),
            price_state(observed=replay_at, base=replay_at), replay_at,
            invalidated, paused=paused)
        self.assertEqual(replay.details[0]["status"], "connection_paused")
        self.assertEqual(replay.result.allocations, ())
        self.assertEqual(replay.details[0]["confirmed_at"], goal["confirmed_at"])

    def test_easee_old_pilot_status_keep_goal_planned_but_power_is_unknown(self):
        vehicle_entry = vehicle("V")
        initial_charger = easee_entry(easee_observations({key: NOW for key in
            ("status", "power_kw", "pilot", "online")}))
        goal = validate_goal(known_input(), initial_charger, [initial_charger, vehicle_entry], NOW, True)
        confirmed_at = goal["confirmed_at"]
        paused_tokens, invalidated = {}, set()

        boundary = NOW + timedelta(minutes=10)
        exact = simulate([easee_entry(easee_observations({key: NOW for key in
                           ("status", "power_kw", "pilot", "online")})), vehicle_entry],
                         {"A": goal}, settings(), price_state(observed=boundary, base=boundary),
                         boundary, invalidated, paused=paused_tokens)
        self.assertNotEqual(exact.details[0]["status"], "connection_paused")
        self.assertNotIn(("A", confirmed_at), invalidated)

        stale_at = NOW + timedelta(minutes=10, seconds=1)
        stale_times = {key: NOW for key in ("status", "power_kw", "pilot")}
        stale_times["online"] = stale_at
        paused = simulate([easee_entry(easee_observations(stale_times)), vehicle_entry],
                          {"A": goal}, settings(), price_state(observed=stale_at, base=stale_at),
                          stale_at, invalidated, paused=paused_tokens)
        self.assertNotEqual(paused.details[0]["status"], "connection_paused")
        self.assertIsNotNone(paused.details[0]["required_kwh"])
        self.assertEqual(paused.details[0]["confirmed_at"], confirmed_at)
        self.assertIsNone(paused_tokens[("A", confirmed_at)]["at"])
        self.assertNotIn(("A", confirmed_at), invalidated)
        self.assertTrue(any(a.alias == "EV 1" and a.kwh > 0 for a in paused.result.allocations))
        self.assertEqual(actual_ev_power([easee_entry(easee_observations(stale_times)), vehicle_entry], stale_at),
                         {"status": "stale", "power_kw": 0.0, "sources": 1,
                          "chargers": 1, "observed_at": [NOW.isoformat()]})

        # A repeated unchanged HA status report is fresh, but cannot substitute
        # for stale power or configured pilot evidence.
        partial_times = {"status": stale_at, "power_kw": NOW, "pilot": NOW, "online": stale_at}
        partial = simulate([easee_entry(easee_observations(partial_times)), vehicle_entry],
                           {"A": goal}, settings(), price_state(observed=stale_at, base=stale_at),
                           stale_at, invalidated, paused=paused_tokens)
        self.assertNotEqual(partial.details[0]["status"], "connection_paused")
        partial_times["power_kw"] = stale_at
        partial = simulate([easee_entry(easee_observations(partial_times)), vehicle_entry],
                           {"A": goal}, settings(), price_state(observed=stale_at, base=stale_at),
                           stale_at, invalidated, paused=paused_tokens)
        self.assertNotEqual(partial.details[0]["status"], "connection_paused")

        recovered_at = stale_at + timedelta(minutes=1)
        recovered_times = {key: recovered_at for key in
                           ("status", "power_kw", "pilot", "online")}
        resumed = simulate([easee_entry(easee_observations(recovered_times)), vehicle_entry],
                           {"A": goal}, settings(), price_state(observed=recovered_at, base=recovered_at),
                           recovered_at, invalidated, paused=paused_tokens)
        self.assertNotEqual(resumed.details[0]["status"], "connection_paused")
        self.assertEqual(goal["confirmed_at"], confirmed_at)
        self.assertEqual(goal["target_pct"], 60)
        self.assertEqual(goal["strategy"], "finish_by")
        self.assertEqual(goal["departure"], (NOW + timedelta(hours=2)).isoformat())
        self.assertEqual(resumed.details[0]["confirmed_at"], confirmed_at)
        self.assertEqual(resumed.details[0]["target_pct"], 60)
        self.assertEqual(resumed.details[0]["strategy"], "finish_by")
        self.assertEqual(resumed.details[0]["departure"], goal["departure"])
        self.assertIsNotNone(resumed.result)
        allocations = [allocation for allocation in resumed.result.allocations
                       if allocation.alias == "EV 1" and allocation.kwh > 0]
        self.assertGreaterEqual(len(allocations), 1)
        self.assertIsNone(paused_tokens[("A", confirmed_at)]["at"])
        self.assertNotIn(("A", confirmed_at), invalidated)

    def test_easee_coordinator_disconnect_latch_blocks_old_goal_but_not_new_confirmation(self):
        class FakeDataUpdateCoordinator:
            @classmethod
            def __class_getitem__(cls, _item):
                return cls

        ha = types.ModuleType("homeassistant")
        ha.__path__ = []
        helpers = types.ModuleType("homeassistant.helpers")
        helpers.__path__ = []
        entity_registry = types.ModuleType("homeassistant.helpers.entity_registry")
        coordinator_base = types.ModuleType("homeassistant.helpers.update_coordinator")
        coordinator_base.DataUpdateCoordinator = FakeDataUpdateCoordinator
        coordinator_base.UpdateFailed = type("UpdateFailed", (Exception,), {})
        exceptions = types.ModuleType("homeassistant.exceptions")
        exceptions.ConfigEntryAuthFailed = type("ConfigEntryAuthFailed", (Exception,), {})

        all_keys = ("status", "power_kw", "pilot", "online")
        sources = {key: f"{domain}.synthetic_{key}" for key, (domain, _) in SOURCE_KEYS.items()}
        records = {sources[key]: types.SimpleNamespace(
            platform="easee", device_id="synthetic", translation_key=translation)
            for key, (_, translation) in SOURCE_KEYS.items()}
        states = {}

        def set_states(at, status="awaiting_authorization", pilot="b", old=None, online="on",
                       online_seen=None):
            values = {"status": (status, None), "power_kw": ("0", "kW"),
                      "pilot": (pilot, None), "online": (online, None)}
            for key, (value, unit) in values.items():
                seen = (online_seen if key == "online" and online_seen is not None else
                        old if old is not None and key != "online" else at)
                states[sources[key]] = types.SimpleNamespace(
                    state=value, attributes={"unit_of_measurement": unit},
                    last_updated=seen, last_reported=seen)

        registry = types.SimpleNamespace(async_get=records.get)
        entity_registry.async_get = lambda _hass: registry
        coordinator_entry = types.SimpleNamespace(
            entry_id="A", data={"provider": "easee", "source_device": "synthetic"},
            options={"sources": sources, "assignment": "V"})
        hass = types.SimpleNamespace(
            data={}, states=types.SimpleNamespace(get=states.get),
            config_entries=types.SimpleNamespace(async_entries=lambda _domain: []))
        modules = {"homeassistant": ha, "homeassistant.exceptions": exceptions,
                   "homeassistant.helpers": helpers,
                   "homeassistant.helpers.entity_registry": entity_registry,
                   "homeassistant.helpers.update_coordinator": coordinator_base}
        clock = {"now": NOW}
        real_datetime = datetime

        class FixedDateTimeMeta(type):
            def __instancecheck__(cls, value):
                return isinstance(value, real_datetime)

        class FixedDateTime(metaclass=FixedDateTimeMeta):
            @classmethod
            def now(cls, tz=None):
                value = clock["now"]
                return value if tz is not None else value.replace(tzinfo=None)

        easee_model = importlib.import_module("offline_ev_advisory.providers.easee.model")
        with patch.dict(sys.modules, modules), patch.object(easee_model, "datetime", FixedDateTime):
            coordinator_module = importlib.import_module("offline_ev_advisory.coordinator")
            easee_coordinator = object.__new__(coordinator_module.EaseeCoordinator)
            easee_coordinator.hass = hass
            easee_coordinator.entry = coordinator_entry

            async def poll_easee():
                return await easee_coordinator._async_update_data()

            def no_online_coordinator(entry_id):
                selected_sources = {key: value for key, value in sources.items()
                                    if key != "online"}
                config = types.SimpleNamespace(
                    entry_id=entry_id,
                    data={"provider": "easee", "source_device": "synthetic"},
                    options={"sources": selected_sources, "assignment": "V"})
                instance = object.__new__(coordinator_module.EaseeCoordinator)
                instance.hass = hass
                instance.entry = config

                async def poll():
                    return await instance._async_update_data()
                return poll

            def charger_for(snapshot, entry_id):
                result = easee_entry(snapshot)
                result.entry_id = entry_id
                return result

            set_states(NOW)
            initial_snapshot = asyncio.run(poll_easee())
            confirmed_at = initial_snapshot.checked_at
            vehicle_entry = vehicle("V", measured_at=confirmed_at)
            goal = validate_goal(known_input(
                departure=(confirmed_at + timedelta(hours=2)).isoformat()),
                easee_entry(initial_snapshot), [easee_entry(initial_snapshot), vehicle_entry],
                confirmed_at, True)

            # First planning sees a signal conflict, before any verified
            # status/pilot pair has been saved for this goal.
            proof_pause, proof_invalidated = {}, set()
            proof_offline_at = NOW + timedelta(seconds=30)
            clock["now"] = proof_offline_at
            set_states(proof_offline_at, status="error", pilot="c", online="on")
            proof_offline = asyncio.run(poll_easee())
            proof_interruptions = hass.data["wattnav_easee_connection_interruptions"]
            proof_paused = simulate(
                [easee_entry(proof_offline), vehicle_entry], {"A": goal}, settings(),
                price_state(observed=proof_offline_at, base=proof_offline_at), proof_offline_at,
                proof_invalidated, paused=proof_pause,
                connection_interruptions=proof_interruptions)
            self.assertEqual(proof_paused.details[0]["status"], "connection_paused")
            self.assertEqual(proof_paused.result.allocations, ())
            proof_token = ("A", goal["confirmed_at"])
            self.assertIsNone(proof_pause[proof_token]["status"])
            self.assertIsNone(proof_pause[proof_token]["pilot"])
            replay_at = NOW + timedelta(seconds=45)
            clock["now"] = replay_at
            set_states(replay_at, status="awaiting_authorization", pilot="b", online="on")
            proof_replay = asyncio.run(poll_easee())
            replay_result = simulate(
                [easee_entry(proof_replay), vehicle_entry], {"A": goal}, settings(),
                price_state(observed=replay_at, base=replay_at), replay_at,
                proof_invalidated, paused=proof_pause,
                connection_interruptions=proof_interruptions)
            self.assertEqual(replay_result.details[0]["status"], "connection_paused")
            self.assertEqual(replay_result.result.allocations, ())
            self.assertEqual(replay_result.details[0]["confirmed_at"], goal["confirmed_at"])

            # A status/pilot source outage observed by the coordinator between
            # plan calculations must remain latched after the same cached pair
            # returns with fresh HA timestamps.
            dropout_pause, dropout_invalidated = {}, set()
            dropout_initial = simulate(
                [easee_entry(proof_replay), vehicle_entry], {"A": goal}, settings(),
                price_state(observed=replay_at, base=replay_at), replay_at,
                dropout_invalidated, paused=dropout_pause)
            self.assertTrue(any(a.alias == "EV 1" and a.kwh > 0
                                for a in dropout_initial.result.allocations))
            dropout_at = NOW + timedelta(seconds=50)
            clock["now"] = dropout_at
            set_states(dropout_at, status="awaiting_authorization", pilot="b", online="on")
            states.pop(sources["status"])
            states.pop(sources["pilot"])
            asyncio.run(poll_easee())
            self.assertEqual(proof_interruptions.get("A", {}).get("at"), dropout_at)
            restored_at = NOW + timedelta(seconds=55)
            clock["now"] = restored_at
            set_states(restored_at, status="awaiting_authorization", pilot="b", online="on")
            restored_snapshot = asyncio.run(poll_easee())
            after_dropout = simulate(
                [easee_entry(restored_snapshot), vehicle_entry], {"A": goal}, settings(),
                price_state(observed=restored_at, base=restored_at), restored_at,
                dropout_invalidated, paused=dropout_pause,
                connection_interruptions=proof_interruptions)
            self.assertEqual(after_dropout.details[0]["status"], "connection_paused")
            self.assertEqual(after_dropout.result.allocations, ())
            self.assertEqual(after_dropout.details[0]["confirmed_at"], goal["confirmed_at"])

            pause_now = NOW + timedelta(seconds=58)
            clock["now"] = pause_now
            set_states(pause_now, old=confirmed_at - timedelta(minutes=11))
            paused_snapshot = asyncio.run(poll_easee())
            paused_tokens, invalidated = {}, set()
            paused = simulate([easee_entry(paused_snapshot), vehicle_entry], {"A": goal}, settings(),
                              price_state(observed=paused_snapshot.checked_at,
                                          base=paused_snapshot.checked_at), paused_snapshot.checked_at,
                              invalidated, paused=paused_tokens,
                              disconnect_observations=hass.data.get(
                                  "wattnav_easee_disconnect_observations", {}))
            self.assertNotEqual(paused.details[0]["status"], "connection_paused")
            self.assertTrue(any(a.alias == "EV 1" and a.kwh > 0
                                for a in paused.result.allocations))

            # First offline outage is observed and then consumed by planning.
            offline_at = NOW + timedelta(minutes=1)
            clock["now"] = offline_at
            set_states(offline_at, old=confirmed_at, online="off")
            offline_snapshot = asyncio.run(poll_easee())
            interruptions = hass.data["wattnav_easee_connection_interruptions"]
            paused_at_first = simulate(
                [easee_entry(offline_snapshot), vehicle_entry], {"A": goal}, settings(),
                price_state(observed=offline_at, base=offline_at), offline_at, set(),
                paused=paused_tokens, connection_interruptions=interruptions)
            self.assertEqual(paused_at_first.details[0]["status"], "connection_paused")

            # A connected pair is observed, then a second outage occurs before
            # planning. Only online recovers; status and pilot remain pre-gap.
            changed_at = NOW + timedelta(minutes=2)
            clock["now"] = changed_at
            set_states(changed_at, status="awaiting_start", pilot="c")
            asyncio.run(poll_easee())
            second_offline = NOW + timedelta(minutes=3)
            clock["now"] = second_offline
            set_states(second_offline, status="awaiting_start", pilot="c", online="off")
            asyncio.run(poll_easee())
            self.assertEqual(interruptions["A"]["at"], second_offline)
            online_at = NOW + timedelta(minutes=4)
            clock["now"] = online_at
            set_states(online_at, old=changed_at, online="on")
            returned_snapshot = asyncio.run(poll_easee())
            after_gap = simulate(
                [easee_entry(returned_snapshot), vehicle_entry], {"A": goal}, settings(),
                price_state(observed=online_at, base=online_at), online_at, set(),
                paused=paused_tokens, connection_interruptions=interruptions)
            self.assertEqual(after_gap.details[0]["status"], "connection_paused")
            self.assertEqual(after_gap.result.allocations, ())
            self.assertEqual(after_gap.details[0]["confirmed_at"], goal["confirmed_at"])

            no_pilot_sources = {key: value for key, value in sources.items() if key != "pilot"}
            no_pilot_config = types.SimpleNamespace(
                entry_id="B", data={"provider": "easee", "source_device": "synthetic"},
                options={"sources": no_pilot_sources, "assignment": "guest"})
            no_pilot_coordinator = object.__new__(coordinator_module.EaseeCoordinator)
            no_pilot_coordinator.hass = hass
            no_pilot_coordinator.entry = no_pilot_config

            async def poll_no_pilot():
                return await no_pilot_coordinator._async_update_data()

            set_states(online_at, status="awaiting_start", pilot="c")
            no_pilot_initial_snapshot = asyncio.run(poll_no_pilot())
            no_pilot_entry = easee_entry(no_pilot_initial_snapshot, assignment="guest")
            no_pilot_entry.entry_id = "B"
            no_pilot_goal = validate_goal(guest_input(), no_pilot_entry, [no_pilot_entry],
                                          online_at, False)
            no_pilot_now = online_at + timedelta(minutes=11)
            clock["now"] = no_pilot_now
            set_states(no_pilot_now, status="awaiting_start", pilot="c", old=no_pilot_now,
                       online="on", online_seen=online_at)
            no_pilot_stale = asyncio.run(poll_no_pilot())
            no_pilot_pauses, no_pilot_invalidated = {}, set()
            no_pilot_entry = easee_entry(no_pilot_stale, assignment="guest")
            no_pilot_entry.entry_id = "B"
            no_pilot_paused = simulate(
                [no_pilot_entry], {"B": no_pilot_goal},
                settings(), price_state(observed=no_pilot_now, base=no_pilot_now), no_pilot_now,
                no_pilot_invalidated, paused=no_pilot_pauses,
                connection_interruptions=interruptions)
            self.assertEqual(no_pilot_paused.details[0]["status"], "manual_estimate")
            self.assertTrue(any(a.alias == "EV 1" and a.kwh > 0
                                for a in no_pilot_paused.result.allocations))
            self.assertEqual(no_pilot_paused.details[0]["confirmed_at"], no_pilot_goal["confirmed_at"])

            no_pilot_fresh_at = no_pilot_now + timedelta(minutes=1)
            clock["now"] = no_pilot_fresh_at
            set_states(no_pilot_fresh_at, status="awaiting_start", pilot="c")
            no_pilot_fresh = asyncio.run(poll_no_pilot())
            no_pilot_entry = easee_entry(no_pilot_fresh, assignment="guest")
            no_pilot_entry.entry_id = "B"
            no_pilot_resumed = simulate(
                [no_pilot_entry], {"B": no_pilot_goal},
                settings(), price_state(observed=no_pilot_fresh_at, base=no_pilot_fresh_at),
                no_pilot_fresh_at, no_pilot_invalidated, paused=no_pilot_pauses,
                connection_interruptions=interruptions)
            self.assertNotEqual(no_pilot_resumed.details[0]["status"], "connection_paused")
            self.assertTrue(any(a.alias == "EV 1" and a.kwh > 0
                                for a in no_pilot_resumed.result.allocations))

            no_pilot_offline_at = no_pilot_fresh_at + timedelta(minutes=1)
            clock["now"] = no_pilot_offline_at
            set_states(no_pilot_offline_at, online="off")
            no_pilot_offline = asyncio.run(poll_no_pilot())
            no_pilot_entry = easee_entry(no_pilot_offline, assignment="guest")
            no_pilot_entry.entry_id = "B"
            no_pilot_offline_result = simulate(
                [no_pilot_entry], {"B": no_pilot_goal},
                settings(), price_state(observed=no_pilot_offline_at, base=no_pilot_offline_at),
                no_pilot_offline_at, no_pilot_invalidated, paused=no_pilot_pauses,
                connection_interruptions=interruptions)
            self.assertEqual(no_pilot_offline_result.details[0]["status"], "connection_unconfirmed")
            self.assertEqual(no_pilot_offline_result.result.allocations, ())

            no_pilot_return_at = no_pilot_offline_at + timedelta(minutes=1)
            clock["now"] = no_pilot_return_at
            set_states(no_pilot_return_at, status="awaiting_start", pilot="c")
            no_pilot_returned = asyncio.run(poll_no_pilot())
            no_pilot_entry = easee_entry(no_pilot_returned, assignment="guest")
            no_pilot_entry.entry_id = "B"
            no_pilot_reconfirm = simulate(
                [no_pilot_entry], {"B": no_pilot_goal},
                settings(), price_state(observed=no_pilot_return_at, base=no_pilot_return_at),
                no_pilot_return_at, no_pilot_invalidated, paused=no_pilot_pauses,
                connection_interruptions=interruptions)
            self.assertEqual(no_pilot_reconfirm.details[0]["status"], "reconfirm_connection")

            # A pilot charger without an online entity must still latch a
            # first conflict before planning has a verified pair to compare.
            no_online_poll = no_online_coordinator("C")
            no_online_start = no_pilot_return_at + timedelta(minutes=1)
            clock["now"] = no_online_start
            set_states(no_online_start, status="awaiting_authorization", pilot="b", online="on")
            no_online_initial = asyncio.run(no_online_poll())
            self.assertFalse(no_online_initial.online_required)
            no_online_charger = charger_for(no_online_initial, "C")
            no_online_goal = validate_goal(
                known_input(departure=(no_online_start + timedelta(hours=2)).isoformat()),
                no_online_charger, [no_online_charger, vehicle_entry], no_online_start, True)
            no_online_conflict_at = no_online_start + timedelta(seconds=10)
            clock["now"] = no_online_conflict_at
            set_states(no_online_conflict_at, status="error", pilot="c", online="on")
            no_online_conflict = asyncio.run(no_online_poll())
            no_online_interruptions = hass.data["wattnav_easee_connection_interruptions"]
            no_online_pauses, no_online_invalidated = {}, set()
            no_online_conflict_result = simulate(
                [charger_for(no_online_conflict, "C"), vehicle_entry], {"C": no_online_goal},
                settings(), price_state(observed=no_online_conflict_at,
                                        base=no_online_conflict_at), no_online_conflict_at,
                no_online_invalidated, paused=no_online_pauses,
                connection_interruptions=no_online_interruptions)
            self.assertEqual(no_online_conflict_result.details[0]["status"], "connection_paused")
            self.assertEqual(no_online_conflict_result.result.allocations, ())
            no_online_replay_at = no_online_start + timedelta(seconds=20)
            clock["now"] = no_online_replay_at
            set_states(no_online_replay_at, status="awaiting_authorization", pilot="b", online="on")
            no_online_replay = asyncio.run(no_online_poll())
            no_online_replay_result = simulate(
                [charger_for(no_online_replay, "C"), vehicle_entry], {"C": no_online_goal},
                settings(), price_state(observed=no_online_replay_at, base=no_online_replay_at),
                no_online_replay_at, no_online_invalidated, paused=no_online_pauses,
                connection_interruptions=no_online_interruptions)
            self.assertEqual(no_online_replay_result.details[0]["status"], "connection_paused")
            self.assertEqual(no_online_replay_result.result.allocations, ())
            self.assertEqual(no_online_replay_result.details[0]["confirmed_at"],
                             no_online_goal["confirmed_at"])

            # Status and pilot can also disappear between planning runs while
            # configured online remains on; restoring their old pair is not proof.
            dropout_poll = no_online_coordinator("D")
            dropout_start = no_online_replay_at + timedelta(minutes=1)
            clock["now"] = dropout_start
            set_states(dropout_start, status="awaiting_authorization", pilot="b", online="on")
            dropout_initial = asyncio.run(dropout_poll())
            dropout_charger = charger_for(dropout_initial, "D")
            dropout_goal = validate_goal(
                known_input(departure=(dropout_start + timedelta(hours=2)).isoformat()),
                dropout_charger, [dropout_charger, vehicle_entry], dropout_start, True)
            dropout_pauses, dropout_invalidated = {}, set()
            dropout_planned = simulate(
                [dropout_charger, vehicle_entry], {"D": dropout_goal}, settings(),
                price_state(observed=dropout_start, base=dropout_start), dropout_start,
                dropout_invalidated, paused=dropout_pauses)
            self.assertTrue(any(a.alias == "EV 1" and a.kwh > 0
                                for a in dropout_planned.result.allocations))
            source_loss_at = dropout_start + timedelta(seconds=10)
            clock["now"] = source_loss_at
            set_states(source_loss_at, status="awaiting_authorization", pilot="b", online="on")
            states.pop(sources["status"])
            states.pop(sources["pilot"])
            asyncio.run(dropout_poll())
            self.assertEqual(no_online_interruptions.get("D", {}).get("at"), source_loss_at)
            source_restore_at = dropout_start + timedelta(seconds=20)
            clock["now"] = source_restore_at
            set_states(source_restore_at, status="awaiting_authorization", pilot="b", online="on")
            dropout_restored = asyncio.run(dropout_poll())
            dropout_result = simulate(
                [charger_for(dropout_restored, "D"), vehicle_entry], {"D": dropout_goal},
                settings(), price_state(observed=source_restore_at, base=source_restore_at),
                source_restore_at, dropout_invalidated, paused=dropout_pauses,
                connection_interruptions=no_online_interruptions)
            self.assertEqual(dropout_result.details[0]["status"], "connection_paused")
            self.assertEqual(dropout_result.result.allocations, ())
            self.assertEqual(dropout_result.details[0]["confirmed_at"], dropout_goal["confirmed_at"])

            # Without online configured, an uninterrupted age-only connection
            # remains usable for planning with compatible status and pilot.
            age_poll = no_online_coordinator("E")
            age_start = source_restore_at + timedelta(minutes=1)
            clock["now"] = age_start
            set_states(age_start, status="awaiting_authorization", pilot="b", online="on")
            age_initial = asyncio.run(age_poll())
            age_charger = charger_for(age_initial, "E")
            age_goal = validate_goal(
                known_input(departure=(age_start + timedelta(hours=2)).isoformat()),
                age_charger, [age_charger, vehicle_entry], age_start, True)
            age_now = age_start + timedelta(minutes=11)
            clock["now"] = age_now
            age_snapshot = asyncio.run(age_poll())
            age_result = simulate(
                [charger_for(age_snapshot, "E"), vehicle_entry], {"E": age_goal}, settings(),
                price_state(observed=age_now, base=age_now), age_now, set(),
                paused={}, connection_interruptions=no_online_interruptions)
            self.assertTrue(any(a.alias == "EV 1" and a.kwh > 0
                                for a in age_result.result.allocations))

            other_charger = easee_entry(returned_snapshot, assignment="guest")
            other_charger.entry_id = "B"
            other_goal = validate_goal(guest_input(), other_charger, [other_charger], online_at, False)
            both = simulate([easee_entry(returned_snapshot), other_charger, vehicle_entry],
                            {"A": goal, "B": other_goal}, settings(),
                            price_state(observed=online_at, base=online_at), online_at,
                            set(), paused={}, connection_interruptions=interruptions)
            self.assertEqual(both.details[0]["status"], "connection_paused")
            self.assertTrue(any(a.alias == "EV 2" and a.kwh > 0 for a in both.result.allocations))

            # Easee sees both states before the planner runs again.
            disconnect_now = NOW + timedelta(minutes=5)
            clock["now"] = disconnect_now
            set_states(disconnect_now, status="disconnected", pilot="a")
            disconnected = asyncio.run(poll_easee())
            disconnected_at = hass.data["wattnav_easee_disconnect_observations"]["A"]
            self.assertEqual(disconnected_at, disconnected.checked_at)
            reconnect_now = NOW + timedelta(minutes=6)
            clock["now"] = reconnect_now
            set_states(reconnect_now)
            reconnected = asyncio.run(poll_easee())
            disconnect_observations = hass.data["wattnav_easee_disconnect_observations"]
            self.assertEqual(disconnect_observations["A"], disconnected_at)

            blocked = simulate([easee_entry(reconnected), vehicle_entry], {"A": goal}, settings(),
                               price_state(observed=reconnected.checked_at,
                                           base=reconnected.checked_at), reconnected.checked_at,
                               invalidated, paused=paused_tokens,
                               disconnect_observations=disconnect_observations)
            self.assertEqual(blocked.details[0]["status"], "reconfirm_connection")
            self.assertEqual(blocked.result.allocations, ())

            # A new owner confirmation after reconnect is newer than the latch.
            new_vehicle = vehicle("V", measured_at=reconnected.checked_at)
            new_goal = validate_goal(known_input(
                departure=(reconnected.checked_at + timedelta(hours=2)).isoformat()),
                easee_entry(reconnected), [easee_entry(reconnected), new_vehicle],
                reconnected.checked_at, True)
            after = NOW + timedelta(minutes=7)
            clock["now"] = after
            set_states(after)
            current = asyncio.run(poll_easee())
            planned = simulate([easee_entry(current), new_vehicle], {"A": new_goal}, settings(),
                               price_state(observed=current.checked_at, base=current.checked_at),
                               current.checked_at, set(),
                               disconnect_observations=disconnect_observations)
            self.assertNotEqual(planned.details[0]["status"], "reconfirm_connection")
            self.assertGreaterEqual(sum(a.kwh > 0 for a in planned.result.allocations), 1)

            other_charger_marker = simulate(
                [easee_entry(current), vehicle_entry], {"A": goal}, settings(),
                price_state(observed=current.checked_at, base=current.checked_at), current.checked_at,
                set(), disconnect_observations={"another-charger": disconnected_at})
            self.assertNotEqual(other_charger_marker.details[0]["status"], "reconfirm_connection")
            self.assertGreaterEqual(sum(a.kwh > 0 for a in other_charger_marker.result.allocations), 1)

    def test_easee_pause_requires_full_configured_contract_and_latches_hard_barriers(self):
        vehicle_entry = vehicle("V")
        base_times = {key: NOW for key in ("status", "power_kw", "pilot", "online")}
        initial_charger = easee_entry(easee_observations(base_times))
        goal = validate_goal(known_input(), initial_charger, [initial_charger, vehicle_entry], NOW, True)
        token = ("A", goal["confirmed_at"])
        now = NOW + timedelta(minutes=11)
        stale_times = {"status": NOW, "power_kw": NOW, "pilot": NOW, "online": now}
        invalidated, paused = set(), {}
        gone = simulate([easee_entry(easee_observations(stale_times, online=False)), vehicle_entry], {"A": goal},
                        settings(), price_state(observed=now, base=now), now, invalidated, paused=paused)
        self.assertEqual(gone.details[0]["status"], "connection_paused")
        self.assertEqual(gone.result.allocations, ())

        replay_at = now + timedelta(minutes=1)
        replay_times = {key: replay_at for key in stale_times}
        replay = simulate([easee_entry(easee_observations(
                          replay_times, changed_times={key: replay_at for key in replay_times})), vehicle_entry],
                          {"A": goal}, settings(), price_state(observed=replay_at, base=replay_at),
                          replay_at, invalidated, paused=paused)
        self.assertEqual(replay.details[0]["status"], "connection_paused")
        self.assertEqual(replay.result.allocations, ())

        online_only = easee_entry(ChargerSnapshot(
            {"online": Observation(True, replay_at, replay_at)}, replay_at, True, True))
        online_paused = {}
        online_result = simulate([online_only, vehicle_entry], {"A": goal}, settings(),
                                 price_state(observed=replay_at, base=replay_at), replay_at,
                                 invalidated, paused=online_paused)
        self.assertEqual(online_result.details[0]["status"], "connection_paused")
        self.assertEqual(online_result.result.allocations, ())

        unavailable_entry = easee_entry(None)
        unavailable_entry.runtime_data.last_update_success = False
        unavailable = simulate([unavailable_entry, vehicle_entry], {"A": goal}, settings(),
                               price_state(observed=replay_at, base=replay_at), replay_at,
                               invalidated, paused={})
        self.assertEqual(unavailable.details[0]["status"], "connection_paused")
        self.assertEqual(unavailable.result.allocations, ())
        unavailable_pause = {("A", goal["confirmed_at"]): {
            "at": replay_at, "status": None, "pilot": None}}
        returned_cache = simulate(
            [easee_entry(easee_observations(
                replay_times, changed_times={key: replay_at + timedelta(seconds=1)
                                             for key in replay_times})), vehicle_entry],
            {"A": goal}, settings(),
            price_state(observed=replay_at + timedelta(seconds=1),
                        base=replay_at + timedelta(seconds=1)), replay_at + timedelta(seconds=1),
            invalidated, paused=unavailable_pause)
        self.assertEqual(returned_cache.details[0]["status"], "connection_paused")
        self.assertEqual(returned_cache.result.allocations, ())

        conflict = simulate([easee_entry(easee_observations(
            replay_times, status="error", pilot="b")), vehicle_entry], {"A": goal}, settings(),
            price_state(observed=replay_at, base=replay_at), replay_at,
            invalidated, paused={})
        self.assertEqual(conflict.details[0]["status"], "connection_paused")
        self.assertEqual(conflict.result.allocations, ())

        recovered_at = now + timedelta(minutes=2)
        recovered_times = {key: recovered_at for key in stale_times}
        recovered = simulate([easee_entry(easee_observations(
                              recovered_times, status="awaiting_start", pilot="c",
                              changed_times={"status": recovered_at,
                                             "pilot": recovered_at})), vehicle_entry],
                             {"A": goal}, settings(),
                             price_state(observed=recovered_at, base=recovered_at), recovered_at,
                             invalidated, paused=paused)
        self.assertEqual(recovered.details[0]["confirmed_at"], goal["confirmed_at"])
        self.assertTrue(any(a.alias == "EV 1" and a.kwh > 0
                            for a in recovered.result.allocations))

        disconnect_at = recovered_at + timedelta(minutes=1)
        disconnect_times = {"status": disconnect_at, "power_kw": NOW,
                            "pilot": disconnect_at, "online": disconnect_at}
        disconnected = simulate([easee_entry(easee_observations(disconnect_times, status="disconnected",
                                                                 pilot="a")),
                                 vehicle_entry], {"A": goal}, settings(), price_state(observed=now, base=now),
                                disconnect_at, invalidated, paused=paused)
        self.assertEqual(disconnected.details[0]["status"], "connection_unconfirmed")
        self.assertIn(token, invalidated)
        connected_times = {key: disconnect_at + timedelta(minutes=1) for key in
                           ("status", "power_kw", "pilot", "online")}
        no_auto_resume = simulate([easee_entry(easee_observations(connected_times)), vehicle_entry],
                                  {"A": goal}, settings(),
                                  price_state(observed=disconnect_at + timedelta(minutes=1),
                                              base=disconnect_at + timedelta(minutes=1)),
                                  disconnect_at + timedelta(minutes=1), invalidated, paused=paused)
        self.assertEqual(no_auto_resume.details[0]["status"], "reconfirm_connection")

        # A new coordinator after an HA restart initializes the existing goal
        # as invalidated, even when every input is current again.
        restart = simulate([easee_entry(easee_observations(connected_times)), vehicle_entry],
                           {"A": goal}, settings(),
                           price_state(observed=disconnect_at + timedelta(minutes=1),
                                       base=disconnect_at + timedelta(minutes=1)),
                           disconnect_at + timedelta(minutes=1), {token}, paused=set())
        self.assertEqual(restart.details[0]["status"], "reconfirm_connection")

        # Without a configured pilot, an old but valid status/power/online
        # tuple remains usable for a local plan; it is not live connection proof.
        no_pilot_charger = easee_entry(easee_observations(
            {"status": NOW, "power_kw": NOW, "online": NOW}, pilot_required=False))
        no_pilot_goal = validate_goal(known_input(), no_pilot_charger,
                                      [no_pilot_charger, vehicle_entry], NOW, True)
        no_pilot_token = ("A", no_pilot_goal["confirmed_at"])
        no_pilot_pause_set = set()
        paused_result = simulate([no_pilot_charger, vehicle_entry], {"A": no_pilot_goal}, settings(),
                                 price_state(observed=now, base=now), now, set(),
                                 paused=no_pilot_pause_set)
        self.assertEqual(paused_result.details[0]["status"], "measured")
        self.assertTrue(any(a.alias == "EV 1" and a.kwh > 0
                            for a in paused_result.result.allocations))
        fresh_times = {key: now + timedelta(minutes=1) for key in
                       ("status", "power_kw", "online")}
        resumed = simulate([easee_entry(easee_observations(fresh_times, pilot_required=False)),
                            vehicle_entry], {"A": no_pilot_goal}, settings(),
                           price_state(observed=now + timedelta(minutes=1),
                                       base=now + timedelta(minutes=1)),
                           now + timedelta(minutes=1), set(), paused=no_pilot_pause_set)
        self.assertNotEqual(resumed.details[0]["status"], "connection_paused")
        self.assertNotIn(no_pilot_token, no_pilot_pause_set)

        no_pilot_invalidated = set()
        no_pilot_offline = simulate(
            [easee_entry(easee_observations(fresh_times, pilot_required=False, online=False)),
             vehicle_entry], {"A": no_pilot_goal}, settings(),
            price_state(observed=now + timedelta(minutes=1),
                        base=now + timedelta(minutes=1)), now + timedelta(minutes=1), no_pilot_invalidated,
            paused={})
        self.assertEqual(no_pilot_offline.details[0]["status"], "connection_unconfirmed")
        self.assertEqual(no_pilot_offline.result.allocations, ())
        no_pilot_recovered = simulate(
            [easee_entry(easee_observations(fresh_times, pilot_required=False)), vehicle_entry],
            {"A": no_pilot_goal}, settings(),
            price_state(observed=now + timedelta(minutes=1),
                        base=now + timedelta(minutes=1)), now + timedelta(minutes=1),
            no_pilot_invalidated, paused={})
        self.assertEqual(no_pilot_recovered.details[0]["status"], "reconfirm_connection")

    def test_easee_paused_goal_expires_and_assignment_change_stays_latched(self):
        c = charger("A", "guest")
        goal = validate_goal(guest_input(), c, [c], NOW, False)
        token = ("A", goal["confirmed_at"])
        paused, invalidated = set(), set()
        stale_at = NOW + timedelta(minutes=11)
        stale_times = {"status": NOW, "power_kw": NOW, "pilot": NOW, "online": stale_at}
        stale_offline = easee_observations(stale_times, online=False)
        result = simulate([easee_entry(stale_offline, "guest")], {"A": goal},
                          settings(), price_state(observed=stale_at, base=stale_at), stale_at,
                          invalidated, paused=paused)
        self.assertEqual(result.details[0]["status"], "connection_paused")

        # Guest/manual confirmation still expires after 45 minutes; current
        # connection evidence cannot silently revive an expired goal.
        resumed_at = NOW + timedelta(minutes=46)
        fresh = {key: resumed_at for key in ("status", "power_kw", "pilot", "online")}
        expired = simulate([easee_entry(easee_observations(fresh), "guest")], {"A": goal},
                           settings(), price_state(observed=resumed_at, base=resumed_at), resumed_at,
                           invalidated, paused=paused)
        self.assertEqual(expired.details[0]["status"], "confirmation_expired")
        self.assertIn(token, invalidated)

        # Assignment drift during an age pause is a hard barrier.
        known_charger = charger("A", "V")
        known_goal = validate_goal(known_input(), known_charger,
                                   [known_charger, vehicle("V")], NOW, True)
        known_token = ("A", known_goal["confirmed_at"])
        known_paused, known_invalidated = {}, set()
        simulate([easee_entry(stale_offline) , vehicle("V")],
                 {"A": known_goal}, settings(), price_state(observed=stale_at, base=stale_at),
                 stale_at, known_invalidated, paused=known_paused)
        changed = simulate([easee_entry(stale_offline, "guest"), vehicle("V")],
                           {"A": known_goal}, settings(),
                           price_state(observed=stale_at, base=stale_at), stale_at,
                           known_invalidated, paused=known_paused)
        self.assertEqual(changed.details[0]["status"], "assignment_changed")
        all_fresh = {key: stale_at + timedelta(minutes=1) for key in
                     ("status", "power_kw", "pilot", "online")}
        not_resumed = simulate([easee_entry(easee_observations(all_fresh), "V"), vehicle("V")],
                               {"A": known_goal}, settings(),
                               price_state(observed=stale_at + timedelta(minutes=1),
                                           base=stale_at + timedelta(minutes=1)),
                               stale_at + timedelta(minutes=1), known_invalidated,
                               paused=known_paused)
        self.assertEqual(not_resumed.details[0]["status"], "reconfirm_connection")
        self.assertIn(known_token, known_invalidated)

    def test_explicit_and_raw_spot_price_contract(self):
        for fmt, unit in (("explicit", "SEK/kWh"), ("raw_spot", "öre/kWh")):
            h = price_horizon(price_state(fmt, unit), settings(fmt), NOW)
            self.assertEqual(len(h.slots), 96)
            self.assertEqual(sum(slot.interval is not None for slot in h.slots), 8)
            self.assertAlmostEqual(h.slots[1].interval.spot_sek_kwh, .1 if fmt=="explicit" else .001)
            self.assertEqual(h.slots[0].snapshot_observed_at, NOW)
            self.assertEqual(h.slots[0].interval.buy_sek_kwh, 1 if fmt=="explicit" else None)

    def test_bad_units_duplicate_hourly_and_naive(self):
        state = price_state(unit="EUR/kWh")
        with self.assertRaises(ValueError):
            price_horizon(state, settings(), NOW)
        for modify in (
            lambda rows: rows.append(rows[0]),
            lambda rows: rows[0].update(end=(NOW + timedelta(hours=1)).isoformat()),
            lambda rows: rows[0].update(start="2027-01-15T00:00:00"),
        ):
            state = price_state()
            modify(state.attributes["wattnav_prices"])
            with self.assertRaises(ValueError):
                price_horizon(state, settings(), NOW)

    def test_missing_stale_future_and_unelapsed_slots(self):
        for state in (None, price_state(observed=NOW + timedelta(seconds=1))):
            self.assertFalse(any(slot.interval for slot in price_horizon(state, settings(), NOW).slots))
        old_prices = price_horizon(price_state(observed=NOW - timedelta(hours=49)), settings(), NOW)
        self.assertEqual(sum(slot.interval is not None for slot in old_prices.slots), 8)
        cached_prices_with_current_intervals = price_state(
            observed=NOW - timedelta(days=30), base=NOW)
        cached = price_horizon(cached_prices_with_current_intervals, settings(), NOW)
        self.assertEqual(sum(slot.interval is not None for slot in cached.slots), 8)
        now = NOW + timedelta(seconds=1)
        self.assertEqual(price_horizon(price_state(), settings(), now).slots[0].start, NOW + timedelta(minutes=15))

    def test_settings_validate_without_defaults_for_power(self):
        valid = {"price_source": "sensor.synthetic", "price_area": "XX1", "price_format": "explicit",
                 "site_kw": 4, "horizon_hours": 24}
        for change in ({"site_kw": 0}, {"site_kw": float("nan")}, {"horizon_hours": 24.5},
                       {"price_source": "switch.any"}, {"price_area": ""}):
            with self.assertRaises(ValueError):
                validate_settings({**valid, **change}, "Europe/Stockholm")

    def test_guest_requires_connection_confirm_and_explicit_budget(self):
        c = charger("A")
        for data in (guest_input(confirm=False), guest_input(guest_amount=0),
                     guest_input(departure=""), guest_input(departure="2027-01-15T02:00:00")):
            with self.assertRaises(ValueError):
                validate_goal(data, c, [c], NOW, False)
        off = charger("A", plugged=False)
        with self.assertRaises(GoalValidationError) as rejected:
            validate_goal(guest_input(), off, [off], NOW, False)
        self.assertEqual(rejected.exception.reason, "vehicle_not_connected")
        goal = validate_goal(guest_input(guest_mode="duration", guest_amount=.5), c, [c], NOW, False)
        result = simulate([c], {"A": goal}, settings(), price_state(), NOW)
        self.assertEqual(result.details[0]["required_kwh"], 2)
        self.assertEqual(result.details[0]["status"], "manual_estimate")

    def test_guest_asap_needs_no_amount_and_simulates_without_inventing_demand(self):
        c = charger("A")
        data = guest_input(strategy="asap", required=False, departure=None,
                           guest_mode=None, guest_amount=None)
        goal = validate_goal(data, c, [c], NOW, False)
        self.assertNotIn("guest_amount", goal)
        self.assertEqual(goal["confirmation_basis"], "open_ended_asap")
        result = simulate([c], {"A": goal}, settings(), price_state(n=96), NOW)
        self.assertEqual(result.status, "simulated")
        self.assertIsNone(result.details[0]["required_kwh"])
        self.assertTrue(result.details[0]["open_ended_asap"])
        self.assertNotIn("A", result.result.unmet_kwh)
        self.assertGreater(len(result.result.allocations), 0)
        attrs = display_attributes(result)
        summary = attrs["goal_summary"][0]
        self.assertEqual(summary["plan_outcome"], "open_ended_asap")
        self.assertIsNone(summary["unmet_kwh"])
        self.assertGreater(summary["planned_kwh"], 0)

        disconnected = charger("A", plugged=False)
        with self.assertRaises(GoalValidationError) as rejected:
            validate_goal(data, disconnected, [disconnected], NOW, False)
        self.assertEqual(rejected.exception.reason, "vehicle_not_connected")

    def test_guest_economic_or_finish_by_still_requires_explicit_need(self):
        c = charger("A")
        for data in (
            guest_input(strategy="economic", required=False, departure=None,
                        guest_mode="energy", guest_amount=None),
            guest_input(strategy="finish_by", required=True, guest_mode="duration",
                        guest_amount=None),
        ):
            with self.subTest(strategy=data["strategy"]):
                with self.assertRaises(GoalValidationError) as rejected:
                    validate_goal(data, c, [c], NOW, False)
                self.assertEqual(rejected.exception.reason, "missing_guest_need")

    def test_stale_easee_inputs_can_confirm_and_plan_without_claiming_live_connection(self):
        old = NOW - timedelta(days=30)
        c = charger("A", seen=old)
        goal = validate_goal(guest_input(), c, [c], NOW, False)
        result = simulate([c], {"A": goal}, settings(), price_state(), NOW)
        detail = result.details[0]
        self.assertEqual(detail["status"], "manual_estimate")
        self.assertEqual(detail["connection_state"], "unknown")
        self.assertGreater(detail["required_kwh"], 0)
        self.assertTrue(any(allocation.kwh > 0 for allocation in result.result.allocations))

    def test_stale_negative_easee_signals_do_not_block_local_goal_or_plan(self):
        old = NOW - timedelta(days=30)
        times = {key: old for key in ("status", "pilot", "online", "power_kw")}
        for overrides in ({"status": "disconnected"}, {"pilot": "a"}, {"online": False}):
            with self.subTest(overrides=overrides):
                c = charger("A", seen=old)
                c.runtime_data.data = easee_observations(times, **overrides)
                goal = validate_goal(guest_input(), c, [c], NOW, False)
                result = simulate([c], {"A": goal}, settings(), price_state(), NOW)
                self.assertEqual(result.details[0]["connection_state"], "unknown")
                self.assertGreater(result.details[0]["required_kwh"], 0)
                self.assertTrue(any(allocation.kwh > 0 for allocation in result.result.allocations))

    def test_current_easee_disconnect_evidence_still_blocks_confirmation(self):
        for values, reason in (
                ({"status": "disconnected"}, "vehicle_not_connected"),
                ({"pilot": "a"}, "vehicle_not_connected"),
                ({"online": False}, "connection_unknown")):
            with self.subTest(values=values):
                c = charger("A")
                for key, value in values.items():
                    c.runtime_data.data.readings[key] = Observation(value, NOW)
                with self.assertRaises(GoalValidationError) as rejected:
                    validate_goal(guest_input(), c, [c], NOW, False)
                self.assertEqual(rejected.exception.reason, reason)

    def test_reported_soc_older_than_48_hours_remains_a_labeled_planning_input(self):
        old = NOW - timedelta(days=90)
        v = vehicle("V", "field_timestamp", old, reported_at=old)
        c = charger("A", "V", seen=old)
        goal = validate_goal(known_input(), c, [c, v], NOW, True)
        result = simulate([c, v], {"A": goal}, settings(), price_state(), NOW)
        self.assertEqual(goal["confirmation_basis"], "reported_soc")
        self.assertEqual(result.details[0]["soc_quality"], "stale")
        self.assertEqual(result.details[0]["soc_reported_at"], old.isoformat())
        self.assertGreater(result.details[0]["required_kwh"], 0)

    def test_known_soc_and_reported_charge_limit(self):
        v, c = vehicle("V"), charger("A", "V")
        with self.assertRaises(ChargeLimitError):
            validate_goal(known_input(target_pct=90), c, [c,v], NOW, True)
        goal = validate_goal(known_input(), c, [c,v], NOW, True)
        need, quality = known_need(goal, v, NOW)
        self.assertEqual((need, quality), (5, "measured"))
        v.runtime_data.data = vehicle("V", "ha_observation", None).runtime_data.data
        self.assertEqual(known_need(goal, v, NOW), (5, "reported_soc"))
        goal = validate_goal(known_input(manual_soc=40), c, [c,v], NOW, True)
        self.assertEqual(known_need(goal, v, NOW), (5, "reported_soc"))

    def test_vw_reported_soc_without_measurement_time_confirms_and_plans(self):
        v = vehicle("V", "unknown", None, reported_at=NOW - timedelta(minutes=46))
        c = charger("A", "V")
        goal = validate_goal(known_input(), c, [c, v], NOW, True)
        self.assertEqual(goal["confirmation_basis"], "reported_soc")
        self.assertIsNone(goal["manual_soc"])
        result = simulate([c, v], {"A": goal}, settings(), price_state(), NOW)
        detail = result.details[0]
        self.assertEqual(detail["status"], "reported_soc")
        self.assertEqual(detail["soc_quality"], "stale")
        self.assertIsNone(detail["soc_measured_at"])
        self.assertEqual(detail["soc_reported_at"], (NOW-timedelta(minutes=46)).isoformat())
        self.assertAlmostEqual(detail["required_kwh"], 5)

    def test_stellantis_ha_soc_without_measurement_time_uses_existing_adapter(self):
        from offline_ev_advisory.providers.stellantis.model import normalize_state
        seen = NOW - timedelta(minutes=50)
        state = types.SimpleNamespace(state="50", attributes={"unit_of_measurement": "%"},
                                      last_updated=seen)
        reading = normalize_state("soc", state, NOW)
        self.assertEqual(reading.source, "ha_observation")
        self.assertIsNone(reading.measured_at)
        self.assertEqual(reading.observed_at, seen)
        v = entry("P", "stellantis", snapshot=Snapshot("data_received", readings={"soc": reading},
                                                         dataset_time=seen))
        c = charger("A", "P")
        goal = validate_goal(known_input(), c, [c, v], NOW, True)
        self.assertEqual(goal["confirmation_basis"], "reported_soc")
        result = simulate([c, v], {"A": goal}, settings(), price_state(), NOW)
        self.assertEqual(result.details[0]["soc_quality"], "stale")
        self.assertAlmostEqual(result.details[0]["required_kwh"], 5)

    def test_vw_reader_new_untimestamped_soc_updates_existing_confirmed_plan(self):
        client = SyntheticDatasetClient()
        reader = Reader(client, "WVWZZZ1KZAW000001")
        first_at, second_at, empty_at = NOW, NOW + timedelta(minutes=1), NOW + timedelta(minutes=2)
        client.datasets = [{"name": "first.zip", "createdOn": first_at.isoformat()}]
        client.payloads["first.zip"] = {"Data": [{
            "key": "506cb83e-f99f-3af3-bbeb-0429b69a78d9",
            "dataFieldName": "battery_state_report.soc", "value": "50",
            "timestampUtc": first_at.isoformat(),
        }]}
        first = asyncio.run(reader.refresh())
        c, v = charger("A", "V"), entry("V", "volkswagen", snapshot=first)
        goal = validate_goal(known_input(), c, [c, v], first_at, True)
        confirmed_at = goal["confirmed_at"]
        initial = simulate([c, v], {"A": goal}, settings(),
                           price_state(observed=first_at, base=first_at), first_at)
        self.assertAlmostEqual(initial.details[0]["required_kwh"], 5)

        client.datasets.append({"name": "second.zip", "createdOn": second_at.isoformat()})
        client.payloads["second.zip"] = {"Data": [{
            "key": "506cb83e-f99f-3af3-bbeb-0429b69a78d9",
            "dataFieldName": "battery_state_report.soc", "value": "55",
        }, {"dataFieldName": "car_captured_time",
            "value": (first_at - timedelta(minutes=1)).isoformat()}]}
        second = asyncio.run(reader.refresh())
        self.assertEqual(second.readings["soc"].value, 55)
        self.assertEqual(second.readings["soc"].measured_at, first_at - timedelta(minutes=1))
        self.assertEqual(second.readings["soc"].source, "report_timestamp")
        self.assertEqual(second.readings["soc"].quality(second_at), "estimated_timestamp")
        self.assertEqual(second.readings["soc"].reported_at, second_at)
        v.runtime_data.data = second
        updated = simulate([charger("A", "V", seen=second_at), v], {"A": goal}, settings(),
                           price_state(observed=second_at, base=second_at), second_at)
        self.assertEqual(goal["confirmed_at"], confirmed_at)
        self.assertAlmostEqual(updated.details[0]["required_kwh"], 2.5)

        repeated = asyncio.run(reader.refresh())
        self.assertEqual(repeated.readings["soc"].reported_at, second_at)
        self.assertEqual(client.downloads, ["first.zip", "second.zip"])
        client.datasets.append({"name": "no-soc.zip", "createdOn": empty_at.isoformat()})
        client.payloads["no-soc.zip"] = {"Data": []}
        missing_soc_delivery = asyncio.run(reader.refresh())
        self.assertEqual(missing_soc_delivery.readings["soc"].value, 55)
        self.assertEqual(missing_soc_delivery.readings["soc"].reported_at, second_at)

    def test_vw_reader_rejects_verifiably_older_soc_measurement(self):
        client = SyntheticDatasetClient()
        reader = Reader(client, "WVWZZZ1KZAW000001")
        client.datasets = [{"name": "first.zip", "createdOn": NOW.isoformat()}]
        client.payloads["first.zip"] = {"Data": [{
            "key": "506cb83e-f99f-3af3-bbeb-0429b69a78d9",
            "dataFieldName": "battery_state_report.soc", "value": "50",
            "timestampUtc": NOW.isoformat(),
        }]}
        first = asyncio.run(reader.refresh())
        client.datasets.append({"name": "new-delivery.zip",
                                "createdOn": (NOW + timedelta(minutes=1)).isoformat()})
        client.payloads["new-delivery.zip"] = {"Data": [{
            "key": "506cb83e-f99f-3af3-bbeb-0429b69a78d9",
            "dataFieldName": "battery_state_report.soc", "value": "40",
            "timestampUtc": (NOW - timedelta(minutes=1)).isoformat(),
        }]}
        result = asyncio.run(reader.refresh())
        self.assertEqual(result.readings["soc"].value, 50)
        self.assertEqual(result.readings["soc"].measured_at, first.readings["soc"].measured_at)
        self.assertEqual(result.readings["soc"].source, "field_timestamp")

    def test_stellantis_soc_gap_pauses_and_resumes_same_goal_past_45_minutes(self):
        from offline_ev_advisory.providers.stellantis.model import normalize_state

        def stellantis_vehicle(value, observed):
            state = (types.SimpleNamespace(state=str(value),
                                           attributes={"unit_of_measurement": "%"},
                                           last_updated=observed) if value is not None else None)
            reading = normalize_state("soc", state, observed) if state else None
            readings = {"soc": reading} if reading else {}
            return entry("P", "stellantis", snapshot=Snapshot(
                "data_received" if readings else "waiting_for_data", readings=readings,
                dataset_time=observed))

        c, v = charger("A", "P"), stellantis_vehicle(50, NOW)
        goal = validate_goal(known_input(), c, [c, v], NOW, True)
        confirmed_at = goal["confirmed_at"]
        invalidated = set()

        for missing_at, returned_at, value in (
            (NOW + timedelta(minutes=10), NOW + timedelta(minutes=12), 55),
            (NOW + timedelta(minutes=46), NOW + timedelta(minutes=47), 40),
        ):
            v.runtime_data.data = stellantis_vehicle(None, missing_at).runtime_data.data
            paused = simulate([charger("A", "P", seen=missing_at), v], {"A": goal}, settings(),
                              price_state(observed=missing_at, base=missing_at), missing_at,
                              invalidated)
            self.assertEqual(paused.details[0]["status"], "soc_unconfirmed")
            self.assertIsNone(paused.details[0]["required_kwh"])
            self.assertNotIn(("A", confirmed_at), invalidated)

            v.runtime_data.data = stellantis_vehicle(value, returned_at).runtime_data.data
            resumed = simulate([charger("A", "P", seen=returned_at), v], {"A": goal}, settings(),
                               price_state(observed=returned_at, base=returned_at), returned_at,
                               invalidated)
            self.assertEqual(goal["confirmed_at"], confirmed_at)
            self.assertEqual(resumed.details[0]["status"], "reported_soc")
            self.assertAlmostEqual(resumed.details[0]["required_kwh"], (60-value)*.5)

    def test_measured_goal_ignores_expired_manual_backup_during_soc_gap(self):
        c, v = charger("A", "V"), vehicle("V", "field_timestamp", NOW, value=50)
        goal = validate_goal(known_input(manual_soc=40), c, [c, v], NOW, True)
        self.assertEqual(goal["confirmation_basis"], "measured")
        self.assertEqual(goal["manual_soc"], 40)
        confirmed_at = goal["confirmed_at"]
        invalidated = set()

        backup_at = NOW + timedelta(minutes=44)
        v.runtime_data.data = Snapshot("waiting_for_data", readings={})
        backup = simulate([charger("A", "V", seen=backup_at), v], {"A": goal}, settings(),
                          price_state(observed=backup_at, base=backup_at), backup_at,
                          invalidated)
        self.assertEqual(backup.details[0]["status"], "manual_estimate")
        self.assertAlmostEqual(backup.details[0]["required_kwh"], 10)

        missing_at = NOW + timedelta(minutes=46)
        paused = simulate([charger("A", "V", seen=missing_at), v], {"A": goal}, settings(),
                          price_state(observed=missing_at, base=missing_at), missing_at,
                          invalidated)
        self.assertEqual(paused.details[0]["status"], "soc_unconfirmed")
        self.assertIsNone(paused.details[0]["required_kwh"])
        self.assertNotIn(("A", confirmed_at), invalidated)

        returned_at = NOW + timedelta(minutes=47)
        v.runtime_data.data = vehicle("V", "field_timestamp", returned_at,
                                      value=55).runtime_data.data
        resumed = simulate([charger("A", "V", seen=returned_at), v], {"A": goal}, settings(),
                           price_state(observed=returned_at, base=returned_at), returned_at,
                           invalidated)
        self.assertEqual(goal["confirmed_at"], confirmed_at)
        self.assertEqual(resumed.details[0]["status"], "measured")
        self.assertAlmostEqual(resumed.details[0]["required_kwh"], 2.5)

    def test_reported_soc_recalculates_both_directions_without_reconfirmation(self):
        c = charger("A", "V")
        v = vehicle("V", "unknown", None, value=50, reported_at=NOW)
        goal = validate_goal(known_input(), c, [c, v], NOW, True)
        confirmed_at = goal["confirmed_at"]
        for offset, value, expected in ((46, 55, 2.5), (60, 40, 10)):
            now = NOW + timedelta(minutes=offset)
            refreshed = charger("A", "V", seen=now)
            v.runtime_data.data = vehicle("V", "unknown", None, value=value,
                                           reported_at=now).runtime_data.data
            result = simulate([refreshed, v], {"A": goal}, settings(),
                              price_state(observed=now, base=now), now)
            self.assertEqual(goal["confirmed_at"], confirmed_at)
            self.assertAlmostEqual(result.details[0]["required_kwh"], expected)
            self.assertEqual(result.details[0]["status"], "reported_soc")

    def test_manual_soc_is_fallback_then_reported_soc_takes_precedence(self):
        c = charger("A", "V")
        v = vehicle("V", "unknown", None, value=None)
        goal = validate_goal(known_input(manual_soc=40),
                             c, [c, v], NOW, True)
        self.assertEqual(known_need(goal, v, NOW), (10, "manual_estimate"))
        later = NOW + timedelta(minutes=46)
        c = charger("A", "V", seen=later)
        v.runtime_data.data = vehicle("V", "unknown", None, value=55,
                                      reported_at=later).runtime_data.data
        result = simulate([c, v], {"A": goal}, settings(),
                          price_state(observed=later, base=later), later)
        self.assertEqual(result.details[0]["status"], "reported_soc")
        self.assertAlmostEqual(result.details[0]["required_kwh"], 2.5)

    def test_reported_soc_validity_rejects_bad_or_expired_values(self):
        c = charger("A", "V")
        for bad in (vehicle("V", "unknown", None, value=101, reported_at=NOW),
                    vehicle("V", "unknown", None, value=50,
                            reported_at=NOW+timedelta(minutes=3)),
                    entry("V", "volkswagen", snapshot=Snapshot("data_received", readings={
                        "soc": Reading(None, None, "unknown", ambiguous=True,
                                       reported_at=NOW)}))):
            with self.subTest(reading=bad.runtime_data.data.readings.get("soc")):
                with self.assertRaises(GoalValidationError) as rejected:
                    validate_goal(known_input(), c,
                                  [c, bad], NOW, True)
                self.assertEqual(rejected.exception.reason, "missing_soc")
        stale = vehicle("V", "unknown", None, value=50,
                        reported_at=NOW-timedelta(days=30))
        goal = validate_goal(known_input(), c, [c, stale], NOW, True)
        self.assertEqual(goal["confirmation_basis"], "reported_soc")

    def test_stale_measurement_quality_is_preserved_while_report_remains_valid(self):
        measured_at = NOW - timedelta(minutes=46)
        c = charger("A", "V")
        v = vehicle("V", "field_timestamp", measured_at, reported_at=measured_at)
        goal = validate_goal(known_input(), c, [c, v], NOW, True)
        result = simulate([c, v], {"A": goal}, settings(), price_state(), NOW)
        self.assertEqual(result.details[0]["status"], "reported_soc")
        self.assertEqual(result.details[0]["soc_quality"], "stale")
        self.assertEqual(result.details[0]["soc_measured_at"], measured_at.isoformat())

    def test_goal_resumes_after_soc_gap_without_reconfirming(self):
        c = charger("A", "V")
        v = vehicle("V", "unknown", None, reported_at=NOW)
        goal = validate_goal(known_input(), c, [c, v], NOW, True)
        invalidated = set()
        later = NOW + timedelta(minutes=10)
        missing = vehicle("V", "unknown", None, value=None)
        result = simulate([charger("A", "V", seen=later), missing], {"A": goal},
                          settings(), price_state(observed=later, base=later), later, invalidated)
        self.assertEqual(result.details[0]["status"], "soc_unconfirmed")
        returned = vehicle("V", "unknown", None, value=45, reported_at=later+timedelta(minutes=1))
        next_time = later + timedelta(minutes=2)
        result = simulate([charger("A", "V", seen=next_time), returned], {"A": goal},
                          settings(), price_state(observed=next_time, base=next_time),
                          next_time, invalidated)
        self.assertEqual(result.details[0]["status"], "reported_soc")
        self.assertAlmostEqual(result.details[0]["required_kwh"], 7.5)
        self.assertNotIn(("A", goal["confirmed_at"]), invalidated)

    def test_reported_soc_at_target_is_not_claimed_as_verified(self):
        c = charger("A", "V")
        v = vehicle("V", "unknown", None, value=60, reported_at=NOW)
        goal = validate_goal(known_input(), c, [c, v], NOW, True)
        summary = display_attributes(simulate([c, v], {"A": goal}, settings(),
                                               price_state(n=0), NOW))["goal_summary"][0]
        self.assertEqual(summary["status"], "reported_soc")
        self.assertEqual(summary["plan_outcome"], "already_satisfied")
        self.assertEqual(summary["planned_kwh"], 0)
        self.assertEqual(summary["soc_quality"], "unknown_timestamp")

    def test_soc_measurement_at_decision_time_is_fresh_but_future_is_not_satisfied(self):
        c, v = charger("A", "V"), vehicle("V", "field_timestamp", NOW, value=60)
        goal = validate_goal(known_input(), c, [c, v], NOW, True)
        exact = simulate([c, v], {"A": goal}, settings(), price_state(n=0), NOW)
        exact_summary = display_attributes(exact)["goal_summary"][0]
        self.assertEqual(exact.details[0]["status"], "measured")
        self.assertEqual(exact_summary["plan_outcome"], "already_satisfied")

        future = NOW + timedelta(minutes=1)
        future_reading = Reading(60, future, "field_timestamp", reported_at=NOW)
        self.assertEqual(future_reading.quality(NOW), "fresh")
        v.runtime_data.data = Snapshot("data_received", readings={"soc": future_reading})
        later = simulate([c, v], {"A": goal}, settings(), price_state(n=0), NOW)
        later_summary = display_attributes(later)["goal_summary"][0]
        self.assertEqual(later.details[0]["status"], "soc_unconfirmed")
        self.assertNotEqual(later_summary["plan_outcome"], "already_satisfied")

    def test_goal_validation_exposes_stable_non_sensitive_reasons(self):
        v, c = vehicle("V", "ha_observation", None, value=None), charger("A", "V")
        cases = ((known_input(capacity_kwh=None), "missing_capacity"),
                 (known_input(strategy="finish_by"), "missing_soc"),
                 (guest_input(departure="not-a-date"), "invalid_deadline"))
        for data, reason in cases:
            with self.subTest(reason=reason):
                with self.assertRaises(GoalValidationError) as rejected:
                    validate_goal(data, c, [c, v], NOW, True)
                self.assertEqual(rejected.exception.reason, reason)

    def test_goal_validation_uses_status_and_pilot_even_when_power_is_missing(self):
        c = charger("A")
        c.runtime_data.data.readings.pop("power_kw")
        goal = validate_goal(guest_input(), c, [c], NOW, False)
        result = simulate([c], {"A": goal}, settings(), price_state(), NOW)
        self.assertGreater(result.details[0]["required_kwh"], 0)
        self.assertTrue(any(allocation.kwh > 0 for allocation in result.result.allocations))

    def test_strategy_goals_and_assignment_generation(self):
        from offline_ev_advisory.energy.assignment_store import Assignment
        v, c = vehicle("V"), charger("A", "V")
        assignments = {"A": Assignment("V", 4)}
        for strategy in ("economic", "asap"):
            goal = validate_goal({**known_input(required=False), "departure": None,
                                  "strategy": strategy, "required": False},
                                 c, [c, v], NOW, True, assignment="V",
                                 assignment_generation=4, assignments=assignments)
            self.assertEqual(goal["strategy"], strategy)
            self.assertFalse(goal["required"])
            prepared = prepare_scenario([c, v], {"A": goal}, settings(), price_state(), NOW,
                                        assignments={"A": Assignment("V", 5)})
            self.assertEqual(prepared[3][0]["status"], "assignment_changed")
            self.assertEqual(prepared[1], ())
        with self.assertRaises(ValueError):
            validate_goal({**known_input(required=False), "departure": None,
                           "strategy": "finish_by", "required": True},
                          c, [c, v], NOW, True, assignment="V",
                          assignment_generation=4, assignments=assignments)

    def test_actual_ev_power_requires_latest_value_from_all_configured_chargers(self):
        from offline_ev_advisory.energy.ev_inputs import actual_ev_power
        first, second = charger("A"), charger("B")
        first.runtime_data.data.readings["power_kw"] = Observation(3.2, NOW)
        second.runtime_data.data.readings["power_kw"] = Observation(1.1, NOW)
        self.assertAlmostEqual(actual_ev_power([first, second], NOW)["power_kw"], 4.3)
        second.runtime_data.data.readings["power_kw"] = Observation(1.1, NOW - timedelta(minutes=11))
        result = actual_ev_power([first, second], NOW)
        self.assertAlmostEqual(result["power_kw"], 4.3)
        self.assertEqual(result["status"], "stale")

        second.runtime_data.data = ChargerSnapshot(
            second.runtime_data.data.readings, NOW, True, True,
            source_states={"power_kw": "unavailable"})
        result = actual_ev_power([first, second], NOW)
        self.assertEqual(result["status"], "partial")
        self.assertIsNone(result["power_kw"])
        self.assertEqual(result["sources"], 1)

    def test_charger_simulation_cap_is_independent_of_vehicle_power_limit(self):
        c = charger("A")
        c.options["simulation_max_kw"] = 2
        goal = validate_goal(guest_input(), c, [c], NOW, False)
        _, jobs, _, _, _ = prepare_scenario([c], {"A": goal}, settings(), price_state(), NOW)
        self.assertEqual(jobs[0].max_kw, 2)

    def test_dashboard_draft_is_separate_and_invalidated_by_assignment_generation(self):
        from offline_ev_advisory.energy.assignment_store import Assignment
        from offline_ev_advisory.energy.controls import get_draft, set_draft
        vehicle_entry = vehicle("V")
        c = charger("A", "V")
        ev = entry("EV", "ev_advisory", data={"settings": {"market_zone": "UTC"}},
                   options={"profiles": {"V": {"capacity_kwh": 40, "target_pct": 80,
                                                  "efficiency_pct": 90, "max_kw": 7}},
                            "goals": {}})
        records = {"A": Assignment("V", 0)}
        store = types.SimpleNamespace(
            assignment=lambda key: records.get(key, Assignment()),
            snapshot=lambda: dict(records))
        entries = [ev, c, vehicle_entry]
        hass = types.SimpleNamespace(
            data={"wattnav.vehicle_assignments": store},
            config=types.SimpleNamespace(time_zone="UTC"),
            config_entries=types.SimpleNamespace(async_entries=lambda domain: entries),
        )
        draft = get_draft(hass, c)
        self.assertEqual(draft["target_pct"], 80)
        set_draft(hass, "A", "target_pct", 95)
        set_draft(hass, "A", "manual_soc", 42)
        self.assertEqual(get_draft(hass, c)["target_pct"], 95)
        records["A"] = Assignment("V", 1)
        reset = get_draft(hass, c)
        self.assertEqual(reset["target_pct"], 80)
        self.assertIsNone(reset.get("manual_soc"))
        records["A"] = Assignment("guest", 2)
        guest = get_draft(hass, c)
        self.assertEqual(guest["assignment_status"], "guest")
        self.assertIsNone(guest.get("manual_soc"))
        self.assertIsNone(guest.get("guest_amount"))

    def test_planning_controls_have_no_hardware_service_calls(self):
        from pathlib import Path
        root = Path(__file__).resolve().parents[1] / "custom_components/wattnav"
        sources = "\n".join((root / name).read_text() for name in (
            "number.py", "select.py", "datetime.py", "button.py", "energy/controls.py"))
        self.assertNotIn("hass.services.call", sources)
        self.assertNotIn("async_call", sources)

    def test_multi_vehicle_priority_and_deficit(self):
        v, a, b = vehicle("V"), charger("A", "V"), charger("B")
        entries = [v,a,b]
        goals = {"A": validate_goal(known_input(), a, entries, NOW, True),
                 "B": validate_goal(guest_input(required=False, guest_amount=6), b, entries, NOW, False)}
        snapshot = simulate(entries, goals, settings(), price_state(), NOW)
        self.assertEqual(snapshot.status, "partial")
        self.assertEqual(snapshot.result.unmet_kwh["EV 1"], 0)
        self.assertAlmostEqual(snapshot.result.unmet_kwh["EV 2"], 3)
        attrs = display_attributes(snapshot)
        self.assertEqual(attrs["price_basis"], "marginal_buy")
        self.assertEqual(attrs["slot_columns"], ["price_sek_kwh","EV 1","EV 2"])
        self.assertTrue(all(sum(row[1:]) <= 1.00001 for row in attrs["schedule"].values()))
        self.assertEqual(len(attrs["timeline"]), 96)
        self.assertIsNone(attrs["timeline"][8]["price_sek_kwh"])
        # No private titles, values or source IDs in downloaded diagnostics.
        self.assertNotIn("Local", str(redacted(snapshot)))
        self.assertNotIn("required_kwh", str(redacted(snapshot)))

    def test_confirmation_expiry_assignment_conflict_and_disconnect_latch(self):
        c = charger("A")
        goal = validate_goal(guest_input(), c, [c], NOW, False)
        invalidated = set()
        off = charger("A", plugged=False)
        simulate([off], {"A": goal}, settings(), price_state(), NOW, invalidated)
        again = simulate([c], {"A": goal}, settings(), price_state(), NOW, invalidated)
        self.assertEqual(again.details[0]["status"], "reconfirm_connection")
        later = NOW + timedelta(minutes=46)
        fresh = charger("A", seen=later)
        expired = simulate([fresh], {"A": goal}, settings(), price_state(), later)
        self.assertEqual(expired.details[0]["status"], "confirmation_expired")
        v, a, b = vehicle("V"), charger("A","V"), charger("B","V")
        with self.assertRaises(ValueError):
            validate_goal(known_input(), a, [v,a,b], NOW, True)
        switched = simulate([a,v], {"A": goal}, settings(), price_state(), NOW)
        self.assertEqual(switched.details[0]["status"], "assignment_changed")

    def test_local_datetime_and_dst(self):
        self.assertEqual(local_departure("2027-01-15 07:00:00", "Europe/Stockholm"),
                         datetime(2027, 1, 15, 6, tzinfo=UTC))
        for value in ("2027-03-28 02:30:00", "2027-10-31 02:30:00"):
            with self.assertRaises(ValueError):
                local_departure(value, "Europe/Stockholm")
        c = charger("A")
        goal = validate_goal(guest_input(departure="2027-01-15 07:00:00"), c, [c], NOW, False, "Europe/Stockholm")
        self.assertEqual(goal["departure"], "2027-01-15T06:00:00+00:00")

    def test_date_free_deadline_resolves_next_local_time_within_24_hours(self):
        now = datetime(2027, 1, 15, 12, 0, tzinfo=UTC)  # 13:00 in Stockholm
        self.assertEqual(local_time_deadline("18:30", "Europe/Stockholm", now),
                         datetime(2027, 1, 15, 17, 30, tzinfo=UTC))
        self.assertEqual(local_time_deadline("12:00", "Europe/Stockholm", now),
                         datetime(2027, 1, 16, 11, 0, tzinfo=UTC))
        exact_window = datetime(2027, 1, 15, 0, 0, tzinfo=UTC)
        self.assertEqual(local_time_deadline("01:00", "Europe/Stockholm", exact_window),
                         datetime(2027, 1, 16, 0, 0, tzinfo=UTC))
        for value in ("24:00", "7:30", "07:60", "not-a-time"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                local_time_deadline(value, "Europe/Stockholm", now)

    def test_date_free_deadline_rejects_dst_gaps_repeats_and_over_24_hours(self):
        # 02:30 does not exist on the Stockholm spring-forward date.
        spring_now = datetime(2027, 3, 28, 0, 0, tzinfo=UTC)
        with self.assertRaises(ValueError):
            local_time_deadline("02:30", "Europe/Stockholm", spring_now)
        # 02:30 occurs twice on the fall-back date; do not choose a fold.
        fall_now = datetime(2027, 10, 31, 0, 0, tzinfo=UTC)
        with self.assertRaises(ValueError):
            local_time_deadline("02:30", "Europe/Stockholm", fall_now)
        # The next local 10:00 is 24.5 elapsed hours away across fall-back.
        with self.assertRaises(ValueError):
            local_time_deadline("10:00", "Europe/Stockholm",
                                datetime(2027, 10, 30, 8, 30, tzinfo=UTC))

    def test_goal_deadline_is_limited_to_24_hours_at_validation_boundary(self):
        c = charger("A")
        accepted = validate_goal(guest_input(departure=(NOW + timedelta(hours=24)).isoformat()),
                                 c, [c], NOW, False)
        self.assertEqual(accepted["departure"], (NOW + timedelta(hours=24)).isoformat())
        with self.assertRaises(GoalValidationError) as rejected:
            validate_goal(guest_input(departure=(NOW + timedelta(hours=24, seconds=1)).isoformat()),
                          c, [c], NOW, False)
        self.assertEqual(rejected.exception.reason, "invalid_deadline")

    def test_local_deadline_contract_accepts_other_zone_and_rejects_its_dst_gaps(self):
        self.assertEqual(local_departure("2027-01-15 07:00:00", "America/New_York"),
                         datetime(2027, 1, 15, 12, tzinfo=UTC))
        for value in ("2027-03-14 02:30:00", "2027-11-07 01:30:00"):
            with self.assertRaises(ValueError):
                local_departure(value, "America/New_York")

    def test_measured_same_session_pauses_on_missing_soc_then_resumes(self):
        v, c = vehicle("V"), charger("A", "V")
        goal = validate_goal(known_input(manual_soc=50), c, [c,v], NOW, True)
        later = NOW + timedelta(minutes=46)
        c = charger("A", "V", seen=later)
        fresh = vehicle("V", measured_at=later)
        result = simulate([c,fresh], {"A":goal}, settings(), price_state(observed=later), later)
        self.assertEqual(result.details[0]["status"], "measured")
        unknown = vehicle("V", "ha_observation", None, value=None)
        expiry_latch = set()
        result = simulate([c,unknown], {"A":goal}, settings(), price_state(observed=later), later, expiry_latch)
        self.assertEqual(result.details[0]["status"], "soc_unconfirmed")
        resumed = simulate([c,fresh], {"A":goal}, settings(), price_state(observed=later), later, expiry_latch)
        self.assertEqual(resumed.details[0]["status"], "measured")
        self.assertNotIn(("A", goal["confirmed_at"]), expiry_latch)
        invalidated = set()
        simulate([charger("A", "V", plugged=False, seen=later),fresh], {"A":goal}, settings(), None, later, invalidated)
        result = simulate([c,fresh], {"A":goal}, settings(), price_state(observed=later), later, invalidated)
        self.assertEqual(result.details[0]["status"], "reconfirm_connection")

    def test_manual_soc_45_minute_boundary_is_unchanged(self):
        c = charger("A", "V")
        v = vehicle("V", "ha_observation", None, value=None)
        goal = validate_goal(known_input(manual_soc=40), c, [c, v], NOW, True)
        at_limit = NOW + timedelta(minutes=45)
        result = simulate([charger("A", "V", seen=at_limit), v], {"A": goal}, settings(),
                          price_state(observed=at_limit), at_limit)
        self.assertEqual(result.details[0]["status"], "manual_estimate")
        after_limit = NOW + timedelta(minutes=46)
        result = simulate([charger("A", "V", seen=after_limit), v], {"A": goal}, settings(),
                          price_state(observed=after_limit), after_limit)
        self.assertEqual(result.details[0]["status"], "confirmation_expired")

    def test_native_horizon_and_summary_with_no_goals(self):
        h = price_horizon(price_state(), settings(), NOW)
        native = {**settings(), "price_format":"nordpool", "price_source":"synthetic-entry"}
        snapshot = simulate([], {}, native, h, NOW)
        self.assertEqual(snapshot.status, "no_goals")
        self.assertEqual(display_attributes(snapshot)["usable_price_slots"], 8)
        c = charger("A")
        goal = validate_goal(guest_input(), c, [c], NOW, False)
        result = simulate([c], {"A":goal}, native, h, NOW)
        summary = display_attributes(result)["goal_summary"][0]
        self.assertEqual(summary["planned_kwh"], 3)
        self.assertEqual(summary["unmet_kwh"], 0)

    def test_per_goal_outcome_distinguishes_complete_partial_no_allocation_and_satisfied(self):
        from offline_ev_advisory.energy.assignment_store import Assignment
        c = charger("A")
        assigned = {"A": Assignment("guest", 3)}
        goal = validate_goal(guest_input(), c, [c], NOW, False, assignment="guest",
                             assignment_generation=3, assignments=assigned)

        complete = display_attributes(simulate([c], {"A": goal}, settings(), price_state(), NOW,
                                               assignments=assigned))["goal_summary"][0]
        self.assertEqual(complete["plan_outcome"], "complete")
        self.assertEqual(complete["connection_state"], "connected")
        self.assertEqual((complete["assignment_id"], complete["assignment_generation"]), ("guest", 3))

        partial = display_attributes(simulate([c], {"A": goal}, settings(site_kw=1), price_state(), NOW,
                                              assignments=assigned))["goal_summary"][0]
        self.assertEqual(partial["plan_outcome"], "partial")
        self.assertEqual((partial["planned_kwh"], partial["unmet_kwh"]), (2, 1))
        self.assertIsNotNone(partial["last_slot_end_utc"])

        too_soon = validate_goal(guest_input(departure=(NOW + timedelta(minutes=5)).isoformat()),
                                 c, [c], NOW, False, assignment="guest",
                                 assignment_generation=3, assignments=assigned)
        no_allocation = display_attributes(simulate([c], {"A": too_soon}, settings(), price_state(), NOW,
                                                    assignments=assigned))["goal_summary"][0]
        self.assertEqual(no_allocation["plan_outcome"], "no_allocation")
        self.assertEqual(no_allocation["planned_kwh"], 0)
        self.assertGreater(no_allocation["unmet_kwh"], 0)
        self.assertIsNone(no_allocation["last_slot_end_utc"])

        v = vehicle("V")
        known = charger("K", "V")
        satisfied_goal = validate_goal(known_input(target_pct=50), known, [known, v], NOW, True)
        satisfied = display_attributes(simulate([known, v], {"K": satisfied_goal}, settings(),
                                                 price_state(), NOW))["goal_summary"][0]
        self.assertEqual(satisfied["plan_outcome"], "already_satisfied")
        self.assertEqual((satisfied["planned_kwh"], satisfied["unmet_kwh"]), (0, 0))
        satisfied_without_prices = display_attributes(simulate(
            [known, v], {"K": satisfied_goal}, settings(), price_state(n=0), NOW
        ))["goal_summary"][0]
        self.assertEqual(satisfied_without_prices["plan_outcome"], "already_satisfied")
        self.assertEqual(satisfied_without_prices["planned_kwh"], 0)

    def test_authorization_waiting_goal_stays_connected_without_actual_power(self):
        c = charger("A", "guest")
        goal = validate_goal(guest_input(), c, [c], NOW, False)
        c.runtime_data.data.readings["status"] = Observation("awaiting_authorization", NOW)
        c.runtime_data.data.readings["pilot"] = Observation("b", NOW)
        c.runtime_data.data.readings["power_kw"] = Observation(None, NOW)
        result = simulate([c], {"A": goal}, settings(), price_state(), NOW)
        detail = display_attributes(result)["goal_summary"][0]
        self.assertEqual(detail["connection_state"], "connected")
        self.assertIsNone(actual_ev_power([c], NOW)["power_kw"])

    def test_expired_goal_does_not_publish_connection_continuity(self):
        c = charger("A", "guest")
        goal = validate_goal(guest_input(), c, [c], NOW, False)
        goal["confirmed_at"] = (NOW - timedelta(hours=1)).isoformat()
        c.runtime_data.data.readings["status"] = Observation("awaiting_authorization", NOW)
        c.runtime_data.data.readings["pilot"] = Observation("b", NOW)
        c.runtime_data.data.readings["power_kw"] = Observation(None, NOW)
        result = simulate([c], {"A": goal}, settings(), price_state(), NOW)
        detail = display_attributes(result)["goals"][0]
        self.assertEqual(detail["status"], "confirmation_expired")
        self.assertNotEqual(detail.get("connection_state"), "connected")

    def test_equalizer_context_never_changes_budget(self):
        from offline_ev_advisory.providers.equalizer.model import EqualizerSnapshot
        c = charger("A")
        goal = validate_goal(guest_input(), c, [c], NOW, False)
        meter = entry("M", "equalizer", snapshot=EqualizerSnapshot({
            "import_kw": Observation(20, NOW), "export_kw": Observation(0, NOW),
            "current_l1": Observation(23, NOW), "online": Observation(True, NOW)}, NOW, True))
        baseline = simulate([c], {"A": goal}, settings(), price_state(), NOW)
        observed = simulate([c, meter], {"A": goal}, settings(), price_state(), NOW)
        self.assertEqual(observed.result.allocations, baseline.result.allocations)
        self.assertEqual(display_attributes(observed)["equalizer_observation"]["current_l1"], 23)
        self.assertEqual(display_attributes(observed)["assumed_ev_budget_kw"], 4)
        self.assertNotIn("import_kw", str(redacted(observed)))

    def test_bad_price_and_no_goals_are_not_zero_cost(self):
        c = charger("A")
        goal = validate_goal(guest_input(), c, [c], NOW, False)
        self.assertEqual(simulate([c], {}, settings(), None, NOW).status, "no_goals")
        self.assertEqual(simulate([c], {"A": goal}, settings(), None, NOW).status, "waiting_for_prices")
        invalid = simulate([c], {"A": goal}, settings(), price_state(unit="EUR"), NOW)
        self.assertEqual(invalid.status, "invalid_inputs")
        self.assertIsNone(invalid.result)

    def test_diagnostics_price_counts_actual_observation_and_signed_values(self):
        state = price_state(fmt="raw_spot", observed=NOW - timedelta(minutes=10), n=3)
        rows = state.attributes["raw_today"]
        rows[0]["value"] = -.1
        rows[1]["value"] = 0
        rows[2]["value"] = .4
        report = redacted(simulate([], {}, settings("raw_spot"), state, NOW))
        summary = report["price_summary"]
        self.assertEqual(report["status"], "no_goals")
        self.assertEqual((summary["usable_price_slots"], summary["missing_price_slots"]), (3, 93))
        self.assertEqual(summary["negative_price_slots"], 1)
        self.assertEqual(summary["spot_min_sek_kwh"], -.1)
        self.assertEqual(summary["spot_max_sek_kwh"], .4)
        self.assertAlmostEqual(summary["spot_mean_sek_kwh"], .1)
        self.assertEqual(summary["latest_price_observed_at_utc"], (NOW-timedelta(minutes=10)).isoformat())
        self.assertEqual(report["spot_sek_kwh"][:4], [-.1, 0, .4, None])
        self.assertTrue(all(x is None for x in report["buy_sek_kwh"]))
        self.assertIsNone(report["plan"]["estimated_cost_sek"])
        self.assertNotIn("sensor.synthetic", json.dumps(report))

    def test_diagnostics_missing_and_invalid_are_not_zero_prices(self):
        report = redacted(simulate([], {}, settings(), None, NOW))
        summary = report["price_summary"]
        self.assertEqual(summary["usable_price_slots"], 0)
        self.assertEqual(summary["missing_price_slots"], 96)
        for key in ("spot_min_sek_kwh", "spot_max_sek_kwh", "spot_mean_sek_kwh",
                    "latest_price_observed_at_utc"):
            self.assertIsNone(summary[key])
        self.assertTrue(all(p is None for p in report["spot_sek_kwh"]))
        invalid = redacted(simulate([], {}, settings(), price_state(unit="EUR"), NOW))
        self.assertIsNone(invalid["price_summary"])
        self.assertIsNone(invalid["plan"])
        self.assertIsNone(redacted(None)["plan"])

    def test_diagnostics_anonymous_multi_vehicle_schedule_cost_and_deadline(self):
        v = vehicle("private-vehicle")
        a, b = charger("private-charger", v.entry_id), charger("private-guest")
        entries = [v, a, b]
        goals = {a.entry_id: validate_goal(known_input(), a, entries, NOW, True),
                 b.entry_id: validate_goal(guest_input(required=False, guest_amount=6), b, entries, NOW, False)}
        state = price_state("raw_spot", n=8)
        state.attributes["raw_today"][0]["value"] = -.25
        snapshot = simulate(entries, goals, settings("raw_spot"), state, NOW)
        local = display_attributes(snapshot)
        self.assertEqual(local["goal_summary"][0]["target_pct"], 60)
        self.assertEqual(local["goal_summary"][0]["confirmation_basis"], "measured")
        self.assertEqual(local["goal_summary"][1]["confirmation_basis"], "manual_estimate")
        report = redacted(snapshot)
        encoded = json.dumps(report, allow_nan=False)
        for secret in ("private-", "Local", "confirmed_at", "manual_soc", "target_pct",
                       "vehicle", "charger", "import_kw", "source_device", "sensor.synthetic"):
            self.assertNotIn(secret, encoded)
        plan = report["plan"]
        self.assertEqual(plan["price_basis"], "spot_only")
        self.assertEqual({g["alias"] for g in plan["goals"]}, {"EV 1", "EV 2"})
        self.assertTrue(all(g["deadline_slot_exclusive"] == 8 for g in plan["goals"]))
        self.assertTrue(all(sum(row.values()) <= 1.00001
                            for row in plan["schedule_kwh_by_slot"].values()))
        cost = sum(sum(row.values()) * report["spot_sek_kwh"][int(i)]
                   for i, row in plan["schedule_kwh_by_slot"].items())
        self.assertAlmostEqual(cost, plan["estimated_cost_sek"])
        for goal in plan["goals"]:
            self.assertAlmostEqual(goal["planned_kwh"] + goal["unmet_kwh"], goal["energy_needed_kwh"])
            self.assertTrue(all(int(i) < goal["deadline_slot_exclusive"]
                                for i, row in plan["schedule_kwh_by_slot"].items() if goal["alias"] in row))

    def test_diagnostics_inactive_goal_not_false_zero(self):
        c = charger("A")
        goal = validate_goal(guest_input(), c, [c], NOW, False)
        report = redacted(simulate([charger("A", plugged=False)], {"A": goal},
                                   settings(), price_state(), NOW))
        result = report["plan"]["goals"][0]
        self.assertEqual(result["status"], "connection_unconfirmed")
        self.assertIsNone(result["planned_kwh"])
        self.assertIsNone(result["energy_needed_kwh"])
        self.assertEqual(report["plan"]["schedule_kwh_by_slot"], {})


class DiagnosticEntryTests(unittest.IsolatedAsyncioTestCase):
    async def test_real_diagnostic_entry_wrapper_preserves_no_goals_price_evidence(self):
        from offline_ev_advisory.diagnostics import async_get_config_entry_diagnostics
        snapshot = simulate([], {}, settings(), price_state(), NOW)
        planner_entry = entry("private-entry", "ev_advisory",
                              data={"settings": {"price_source": "private-entity"}},
                              options={"private": "private-options"}, snapshot=snapshot)
        output = await async_get_config_entry_diagnostics(None, planner_entry)
        self.assertEqual(output["version"], "0.4.0")
        self.assertEqual(output["provider"], "ev_advisory")
        self.assertTrue(output["last_update_success"])
        self.assertEqual(output["goal_count"], 0)
        self.assertEqual(output["price_summary"]["usable_price_slots"], 8)
        self.assertNotIn("private-", json.dumps(output, allow_nan=False))
        planner_entry.runtime_data.last_update_success = False
        output = await async_get_config_entry_diagnostics(None, planner_entry)
        self.assertFalse(output["last_update_success"])


if __name__ == "__main__":
    unittest.main()
