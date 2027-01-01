"""Synthetic source-state and shared VW availability regressions, no HA account."""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest

ROOT = Path(__file__).resolve().parents[1]
# Use a synthetic package to avoid importing the real HA integration entry point.
import types
package = types.ModuleType("wattnav_provider_tests")
package.__path__ = [str(ROOT / "custom_components/wattnav/providers")]
sys.modules[package.__name__] = package
from wattnav_provider_tests.stellantis.model import (
    normalize_state, read_snapshot, retain_last_known_soc, validate_sources)
from wattnav_provider_tests.volkswagen.model import Reading, Snapshot, telemetry_available

NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)
SOURCES = {"soc": "sensor.ev_soc", "range_km": "sensor.ev_range",
           "charging": "binary_sensor.ev_charging", "plugged": "binary_sensor.ev_plug"}


def state(value, unit=None, age=0):
    return SimpleNamespace(state=value, attributes={"unit_of_measurement": unit},
                           last_updated=NOW - timedelta(minutes=age))


class StellantisTests(unittest.TestCase):
    def setUp(self):
        self.records = {entity_id: SimpleNamespace(platform="stellantis_vehicles", device_id="test_vehicle")
                        for entity_id in SOURCES.values()}
        self.states = {
            SOURCES["soc"]: state("74", "%"),
            SOURCES["range_km"]: state("120", "km"),
            SOURCES["charging"]: state("off"),
            SOURCES["plugged"]: state("on"),
        }

    def snapshot(self):
        return read_snapshot(SOURCES, self.records.get, self.states.get, "test_vehicle", NOW)

    def test_select_same_car_and_optional_sources(self):
        self.assertEqual(validate_sources(SOURCES, self.records.get), "test_vehicle")
        self.assertEqual(validate_sources({"soc": SOURCES["soc"]}, self.records.get), "test_vehicle")

    def test_reject_other_car_other_integration_and_duplicate(self):
        for platform, device in [("stellantis_vehicles", "other"), ("wattnav", "test_vehicle")]:
            self.records[SOURCES["plugged"]] = SimpleNamespace(platform=platform, device_id=device)
            with self.assertRaises(ValueError):
                validate_sources(SOURCES, self.records.get)
            self.assertNotIn("plugged", self.snapshot().readings)
        with self.assertRaises(ValueError):
            validate_sources({"soc": SOURCES["soc"], "range_km": SOURCES["soc"]}, self.records.get)

    def test_reject_missing_battery_and_wrong_domain(self):
        for sources in [{"plugged": SOURCES["plugged"]}, {"soc": SOURCES["charging"]},
                        {"soc": "sensor.missing"}, {"soc": SOURCES["soc"], "bad": "sensor.bad"}]:
            with self.assertRaises(ValueError):
                validate_sources(sources, self.records.get)

    def test_source_disconnected_independent_from_vw(self):
        snap = self.snapshot()
        self.assertEqual(snap.status, "data_received")
        self.assertIsNone(snap.request_detected)
        self.assertEqual(snap.readings["soc"].value, 74)
        self.assertFalse(snap.readings["charging"].value)
        self.assertTrue(snap.readings["plugged"].value)
        self.assertEqual(snap.readings["soc"].quality(NOW), "unknown_timestamp")
        self.assertIsNone(snap.readings["soc"].measured_at)
        self.assertEqual(snap.readings["soc"].observed_at, NOW)
        for key in SOURCES:
            self.assertTrue(telemetry_available(snap, key, NOW))

    def test_unknown_unavailable_invalid_values_not_zero(self):
        for val in ("unknown", "unavailable", "nan", "101", "-1", "inf"):
            self.assertIsNone(normalize_state("soc", state(val, "%"), NOW))
        self.assertIsNone(normalize_state("soc", state("12", "V"), NOW))
        self.assertIsNone(normalize_state("range_km", state("120", "km/h"), NOW))
        self.assertIsNone(normalize_state("charging", state("unknown"), NOW))
        self.assertEqual(normalize_state("range_km", state("10", "mi"), NOW).value, 16.1)
        self.assertEqual(normalize_state("soc", state("0", "%"), NOW).value, 0)
        self.states.clear()
        self.assertEqual(self.snapshot().status, "waiting_for_data")
        self.assertFalse(self.snapshot().readings)

    def test_age_per_signal_not_latest_other_source(self):
        self.states[SOURCES["charging"]] = state("on", age=46)
        self.states[SOURCES["soc"]] = state("72", "%", age=60)
        snap = self.snapshot()
        self.assertNotIn("charging", snap.readings)
        self.assertEqual(snap.readings["soc"].value, 72)
        self.assertTrue(telemetry_available(snap, "soc", NOW))
        self.assertFalse(telemetry_available(snap, "plugged", NOW + timedelta(minutes=46)))
        self.assertIsNone(normalize_state("plugged", state("on", age=-3), NOW))

    def test_latest_soc_is_retained_when_the_selected_ha_state_disappears(self):
        previous = self.snapshot()
        self.states[SOURCES["soc"]] = state("unavailable", "%", age=90)
        current = self.snapshot()
        retained = retain_last_known_soc(previous, current)
        self.assertEqual(retained.readings["soc"].value, 74)
        self.assertEqual(retained.readings["soc"].observed_at, NOW)
        self.assertEqual(current.readings["soc"].value if "soc" in current.readings else None, None)

    def test_source_removed_or_reassigned(self):
        self.records.pop(SOURCES["soc"])
        snap = self.snapshot()
        self.assertNotIn("soc", snap.readings)
        self.assertIn("plugged", snap.readings)


class VolkswagenDurationTests(unittest.TestCase):
    def test_time_only_while_active_and_not_stale(self):
        remaining = Reading(50, None, "unknown")
        for charging, available in [(Reading(True, None, "unknown"), True),
                                    (Reading(False, None, "unknown"), False),
                                    (Reading(True, NOW - timedelta(minutes=46), "field_timestamp"), False),
                                    (Reading(True, NOW, "field_timestamp", True), False),
                                    (None, False)]:
            readings = {"remaining_charge_minutes": remaining}
            if charging:
                readings["charging"] = charging
            snapshot = Snapshot("data_received", readings=readings, dataset_time=NOW)
            self.assertEqual(telemetry_available(snapshot, "remaining_charge_minutes", NOW), available)
            self.assertEqual(snapshot.readings["remaining_charge_minutes"].value, 50)
            self.assertFalse(telemetry_available(snapshot, "remaining_charge_minutes", NOW + timedelta(minutes=46)))

    def test_translations_have_matching_keys(self):
        translations = ROOT / "custom_components/wattnav/translations"
        en, sv = (json.loads((translations / (lang + ".json")).read_text()) for lang in ("en", "sv"))
        for domain in en["entity"]:
            self.assertEqual(en["entity"][domain].keys(), sv["entity"][domain].keys())
            for key, entry in en["entity"][domain].items():
                self.assertEqual(entry.get("state", {}).keys(), sv["entity"][domain][key].get("state", {}).keys())
        self.assertIn("stellantis", sv["config"]["step"])
        self.assertIn("volkswagen", sv["config"]["step"])


if __name__ == "__main__":
    unittest.main()
