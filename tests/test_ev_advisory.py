"""HA-independent adapter/regression cases; all data synthetic."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys
import types
import unittest

ROOT = Path(__file__).resolve().parents[1] / "custom_components/wattnav"
package = types.ModuleType("offline_ev_advisory")
package.__path__ = [str(ROOT)]
sys.modules[package.__name__] = package

from offline_ev_advisory.energy.ev_inputs import (
    validate_settings, validate_goal, price_horizon, prepare_scenario, known_need, ChargeLimitError, local_departure)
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


def settings(fmt="explicit"):
    return validate_settings({"price_source": "sensor.synthetic", "price_area": "XX1", "price_format": fmt,
                              "site_kw": 4, "horizon_hours": 24}, "Europe/Stockholm")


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
        with self.assertRaises(ValueError):
            validate_goal(guest_input(), off, [off], NOW, False)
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


if __name__ == "__main__":
    unittest.main()
