"""Read-only mapped PV, battery, and household source contracts."""

from datetime import datetime, timezone
from pathlib import Path
import sys
import types
import unittest

ROOT = Path(__file__).resolve().parents[1] / "custom_components/wattnav"
package = sys.modules.setdefault("offline_wattnav_resource", types.ModuleType("offline_wattnav_resource"))
package.__path__ = [str(ROOT)]

from offline_wattnav_resource.energy.resource import read_resource, validate_resource_sources
from offline_wattnav_resource.energy.model import TimestampKind

NOW = datetime(2030, 1, 2, 10, tzinfo=timezone.utc)


class State:
    def __init__(self, value, unit, observed_at=NOW):
        self.state = value
        self.attributes = {"unit_of_measurement": unit}
        self.last_reported = observed_at
        self.last_updated = observed_at


class ResourceTests(unittest.TestCase):
    def test_normalizes_power_and_keeps_source_time_separate(self):
        measured_at = "2030-01-02T09:55:00+00:00"
        states = {
            "sensor.pv": State("1250", "W"),
            "sensor.pv_time": State(measured_at, ""),
        }
        reading = read_resource("solar", {
            "pv_power": "sensor.pv", "pv_measured_at": "sensor.pv_time"}, states)["pv_power"]
        self.assertEqual(reading.value, 1.25)
        self.assertEqual(reading.measured_at.isoformat(), measured_at)
        self.assertEqual(reading.observed_at, NOW)
        self.assertEqual(reading.timestamp_kind, TimestampKind.MEASURED)

    def test_battery_soc_and_bidirectional_power_keep_independent_meaning(self):
        measured_at = "2030-01-02T09:55:00+00:00"
        readings = read_resource("battery", {
            "soc": "sensor.soc", "battery_power": "sensor.battery_power",
            "battery_measured_at": "sensor.battery_time",
        }, {
            "sensor.soc": State("57", "%"),
            "sensor.battery_power": State("-1200", "W"),
            "sensor.battery_time": State(measured_at, ""),
        })
        self.assertEqual(readings["soc"].value, 57)
        self.assertEqual(readings["battery_power"].value, -1.2)
        self.assertEqual(readings["soc"].measured_at.isoformat(), measured_at)
        self.assertEqual(readings["battery_power"].measured_at.isoformat(), measured_at)
        self.assertEqual(readings["soc"].observed_at, NOW)

    def test_invalid_or_future_source_timestamp_is_not_used(self):
        states = {
            "sensor.pv": State("1.2", "kW"),
            "sensor.future": State("2030-01-02T10:00:01+00:00", ""),
            "sensor.naive": State("2030-01-02T09:00:00", ""),
        }
        for timestamp_entity in ("sensor.future", "sensor.naive"):
            with self.subTest(timestamp_entity=timestamp_entity):
                reading = read_resource("solar", {
                    "pv_power": "sensor.pv", "pv_measured_at": timestamp_entity,
                }, states)["pv_power"]
                self.assertIsNone(reading.measured_at)
                self.assertEqual(reading.reason, "invalid_measurement_time")

    def test_unknown_time_and_invalid_or_missing_data_are_not_fabricated(self):
        states = {
            "sensor.soc": State("57", "%"),
            "sensor.bad": State("3", "kWh"),
            "sensor.missing": State("unavailable", "kW"),
        }
        readings = read_resource("battery", {
            "soc": "sensor.soc", "battery_power": "sensor.bad"}, states)
        self.assertEqual(readings["soc"].value, 57)
        self.assertIsNone(readings["soc"].measured_at)
        self.assertEqual(readings["soc"].timestamp_kind, TimestampKind.UNKNOWN)
        self.assertEqual(readings["soc"].reason, "measurement_time_unknown")
        self.assertIsNone(readings["battery_power"].value)
        self.assertEqual(readings["battery_power"].reason, "invalid_value_or_unit")
        missing = read_resource("solar", {"pv_power": "sensor.missing"}, states)["pv_power"]
        self.assertIsNone(missing.value)
        self.assertIsNone(missing.observed_at)
        self.assertEqual(missing.reason, "missing")

    def test_nonnegative_pv_and_household_load_and_soc_bounds(self):
        states = {
            "sensor.pv": State("-1", "kW"),
            "sensor.load": State("-0.1", "kW"),
            "sensor.soc": State("101", "%"),
        }
        for provider, key, entity in (("solar", "pv_power", "sensor.pv"),
                                      ("household_load", "house_load", "sensor.load"),
                                      ("battery", "soc", "sensor.soc")):
            with self.subTest(provider=provider):
                reading = read_resource(provider, {key: entity}, states)[key]
                self.assertIsNone(reading.value)
                self.assertEqual(reading.reason, "invalid_value_or_unit")

    def test_sources_allow_multiple_devices_and_sensors_without_devices(self):
        entries = {
            "sensor.pv": types.SimpleNamespace(domain="sensor", device_id="solar-device"),
            "sensor.pv_time": types.SimpleNamespace(domain="sensor", device_id="clock-device"),
            "sensor.detached_time": types.SimpleNamespace(domain="sensor", device_id=None),
            "sensor.other": types.SimpleNamespace(domain="sensor", device_id="other-device"),
        }
        lookup = entries.get
        self.assertEqual(validate_resource_sources("solar", {"pv_power": "sensor.pv"}, lookup),
                         "solar-device")
        self.assertEqual(validate_resource_sources("solar", {
            "pv_power": "sensor.pv", "pv_measured_at": "sensor.pv_time"}, lookup),
            "solar-device")
        self.assertEqual(validate_resource_sources("solar", {
            "pv_power": "sensor.pv", "pv_measured_at": "sensor.detached_time"}, lookup),
            "solar-device")
        self.assertEqual(validate_resource_sources("solar", {
            "pv_power": "sensor.detached_time"}, lookup), "sensor.detached_time")
        with self.assertRaises(ValueError):
            validate_resource_sources("solar", {}, lookup)

    def test_source_type_and_mapping_contract_are_still_enforced(self):
        entries = {
            "sensor.pv": types.SimpleNamespace(domain="sensor", device_id=None),
            "binary_sensor.pv": types.SimpleNamespace(domain="binary_sensor", device_id=None),
        }
        for sources in (
            {"pv_power": "binary_sensor.pv"},
            {"pv_power": "sensor.unregistered"},
            {"pv_power": "sensor.pv", "unknown": "sensor.pv"},
        ):
            with self.subTest(sources=sources), self.assertRaises(ValueError):
                validate_resource_sources("solar", sources, entries.get)
        for sources in ({}, {"unknown": "sensor.pv"}):
            with self.subTest(sources=sources), self.assertRaises(ValueError):
                read_resource("solar", sources, {})


if __name__ == "__main__":
    unittest.main()
