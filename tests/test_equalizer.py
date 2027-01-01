"""Synthetic Equalizer states; never use household telemetry or identifiers."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys
import types
import unittest

package = types.ModuleType("wattnav_equalizer_tests")
package.__path__ = [str(Path(__file__).resolve().parents[1] / "custom_components/wattnav/providers")]
sys.modules[package.__name__] = package
from wattnav_equalizer_tests.equalizer.model import (
    SOURCE_KEYS, output_keys, read_snapshot, validate_sources,
)
from wattnav_equalizer_tests.easee.model import normalize, vehicle_entries
from wattnav_equalizer_tests.sources import effective_sources, updated_source_options

NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)
SOURCES = {k: f"{d}.test_{k}" for k, (d, _) in SOURCE_KEYS.items()}


def state(raw, unit=None, age=0, **attrs):
    return types.SimpleNamespace(state=raw, last_updated=NOW - timedelta(minutes=age),
                                 attributes={"unit_of_measurement": unit, **attrs})


class EqualizerTests(unittest.TestCase):
    def setUp(self):
        self.records = {SOURCES[k]: types.SimpleNamespace(
            platform="easee", device_id="meter", translation_key=key)
            for k, (_, key) in SOURCE_KEYS.items()}
        self.devices = {"meter": types.SimpleNamespace(manufacturer="Easee", model="Equalizer")}
        self.states = {
            SOURCES["import_kw"]: state("7000", "W"),
            SOURCES["export_kw"]: state("0", "kW"),
            SOURCES["current"]: state("14", "A", state_currentL1=7,
                                      state_currentL2=14, state_currentL3=0),
            SOURCES["voltage"]: state("400", "V", state_voltageNL1=230,
                                      state_voltageNL2=229, state_voltageNL3=231),
            SOURCES["max_current_a"]: state("32", "A"),
            SOURCES["online"]: state("on"),
        }

    def snapshot(self, sources=SOURCES):
        return read_snapshot(sources, self.records.get, self.states.get,
                             self.devices.get, "meter", NOW)

    def test_explicit_phases_not_maxima(self):
        d = self.snapshot()
        self.assertEqual(d.signal("import_kw", NOW), 7)
        self.assertEqual(d.signal("export_kw", NOW), 0)
        self.assertEqual(d.signal("current_l1", NOW), 7)
        self.assertEqual(d.signal("current_l2", NOW), 14)
        self.assertEqual(d.signal("current_l3", NOW), 0)
        self.assertEqual(d.signal("voltage_l1", NOW), 230)
        self.assertEqual(d.signal("voltage_l2", NOW), 229)
        self.assertEqual(d.signal("voltage_l3", NOW), 231)
        self.assertEqual(d.signal("max_current_a", NOW), 32)
        self.assertEqual(d.quality(NOW), "observed")

    def test_missing_phase_and_wrong_unit(self):
        self.states[SOURCES["current"]] = state("14", "A", state_currentL2=14)
        self.states[SOURCES["voltage"]] = state("400", "V", state_voltageNL1=0)
        d = self.snapshot()
        self.assertIsNone(d.signal("current_l1", NOW))
        self.assertEqual(d.signal("current_l2", NOW), 14)
        self.assertIsNone(d.signal("current_l3", NOW))
        self.assertIsNone(d.signal("voltage_l1", NOW))
        self.states[SOURCES["current"]] = state("14", "kW", state_currentL1=14)
        self.assertIsNone(self.snapshot().signal("current_l1", NOW))

    def test_signed_phase_and_invalid_values(self):
        self.states[SOURCES["current"]] = state("4", "A", state_currentL1=-3,
                                              state_currentL2="nan", state_currentL3=True)
        d = self.snapshot()
        self.assertEqual(d.signal("current_l1", NOW), -3)
        self.assertIsNone(d.signal("current_l2", NOW))
        self.assertIsNone(d.signal("current_l3", NOW))
        self.states[SOURCES["export_kw"]] = state("-1", "kW")
        self.assertIsNone(self.snapshot().signal("export_kw", NOW))
        self.assertEqual(self.snapshot().quality(NOW), "unavailable")

    def test_offline_missing_future_and_expiry(self):
        self.states[SOURCES["online"]] = state("off")
        self.assertEqual(self.snapshot().quality(NOW), "offline")
        self.assertEqual(self.snapshot().signal("import_kw", NOW), 7)

        for online in [state("unavailable"), state("on", age=11),
                       state("on", age=-1), None]:
            self.states[SOURCES["online"]] = online
            self.assertEqual(self.snapshot().signal("import_kw", NOW), 7)

        self.states[SOURCES["online"]] = state("on")
        self.assertEqual(self.snapshot().signal("import_kw", NOW + timedelta(minutes=11)), 7)
        self.states[SOURCES["import_kw"]] = state("2", "kW", age=11)
        self.assertEqual(self.snapshot().signal("import_kw", NOW), 2)
        self.assertEqual(self.snapshot().quality_for("import_kw", NOW), "stale")

    def test_old_valid_values_are_retained_and_marked_stale(self):
        self.states[SOURCES["import_kw"]] = state("2.5", "kW", age=11)
        self.states[SOURCES["export_kw"]] = state("0", "kW", age=11)
        self.states[SOURCES["current"]] = state("14", "A", age=11,
                                                state_currentL1=1.3,
                                                state_currentL2=6.5,
                                                state_currentL3=0.7)
        self.states[SOURCES["online"]] = state("on", age=11)
        d = self.snapshot()
        self.assertEqual(d.signal("import_kw", NOW), 2.5)
        self.assertEqual(d.signal("current_l2", NOW), 6.5)
        self.assertEqual(d.quality_for("import_kw", NOW), "stale")
        self.assertEqual(d.quality(NOW), "stale")

    def test_ten_minute_boundary_changes_quality_not_value_visibility(self):
        self.states[SOURCES["import_kw"]] = state("2.5", "kW", age=10)
        current = self.snapshot()
        self.assertEqual(current.signal("import_kw", NOW), 2.5)
        self.assertEqual(current.quality_for("import_kw", NOW), "observed")

        old = state("2.5", "kW", age=10)
        old.last_updated = NOW - timedelta(minutes=10, seconds=1)
        self.states[SOURCES["import_kw"]] = old
        stale = self.snapshot()
        self.assertEqual(stale.signal("import_kw", NOW), 2.5)
        self.assertEqual(stale.quality_for("import_kw", NOW), "stale")

    def test_diagnostics_distinguish_old_missing_and_invalid_sources(self):
        self.states[SOURCES["import_kw"]] = state("2.5", "kW", age=11)
        d = self.snapshot()
        self.assertEqual(d.quality_for("import_kw", NOW), "stale")
        self.assertEqual(d.source_reason_for("import_kw"), "stale")

        self.states[SOURCES["import_kw"]] = state("unknown", "kW")
        d = self.snapshot()
        self.assertEqual(d.quality_for("import_kw", NOW), "missing")
        self.assertEqual(d.source_reason_for("import_kw"), "unknown")

        self.states[SOURCES["import_kw"]] = state("2.5", "Watt")
        d = self.snapshot()
        self.assertEqual(d.quality_for("import_kw", NOW), "missing")
        self.assertEqual(d.source_reason_for("import_kw"), "invalid_value_or_unit")

        self.states[SOURCES["current"]] = state("14", "A", state_currentL2=14)
        d = self.snapshot()
        self.assertEqual(d.quality_for("current_l1", NOW), "missing")
        self.assertEqual(d.source_reason_for("current_l1"), "missing_field")

    def test_reject_other_device_semantic_key_and_non_easee(self):
        self.assertEqual(validate_sources(SOURCES, self.records.get, self.devices.get), "meter")
        for field, value in [("device_id", "charger"), ("platform", "template"),
                             ("translation_key", "power")]:
            record = self.records[SOURCES["current"]]
            original = getattr(record, field)
            setattr(record, field, value)
            with self.assertRaises(ValueError):
                validate_sources(SOURCES, self.records.get, self.devices.get)
            self.assertIsNone(self.snapshot().signal("current_l1", NOW))
            setattr(record, field, original)
        self.devices["meter"].model = "Charger"
        with self.assertRaises(ValueError):
            validate_sources(SOURCES, self.records.get, self.devices.get)
        self.assertEqual(self.snapshot().readings, {})

    def test_required_sources_optional_outputs(self):
        sources = {k: SOURCES[k] for k in ("import_kw", "export_kw")}
        self.assertEqual(validate_sources(sources, self.records.get, self.devices.get), "meter")
        self.assertEqual(output_keys(sources), set(sources))
        self.assertEqual(output_keys({"current": "sensor.test"}), {"current_l1", "current_l2", "current_l3"})
        self.assertEqual(self.snapshot(sources).signal("import_kw", NOW), 7)
        with self.assertRaises(ValueError):
            validate_sources({"import_kw": SOURCES["import_kw"]}, self.records.get, self.devices.get)

    def test_charger_limit_not_power(self):
        self.assertEqual(normalize("equalizer_limit_a", state("11", "A"), NOW).value, 11)
        self.assertIsNone(normalize("equalizer_limit_a", state("11", "kW"), NOW))

    def test_not_a_vehicle(self):
        meter = types.SimpleNamespace(entry_id="meter", data={"provider": "equalizer"})
        self.assertEqual(vehicle_entries([meter]), {})


class SourceOptionsTests(unittest.TestCase):
    def test_reconfigure_preserves_identity_assignment_and_all_options(self):
        entry = types.SimpleNamespace(data={"source_device": "device", "sources": {"status": "sensor.old"}},
                                     options={"assignment": "guest", "other": 1})
        original = dict(entry.data)
        self.assertEqual(effective_sources(entry), {"status": "sensor.old"})
        new = {"status": "sensor.new", "pilot": "sensor.pilot"}
        options = updated_source_options(entry, new, lambda _: "device")
        self.assertEqual(options, {"assignment": "guest", "other": 1, "sources": new})
        self.assertEqual(entry.data, original)
        entry.options = options
        self.assertEqual(effective_sources(entry), new)
        entry.options = updated_source_options(entry, {"status": "sensor.new"}, lambda _: "device")
        self.assertNotIn("pilot", effective_sources(entry))

    def test_reconfigure_rejects_rebinding_device(self):
        entry = types.SimpleNamespace(data={"source_device": "device", "sources": {"soc": "sensor.old"}},
                                     options={"assignment": "guest"})
        with self.assertRaises(ValueError):
            updated_source_options(entry, {"soc": "sensor.other"}, lambda _: "other")
        self.assertEqual(entry.options, {"assignment": "guest"})
