"""HA-independent adapter/regression cases; all data synthetic."""
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sys
import types
import unittest

ROOT = Path(__file__).resolve().parents[1] / "custom_components/wattnav"
package = types.ModuleType("offline_ev_advisory")
package.__path__ = [str(ROOT)]
sys.modules[package.__name__] = package

from offline_ev_advisory.energy.ev_inputs import (
    validate_settings, validate_goal, price_horizon, prepare_scenario, known_need,
    ChargeLimitError, GoalValidationError, local_departure)
from offline_ev_advisory.energy.ev_runtime import simulate, display_attributes, redacted
from offline_ev_advisory.providers.easee.model import ChargerSnapshot, Observation
from offline_ev_advisory.providers.volkswagen.model import Snapshot, Reading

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


def vehicle(key, source="field_timestamp", measured_at=NOW):
    return entry(key, "volkswagen", snapshot=Snapshot("data_received", readings={
        "soc": Reading(50, measured_at, source), "target_soc": Reading(80, measured_at, source)}))


def settings(fmt="explicit", site_kw=4):
    return validate_settings({"price_source": "sensor.synthetic", "price_area": "XX1", "price_format": fmt,
                              "site_kw": site_kw, "horizon_hours": 24}, "Europe/Stockholm")


def price_state(fmt="explicit", unit="SEK/kWh", observed=NOW, n=8):
    rows = []
    for i in range(n):
        start = NOW + timedelta(minutes=15*i)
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
        for state in (None, price_state(observed=NOW + timedelta(seconds=1)),
                      price_state(observed=NOW - timedelta(hours=49))):
            self.assertFalse(any(slot.interval for slot in price_horizon(state, settings(), NOW).slots))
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

    def test_known_soc_and_reported_charge_limit(self):
        v, c = vehicle("V"), charger("A", "V")
        with self.assertRaises(ChargeLimitError):
            validate_goal(known_input(target_pct=90), c, [c,v], NOW, True)
        goal = validate_goal(known_input(), c, [c,v], NOW, True)
        need, quality = known_need(goal, v, NOW)
        self.assertEqual((need, quality), (5, "measured"))
        v.runtime_data.data = vehicle("V", "ha_observation", None).runtime_data.data
        self.assertEqual(known_need(goal, v, NOW), (None, "soc_unconfirmed"))
        goal = validate_goal(known_input(manual_soc=40), c, [c,v], NOW, True)
        self.assertEqual(known_need(goal, v, NOW), (10, "manual_estimate"))

    def test_goal_validation_exposes_stable_non_sensitive_reasons(self):
        v, c = vehicle("V", "ha_observation", None), charger("A", "V")
        cases = ((known_input(capacity_kwh=None), "missing_capacity"),
                 (known_input(strategy="finish_by"), "missing_soc"),
                 (guest_input(departure="not-a-date"), "invalid_deadline"))
        for data, reason in cases:
            with self.subTest(reason=reason):
                with self.assertRaises(GoalValidationError) as rejected:
                    validate_goal(data, c, [c, v], NOW, True)
                self.assertEqual(rejected.exception.reason, reason)

    def test_goal_validation_distinguishes_confirmed_connection_from_missing_power(self):
        c = charger("A")
        c.runtime_data.data.readings.pop("power_kw")
        with self.assertRaises(GoalValidationError) as rejected:
            validate_goal(guest_input(), c, [c], NOW, False)
        self.assertEqual(rejected.exception.reason, "source_unavailable")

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

    def test_actual_ev_power_requires_all_current_configured_chargers(self):
        from offline_ev_advisory.energy.ev_inputs import actual_ev_power
        first, second = charger("A"), charger("B")
        first.runtime_data.data.readings["power_kw"] = Observation(3.2, NOW)
        second.runtime_data.data.readings["power_kw"] = Observation(1.1, NOW)
        self.assertAlmostEqual(actual_ev_power([first, second], NOW)["power_kw"], 4.3)
        second.runtime_data.data.readings["power_kw"] = Observation(1.1, NOW - timedelta(minutes=11))
        self.assertIsNone(actual_ev_power([first, second], NOW)["power_kw"])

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

    def test_local_deadline_contract_accepts_other_zone_and_rejects_its_dst_gaps(self):
        self.assertEqual(local_departure("2027-01-15 07:00:00", "America/New_York"),
                         datetime(2027, 1, 15, 12, tzinfo=UTC))
        for value in ("2027-03-14 02:30:00", "2027-11-07 01:30:00"):
            with self.assertRaises(ValueError):
                local_departure(value, "America/New_York")

    def test_measured_same_session_remains_valid_but_manual_expires(self):
        v, c = vehicle("V"), charger("A", "V")
        goal = validate_goal(known_input(manual_soc=50), c, [c,v], NOW, True)
        later = NOW + timedelta(minutes=46)
        c = charger("A", "V", seen=later)
        fresh = vehicle("V", measured_at=later)
        result = simulate([c,fresh], {"A":goal}, settings(), price_state(observed=later), later)
        self.assertEqual(result.details[0]["status"], "measured")
        unknown = vehicle("V", "ha_observation", None)
        expiry_latch = set()
        result = simulate([c,unknown], {"A":goal}, settings(), price_state(observed=later), later, expiry_latch)
        self.assertEqual(result.details[0]["status"], "confirmation_expired")
        resumed = simulate([c,fresh], {"A":goal}, settings(), price_state(observed=later), later, expiry_latch)
        self.assertEqual(resumed.details[0]["status"], "reconfirm_connection")
        invalidated = set()
        simulate([charger("A", "V", plugged=False, seen=later),fresh], {"A":goal}, settings(), None, later, invalidated)
        result = simulate([c,fresh], {"A":goal}, settings(), price_state(observed=later), later, invalidated)
        self.assertEqual(result.details[0]["status"], "reconfirm_connection")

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
        self.assertEqual(output["version"], "0.3.6")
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
