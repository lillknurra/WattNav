"""Synthetic charger inputs and assignment regressions."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys
import types
import unittest

package = types.ModuleType("wattnav_easee_tests")
package.__path__ = [str(Path(__file__).resolve().parents[1] / "custom_components/wattnav/providers")]
sys.modules[package.__name__] = package
from wattnav_easee_tests.easee.model import (
    SOURCE_KEYS, assignment_state, connection_assessment, connection_diagnosis,
    connection_transition, read_snapshot, remember_connection_interruption,
    retain_last_known, retain_last_known_connection, validate_sources, vehicle_entries,
)

NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)
SOURCES = {k: f"{d}.test_{k}" for k, (d, _) in SOURCE_KEYS.items()}


def state(value, unit=None, age=0):
    return types.SimpleNamespace(state=value, attributes={"unit_of_measurement": unit},
                                 last_updated=NOW - timedelta(minutes=age))


def entry(key, provider=None, assignment=None, disabled=False):
    return types.SimpleNamespace(entry_id=key, title=key,
                                 data={"provider": provider} if provider else {},
                                 options={"assignment": assignment} if assignment else {},
                                 disabled_by=disabled)


class EaseeTests(unittest.TestCase):
    def setUp(self):
        self.records = {SOURCES[k]: types.SimpleNamespace(platform="easee", device_id="charger",
                         translation_key=t) for k, (_, t) in SOURCE_KEYS.items()}
        self.states = {SOURCES[k]: state(v, unit) for k, v, unit in [
            ("status", "charging", None), ("power_kw", "11000", "W"),
            ("session_kwh", "2400", "Wh"), ("pilot", "c", None), ("online", "on", None)]}

    def snapshot(self, sources=SOURCES):
        return read_snapshot(sources, self.records.get, self.states.get, "charger", NOW)

    def test_connection_diagnosis_tracks_loss_recovery_and_explicit_disconnect(self):
        connected_snapshot = self.snapshot()
        connected = connection_diagnosis(connected_snapshot, NOW)
        self.assertEqual(connected["state"], "connected")
        self.assertEqual(connected["reason"], "connection_confirmed")
        initial = connection_transition(None, connected, NOW)
        self.assertEqual(initial["from_state"], "not_observed")
        self.assertEqual(initial["to_state"], "connected")

        self.states[SOURCES["status"]] = state("unavailable")
        unavailable = retain_last_known(connected_snapshot, self.snapshot())
        lost = connection_diagnosis(unavailable, NOW)
        self.assertEqual(lost["state"], "unknown")
        self.assertEqual(lost["reason"], "source_unavailable")
        self.assertEqual(lost["source_reasons"]["status"], "source_unavailable")
        self.assertIn("status", lost["source_observed_at"])
        transition = connection_transition(connected, lost, NOW + timedelta(seconds=30))
        self.assertEqual((transition["from_state"], transition["to_state"]),
                         ("connected", "unknown"))
        self.assertEqual(transition["reason"], "source_unavailable")

        self.states[SOURCES["status"]] = state("awaiting_start")
        recovered = connection_diagnosis(self.snapshot(), NOW)
        self.assertEqual(recovered["state"], "connected")
        self.assertEqual(recovered["reason"], "charger_waiting")
        recovery = connection_transition(lost, recovered, NOW + timedelta(minutes=1))
        self.assertEqual((recovery["from_state"], recovery["to_state"]),
                         ("unknown", "connected"))
        remapped = {**recovered, "source_entities": {"status": "sensor.other_status"}}
        previous_mapping = {**recovered, "source_entities": {"status": "sensor.old_status"}}
        source_change = connection_transition(previous_mapping, remapped, NOW + timedelta(minutes=2))
        self.assertTrue(source_change["source_changed"])
        self.assertEqual(source_change["source_entities"]["status"], "sensor.other_status")

        self.states[SOURCES["status"]] = state("disconnected")
        self.states[SOURCES["pilot"]] = state("a")
        disconnected = connection_diagnosis(self.snapshot(), NOW)
        self.assertEqual(disconnected["state"], "disconnected")
        self.assertEqual(disconnected["reason"], "explicit_disconnect")

    def test_connection_diagnosis_identifies_source_mismatch_without_old_value(self):
        status_record = self.records[SOURCES["status"]]
        status_record.device_id = "another-charger"
        diagnosis = connection_diagnosis(self.snapshot(), NOW)
        self.assertEqual(diagnosis["state"], "unknown")
        self.assertEqual(diagnosis["reason"], "source_mismatch")
        self.assertIsNone(diagnosis["charger_status"])

    def test_connection_diagnosis_distinguishes_missing_unavailable_and_stale(self):
        status_id = SOURCES["status"]
        record = self.records.pop(status_id)
        missing_snapshot = read_snapshot(SOURCES, self.records.get, self.states.get, "charger", NOW)
        missing = connection_diagnosis(missing_snapshot, NOW)
        self.assertEqual(missing["reason"], "source_missing")

        self.records[status_id] = record
        self.states[status_id] = state("unknown")
        unavailable = connection_diagnosis(self.snapshot(), NOW)
        self.assertEqual(unavailable["reason"], "source_unavailable")

        self.states[status_id] = state("awaiting_start", age=11)
        stale = connection_diagnosis(self.snapshot(), NOW)
        self.assertEqual(stale["reason"], "stale")
        self.assertEqual(stale["state"], "unknown")

    def test_current_offline_signal_overrides_an_old_connection_candidate(self):
        self.states[SOURCES["status"]] = state("awaiting_start", age=11)
        self.states[SOURCES["pilot"]] = state("b", age=11)
        self.states[SOURCES["online"]] = state("off")
        snapshot = self.snapshot()
        diagnosis = connection_diagnosis(snapshot, NOW)
        self.assertEqual(diagnosis["reason"], "charger_offline")
        self.assertEqual(retain_last_known_connection(
            None, diagnosis, candidate=snapshot.last_known_connection(NOW))["state"], "unknown")

    def test_connection_history_survives_age_and_source_change_still_clears_it(self):
        connected = connection_diagnosis(self.snapshot(), NOW)
        connected["source_entities"] = {"status": SOURCES["status"], "pilot": SOURCES["pilot"]}
        history = retain_last_known_connection(None, connected)
        self.assertEqual(history["state"], "connected")

        # Once the live source crosses the ten-minute threshold, retain only
        # the historical classification; current diagnosis remains unknown.
        self.states[SOURCES["status"]] = state("awaiting_start", age=11)
        self.states[SOURCES["pilot"]] = state("c", age=11)
        stale_snapshot = self.snapshot()
        stale = connection_diagnosis(stale_snapshot, NOW)
        stale["source_entities"] = connected["source_entities"]
        self.assertEqual(stale["state"], "unknown")
        self.assertEqual(retain_last_known_connection(history, stale)["state"], "connected")
        self.assertEqual(retain_last_known_connection(
            None, stale, candidate=stale_snapshot.last_known_connection(NOW))["state"],
            "connected")

        # A cold-start coordinator can recover a coherent, old HA state for
        # display even though live connection assessment remains unknown.
        very_old = 30 * 24 * 60
        self.states[SOURCES["status"]] = state("awaiting_start", age=very_old)
        self.states[SOURCES["pilot"]] = state("c", age=very_old)
        very_old_snapshot = self.snapshot()
        very_old_diagnosis = connection_diagnosis(very_old_snapshot, NOW)
        very_old_diagnosis["source_entities"] = connected["source_entities"]
        self.assertEqual(very_old_diagnosis["state"], "unknown")
        self.assertEqual(retain_last_known_connection(
            None, very_old_diagnosis,
            candidate=very_old_snapshot.last_known_connection(NOW))["state"], "connected")

        # A newer explicit disconnect replaces the previous connected state.
        self.states[SOURCES["status"]] = state("disconnected")
        self.states[SOURCES["pilot"]] = state("a")
        disconnected = connection_diagnosis(self.snapshot(), NOW)
        disconnected["source_entities"] = connected["source_entities"]
        history = retain_last_known_connection(history, disconnected)
        self.assertEqual(history["state"], "disconnected")

        # A current explicit disconnect is decisive even if another optional
        # source is unavailable in the same snapshot.
        disconnected["source_reasons"] = {"status": "observed", "pilot": "source_unavailable"}
        self.assertEqual(retain_last_known_connection(None, disconnected)["state"], "disconnected")

        unavailable = {**stale, "reason": "source_unavailable"}
        self.assertEqual(retain_last_known_connection(history, unavailable)["state"], "disconnected")
        remapped = {**stale, "source_entities": {"status": "sensor.other", "pilot": SOURCES["pilot"]}}
        self.assertEqual(retain_last_known_connection(history, remapped)["state"], "unknown")

        missing = {**stale, "reason": "source_missing"}
        self.assertEqual(retain_last_known_connection(history, missing)["state"], "unknown")

    def test_validate_one_device_and_semantic_keys(self):
        self.assertEqual(validate_sources(SOURCES, self.records.get), "charger")
        for field, value in [("device_id", "other"), ("platform", "wattnav"),
                             ("translation_key", "lifetime_energy")]:
            record = self.records[SOURCES["session_kwh"]]
            original = getattr(record, field)
            setattr(record, field, value)
            with self.assertRaises(ValueError):
                validate_sources(SOURCES, self.records.get)
            self.assertIsNone(self.snapshot().signal("session_kwh", NOW))
            setattr(record, field, original)
        with self.assertRaises(ValueError):
            validate_sources({"status": SOURCES["status"]}, self.records.get)

    def test_active_power_and_session_units(self):
        d = self.snapshot()
        self.assertTrue(d.signal("plugged", NOW))
        self.assertTrue(d.signal("charging", NOW))
        self.assertEqual(d.signal("power_kw", NOW), 11)
        self.assertEqual(d.signal("session_kwh", NOW), 2.4)
        self.assertIsNone(d.signal("power_kw", NOW + timedelta(minutes=11)))

    def test_expired_reading_is_retained_but_repeated_ha_report_refreshes_age(self):
        old = state("awaiting_authorization", age=11)
        self.states[SOURCES["status"]] = old
        stale = self.snapshot()
        self.assertIn("status", stale.readings)
        self.assertIsNone(stale.value("status", NOW))
        self.assertTrue(stale.age_only_connection_gap(NOW))

        repeated = state("awaiting_authorization", age=11)
        repeated.last_reported = NOW
        self.states[SOURCES["status"]] = repeated
        current = self.snapshot()
        self.assertEqual(current.value("status", NOW), "awaiting_authorization")
        self.assertFalse(current.readings["status"].expired(NOW))

    def test_latest_value_is_plannable_but_not_current_live_evidence(self):
        self.states[SOURCES["status"]] = state("awaiting_start", age=30 * 24 * 60)
        self.states[SOURCES["power_kw"]] = state("0", "kW", age=30 * 24 * 60)
        snapshot = self.snapshot()
        self.assertIsNone(snapshot.value("status", NOW))
        self.assertEqual(snapshot.latest_value("status", NOW), "awaiting_start")
        self.assertEqual(snapshot.latest_value("power_kw", NOW), 0)
        self.assertEqual(snapshot.quality_for("power_kw", NOW), "stale")
        self.assertEqual(snapshot.status_quality(NOW), "stale")
        self.assertEqual(snapshot.source_reason_for("status", NOW), "stale")
        self.assertEqual(connection_assessment(snapshot, NOW, allow_status_only=True), "unknown")

    def test_source_loss_retains_previous_value_with_original_age(self):
        previous = self.snapshot()
        self.states[SOURCES["status"]] = state("unavailable", age=0)
        self.states[SOURCES["power_kw"]] = state("unavailable", "kW", age=0)
        lost = read_snapshot(SOURCES, self.records.get, self.states.get, "charger", NOW)
        retained = retain_last_known(previous, lost)
        self.assertIsNone(retained.latest_value("status", NOW))
        self.assertIsNone(retained.latest_value("power_kw", NOW))
        self.assertIsNone(retained.value("status", NOW))
        self.assertEqual(retained.quality_for("power_kw", NOW), "unavailable")
        self.assertEqual(retained.status_quality(NOW), "unavailable")
        self.assertEqual(connection_assessment(retained, NOW), "unknown")
        self.assertEqual(retained.source_reason_for("power_kw", NOW), "source_unavailable")
        self.assertEqual(retained.readings["status"].observed_at, NOW)

    def test_missing_and_mismatched_sources_do_not_expose_retained_values(self):
        previous = self.snapshot()

        previous_record = self.records.pop(SOURCES["power_kw"])
        missing = retain_last_known(
            previous, read_snapshot(SOURCES, self.records.get, self.states.get, "charger", NOW))
        self.assertIsNone(missing.latest_value("power_kw", NOW))
        self.assertEqual(missing.source_reason_for("power_kw", NOW), "source_missing")

        previous_record.device_id = "different_device"
        self.records[SOURCES["power_kw"]] = previous_record
        mismatched = retain_last_known(
            previous, read_snapshot(SOURCES, self.records.get, self.states.get, "charger", NOW))
        self.assertIsNone(mismatched.latest_value("power_kw", NOW))
        self.assertEqual(mismatched.source_reason_for("power_kw", NOW), "source_mismatch")

    def test_invalid_replacement_source_does_not_expose_retained_value(self):
        previous = self.snapshot()
        self.states[SOURCES["power_kw"]] = state("11", "A")
        invalid = retain_last_known(
            previous, read_snapshot(SOURCES, self.records.get, self.states.get, "charger", NOW))
        self.assertIsNone(invalid.latest_value("power_kw", NOW))
        self.assertEqual(invalid.source_reason_for("power_kw", NOW), "invalid_value_or_unit")

        future = state("11", "kW")
        future.last_updated = NOW + timedelta(seconds=1)
        self.states[SOURCES["power_kw"]] = future
        invalid_time = retain_last_known(
            previous, read_snapshot(SOURCES, self.records.get, self.states.get, "charger", NOW))
        self.assertIsNone(invalid_time.latest_value("power_kw", NOW))
        self.assertEqual(invalid_time.source_reason_for("power_kw", NOW), "invalid_timestamp")

    def test_paused_connected_and_disconnected(self):
        self.states[SOURCES["status"]] = state("awaiting_start")
        self.states[SOURCES["pilot"]] = state("b")
        self.states[SOURCES["power_kw"]] = state("0", "kW")
        d = self.snapshot()
        self.assertTrue(d.signal("plugged", NOW))
        self.assertFalse(d.signal("charging", NOW))
        self.assertEqual(d.signal("power_kw", NOW), 0)
        self.states[SOURCES["status"]] = state("disconnected")
        self.states[SOURCES["pilot"]] = state("a")
        d = self.snapshot()
        self.assertFalse(d.signal("plugged", NOW))
        self.assertFalse(d.signal("charging", NOW))

    def test_shared_connection_assessment_uses_pilot_without_actual_power(self):
        self.states[SOURCES["status"]] = state("awaiting_authorization")
        self.states[SOURCES["pilot"]] = state("b")
        self.states[SOURCES["power_kw"]] = state("unavailable", "kW")
        snapshot = self.snapshot()
        self.assertEqual(connection_assessment(snapshot, NOW), "connected")
        self.assertIsNone(snapshot.signal("power_kw", NOW))

    def test_continuity_is_scoped_to_charger_and_assignment_generation(self):
        continuity = {"state": "connected", "charger_id": "charger-a",
                      "assignment_id": "vehicle-a", "assignment_generation": 7,
                      "current_assignment_id": "vehicle-a",
                      "current_assignment_generation": 7}
        self.assertEqual(connection_assessment(
            None, NOW, charger_id="charger-a", assignment_id="vehicle-a",
            assignment_generation=7, continuity=continuity), "connected")
        invalid_continuity = {**continuity, "current_assignment_generation": 8}
        self.assertEqual(connection_assessment(
            None, NOW, charger_id="charger-a", assignment_id="vehicle-a",
            assignment_generation=7, continuity=invalid_continuity), "unknown")
        for charger_id, assignment_id, generation in (
                ("charger-b", "vehicle-a", 7), ("charger-a", "vehicle-b", 7),
                ("charger-a", "vehicle-a", 8)):
            self.assertEqual(connection_assessment(
                None, NOW, charger_id=charger_id, assignment_id=assignment_id,
                assignment_generation=generation, continuity=continuity), "unknown")

    def test_observed_disconnect_overrides_matching_continuity(self):
        self.states[SOURCES["status"]] = state("disconnected")
        self.states[SOURCES["pilot"]] = state("a")
        continuity = {"state": "connected", "charger_id": "charger",
                      "assignment_id": "vehicle", "assignment_generation": 2,
                      "current_assignment_id": "vehicle",
                      "current_assignment_generation": 2}
        self.assertEqual(connection_assessment(
            self.snapshot(), NOW, charger_id="charger", assignment_id="vehicle",
            assignment_generation=2, continuity=continuity), "disconnected")
        self.assertEqual(connection_assessment(
            None, NOW, charger_id="charger", assignment_id="vehicle",
            assignment_generation=2, continuity=continuity,
            observed_disconnected=True), "disconnected")

    def test_insufficient_raw_signal_without_matching_plan_is_unknown(self):
        self.states[SOURCES["status"]] = state("awaiting_authorization")
        self.states[SOURCES["pilot"]] = state("unknown")
        snapshot = self.snapshot()
        self.assertEqual(connection_assessment(snapshot, NOW), "unknown")

    def test_interrupted_matching_plan_blocks_retained_connection(self):
        continuity = {"state": None, "status": "connection_paused",
                      "charger_id": "charger", "assignment_id": "vehicle",
                      "assignment_generation": 1, "current_assignment_id": "vehicle",
                      "current_assignment_generation": 1}
        self.assertEqual(connection_assessment(
            self.snapshot(), NOW, charger_id="charger", assignment_id="vehicle",
            assignment_generation=1, continuity=continuity), "unknown")
        self.assertEqual(connection_assessment(
            self.snapshot(), NOW, charger_id="charger", assignment_id="vehicle",
            assignment_generation=1, continuity={**continuity, "status": "measured"},
            observed_interrupted=True), "unknown")

    def test_pilotless_status_only_signal_preserves_binary_sensor_behavior(self):
        sources = {key: value for key, value in SOURCES.items() if key != "pilot"}
        self.states[SOURCES["status"]] = state("awaiting_authorization")
        self.states[SOURCES["power_kw"]] = state("unavailable", "kW")
        snapshot = self.snapshot(sources)
        self.assertTrue(snapshot.signal("plugged", NOW))
        self.assertEqual(connection_assessment(snapshot, NOW), "unknown")
        self.assertEqual(connection_assessment(snapshot, NOW, allow_status_only=True), "connected")

    def test_pilot_a_with_non_connection_status_preserves_off_binary_signal(self):
        self.states[SOURCES["status"]] = state("error")
        self.states[SOURCES["pilot"]] = state("a")
        snapshot = self.snapshot()
        self.assertFalse(snapshot.signal("plugged", NOW))
        self.assertEqual(connection_assessment(snapshot, NOW), "disconnected")

    def test_fault_unknown_without_pilot(self):
        sources = {k: v for k, v in SOURCES.items() if k != "pilot"}
        self.states[SOURCES["status"]] = state("error")
        self.assertIsNone(self.snapshot(sources).signal("plugged", NOW))
        self.assertIsNone(self.snapshot(sources).signal("charging", NOW))
        self.assertIsNone(self.snapshot().signal("charging", NOW))

    def test_disagreeing_status_and_pilot(self):
        self.states[SOURCES["pilot"]] = state("a")
        self.assertIsNone(self.snapshot().signal("plugged", NOW))
        self.assertIsNone(self.snapshot().signal("charging", NOW))

    def test_no_pilot_fallback(self):
        sources = {k: v for k, v in SOURCES.items() if k != "pilot"}
        self.assertTrue(self.snapshot(sources).signal("plugged", NOW))

    def test_offline_missing_stale_and_future(self):
        for offline in [state("off"), state("unavailable"), state("on", age=11), state("on", age=-1), None]:
            self.states[SOURCES["online"]] = offline
            d = self.snapshot()
            self.assertIsNone(d.signal("power_kw", NOW))
            self.assertIsNone(d.signal("plugged", NOW))
        self.states[SOURCES["online"]] = state("on")
        self.states[SOURCES["status"]] = state("offline")
        self.assertIsNone(self.snapshot().signal("power_kw", NOW))

    def test_quality_and_missing_pilot_are_conservative(self):
        self.assertEqual(self.snapshot().quality(NOW), "observed")
        self.states[SOURCES["online"]] = state("off")
        self.assertEqual(self.snapshot().quality(NOW), "offline")
        self.states[SOURCES["online"]] = state("on")
        self.states[SOURCES["status"]] = state("awaiting_start")
        self.states[SOURCES["pilot"]] = state("unknown")
        self.assertIsNone(self.snapshot().signal("plugged", NOW))
        self.assertIsNone(self.snapshot().signal("charging", NOW))
        self.states[SOURCES["status"]] = state("awaiting_start", age=11)
        self.assertEqual(self.snapshot().quality(NOW), "unavailable")

    def test_status_quality_separates_age_from_missing_and_source_loss(self):
        self.states[SOURCES["status"]] = state("awaiting_authorization", age=135)
        self.states[SOURCES["pilot"]] = state("b", age=135)
        self.states[SOURCES["online"]] = state("on")
        stale = self.snapshot()
        self.assertEqual(stale.status_quality(NOW), "stale")
        self.assertEqual(stale.readings["status"].value, "awaiting_authorization")
        self.assertEqual(stale.status_quality(NOW + timedelta(minutes=11)), "stale")

        self.states[SOURCES["online"]] = state("off")
        offline = self.snapshot()
        self.assertEqual(offline.readings["status"].value, "awaiting_authorization")
        self.assertEqual(offline.status_quality(NOW), "offline")

        self.states[SOURCES["online"]] = state("on")
        self.states[SOURCES["status"]] = state("unknown")
        self.assertEqual(self.snapshot().status_quality(NOW), "missing")
        without_online = {key: value for key, value in SOURCES.items() if key != "online"}
        self.assertEqual(self.snapshot(without_online).status_quality(NOW), "missing")

    def test_old_connection_remains_out_of_current_assessment_but_is_identified(self):
        self.states[SOURCES["status"]] = state("awaiting_start", age=30 * 24 * 60)
        self.states[SOURCES["pilot"]] = state("b", age=30 * 24 * 60)
        snapshot = self.snapshot()
        self.assertEqual(snapshot.last_known_connection(NOW), "connected")
        self.assertEqual(connection_assessment(snapshot, NOW), "unknown")
        self.assertEqual(snapshot.last_known_connection_observed_at(),
                         (NOW - timedelta(days=30)).isoformat())

        self.states[SOURCES["status"]] = state("disconnected", age=30 * 24 * 60)
        self.states[SOURCES["pilot"]] = state("a", age=30 * 24 * 60)
        snapshot = self.snapshot()
        self.assertEqual(snapshot.last_known_connection(NOW), "disconnected")
        self.assertEqual(connection_assessment(snapshot, NOW), "unknown")

        self.states[SOURCES["pilot"]] = state("b", age=30 * 24 * 60)
        self.assertEqual(self.snapshot().last_known_connection(NOW), "unknown")
        self.states[SOURCES["pilot"]] = state("unknown", age=30 * 24 * 60)
        self.assertEqual(self.snapshot().last_known_connection(NOW), "unknown")
        self.states[SOURCES["status"]] = state("unavailable")
        self.assertEqual(self.snapshot().status_quality(NOW), "unavailable")
        self.states[SOURCES["online"]] = state("off")
        self.assertEqual(self.snapshot().status_quality(NOW), "offline")
        self.states[SOURCES["online"]] = state("on")
        self.states[SOURCES["status"]] = state("error")
        self.assertEqual(self.snapshot().status_quality(NOW), "observed")

    def test_stale_disconnect_does_not_create_new_connection_interruption(self):
        old = 30 * 24 * 60
        for key, value in (("status", "disconnected"), ("pilot", "a"), ("online", "off")):
            with self.subTest(key=key):
                self.states[SOURCES["status"]] = state("awaiting_start", age=old)
                self.states[SOURCES["pilot"]] = state("b", age=old)
                self.states[SOURCES["online"]] = state("on", age=old)
                self.states[SOURCES[key]] = state(value, age=old)
                observations = {}
                remember_connection_interruption(observations, "charger", self.snapshot())
                self.assertEqual(observations, {})

        self.states[SOURCES["status"]] = state("awaiting_start")
        self.states[SOURCES["pilot"]] = state("b")
        self.states[SOURCES["online"]] = state("on")
        self.states[SOURCES["status"]] = state("disconnected")
        observations = {}
        remember_connection_interruption(observations, "charger", self.snapshot())
        self.assertEqual(observations["charger"]["at"], NOW)

    def test_missing_status_registry_or_ha_state_is_source_loss_but_unknown_is_missing(self):
        self.states[SOURCES["status"]] = state("unknown")
        self.assertEqual(self.snapshot().status_quality(NOW), "missing")

        self.records.pop(SOURCES["status"])
        self.assertEqual(self.snapshot().status_quality(NOW), "unavailable")

        self.records[SOURCES["status"]] = types.SimpleNamespace(
            platform="easee", device_id="charger", translation_key="easee_status")
        self.states.pop(SOURCES["status"])
        self.assertEqual(self.snapshot().status_quality(NOW), "unavailable")

    def test_invalid_status_registry_record_is_source_loss(self):
        self.records[SOURCES["status"]].translation_key = "not_easee_status"
        snapshot = self.snapshot()
        self.assertEqual(snapshot.status_quality(NOW), "unavailable")
        self.assertEqual(snapshot.source_reason_for("status", NOW), "source_mismatch")

    def test_future_status_timestamp_is_reported_as_invalid(self):
        future = state("awaiting_start")
        future.last_updated = NOW + timedelta(seconds=1)
        self.states[SOURCES["status"]] = future
        snapshot = self.snapshot()
        self.assertIsNone(snapshot.latest_value("status", NOW))
        self.assertEqual(snapshot.source_reason_for("status", NOW), "invalid_timestamp")

    def test_bad_values_and_optional_sources(self):
        for value, unit in [("nan", "kW"), ("-1", "kW"), ("1", "A"), ("101", "kW")]:
            self.states[SOURCES["power_kw"]] = state(value, unit)
            self.assertIsNone(self.snapshot().signal("power_kw", NOW))
        self.assertIsNone(self.snapshot({"status": SOURCES["status"],
                                         "power_kw": SOURCES["power_kw"]}).signal("session_kwh", NOW))

    def test_observation_not_measurement(self):
        old = state("charging", age=100)
        old.last_reported = NOW
        self.states[SOURCES["status"]] = old
        d = self.snapshot()
        self.assertEqual(d.readings["status"].observed_at, NOW)
        self.assertIsNone(d.signal("charging", NOW + timedelta(minutes=11)))


class AssignmentTests(unittest.TestCase):
    def test_many_chargers_guest_and_known(self):
        vw, peugeot = entry("vw"), entry("peugeot", "stellantis")
        c1, c2, c3 = entry("c1", "easee", "vw"), entry("c2", "easee", "peugeot"), entry("c3", "easee", "guest")
        entries = [vw, peugeot, c1, c2, c3]
        self.assertEqual(set(vehicle_entries(entries)), {"vw", "peugeot"})
        self.assertEqual(assignment_state(entries, c1), ("known", "vw"))
        self.assertEqual(assignment_state(entries, c2), ("known", "peugeot"))
        self.assertEqual(assignment_state(entries, c3), ("guest", None))
        self.assertEqual(assignment_state(entries, c3, "vw"), ("conflict", None))
        self.assertEqual(assignment_state(entries, c3, "unassigned"), ("unassigned", None))
        self.assertEqual(assignment_state(entries, c1, "c3"), ("missing_vehicle", None))
        self.assertEqual(assignment_state(entries[1:], c1), ("missing_vehicle", None))
        vw.disabled_by = True
        self.assertEqual(assignment_state(entries, c1), ("missing_vehicle", None))
        vw.disabled_by = False
        c2.options["assignment"] = "vw"
        self.assertEqual(assignment_state(entries, c1), ("conflict", None))
        self.assertEqual(assignment_state(entries, c2), ("conflict", None))

    def test_guests_are_independent(self):
        a, b = entry("a", "easee", "guest"), entry("b", "easee", "guest")
        self.assertEqual(assignment_state([a, b], a), ("guest", None))
        self.assertEqual(assignment_state([a, b], b), ("guest", None))
