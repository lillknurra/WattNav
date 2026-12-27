from dataclasses import FrozenInstanceError, replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys
import types
import unittest

ROOT = Path(__file__).resolve().parents[1] / "custom_components/wattnav"
package = sys.modules.setdefault("offline_wattnav_pure", types.ModuleType("offline_wattnav_pure"))
package.__path__ = [str(ROOT)]

from offline_wattnav_pure.energy.model import (
    BatteryConfig, EVRequirement, InputSnapshot, Observation, Quality,
    Signal, TimestampKind,
)

NOW = datetime(2030, 1, 2, 10, tzinfo=timezone.utc)
AGE = timedelta(minutes=5)


def observation(**changes):
    defaults = dict(signal=Signal.BATTERY_POWER, value=-1250, unit="W",
                    source="synthetic", measured_at=NOW, observed_at=NOW,
                    timestamp_kind=TimestampKind.MEASURED)
    return Observation(**(defaults | changes))


def battery():
    return BatteryConfig(12, 15, 90, 3, 4, .94, .94)


class ObservationTests(unittest.TestCase):
    def test_normalization_and_signs(self):
        for signal, value, expected in (
            (Signal.BATTERY_POWER, -1250, -1.25),
            (Signal.BATTERY_POWER, 1250, 1.25),
            (Signal.GRID_POWER, -500, -.5),
            (Signal.GRID_POWER, 500, .5),
            (Signal.HOUSE_LOAD, 1200, 1.2),
            (Signal.PV_POWER, 0, 0),
        ):
            with self.subTest(signal=signal, value=value):
                r = observation(signal=signal, value=value)
                self.assertEqual((r.value, r.unit), (expected, "kW"))
        r = observation(signal=Signal.PHASE_L1_CURRENT, value=-2.5, unit="A")
        self.assertEqual((r.value, r.unit), (-2.5, "A"))

    def test_bad_values_and_units(self):
        for signal, value, unit in (
            (Signal.BATTERY_SOC, 101, "%"),
            (Signal.BATTERY_SOC, -1, "%"),
            (Signal.BATTERY_SOC, 50, "kW"),
            (Signal.EV_POWER, -1, "W"),
            (Signal.HOUSE_LOAD, -1, "kW"),
            (Signal.PV_POWER, -1, "W"),
            (Signal.BATTERY_POWER, 3, "kWh"),
            (Signal.GRID_POWER, float("nan"), "kW"),
            (Signal.GRID_POWER, float("inf"), "kW"),
            (Signal.GRID_POWER, True, "kW"),
            (Signal.GRID_POWER, "3", "kW"),
            (Signal.GRID_POWER, None, "A"),
        ):
            with self.subTest(signal=signal, value=value, unit=unit):
                with self.assertRaises(ValueError):
                    observation(signal=signal, value=value, unit=unit)

    def test_zero_is_not_missing(self):
        zero = observation(value=0)
        missing = observation(value=None)
        self.assertEqual(zero.fresh_value(NOW, AGE), 0)
        self.assertEqual(missing.quality(NOW, AGE), Quality.MISSING)
        self.assertIsNone(missing.fresh_value(NOW, AGE))

    def test_ambiguity_requires_no_selected_value(self):
        r = observation(ambiguous=True, value=None)
        self.assertEqual(r.quality(NOW, AGE), Quality.AMBIGUOUS)
        self.assertIsNone(r.fresh_value(NOW, AGE))
        with self.assertRaises(ValueError):
            observation(ambiguous=True)

    def test_age_recomputed_at_decision_time(self):
        r = observation()
        self.assertEqual(r.quality(NOW + AGE, AGE), Quality.FRESH)
        self.assertEqual(r.quality(NOW + AGE + timedelta(seconds=1), AGE), Quality.STALE)
        self.assertIsNone(r.fresh_value(NOW + timedelta(hours=1), AGE))
        with self.assertRaises(ValueError):
            r.quality(NOW, -AGE)

    def test_estimated_or_unknown_time_not_fresh(self):
        unknown = observation(measured_at=None, timestamp_kind=TimestampKind.UNKNOWN)
        estimated = observation(timestamp_kind=TimestampKind.ESTIMATED)
        self.assertEqual(unknown.quality(NOW, AGE), Quality.UNKNOWN_TIMESTAMP)
        self.assertEqual(estimated.quality(NOW, AGE), Quality.ESTIMATED_TIMESTAMP)
        self.assertIsNone(estimated.fresh_value(NOW, AGE))
        with self.assertRaises(ValueError):
            observation(measured_at=None)
        with self.assertRaises(ValueError):
            observation(timestamp_kind=TimestampKind.UNKNOWN)

    def test_future_or_invalid_measurement(self):
        r = observation(observed_at=NOW + timedelta(seconds=1))
        self.assertEqual(r.quality(NOW, AGE), Quality.INVALID_TIMESTAMP)
        r = observation(measured_at=NOW + timedelta(seconds=1))
        self.assertEqual(r.quality(NOW, AGE), Quality.INVALID_TIMESTAMP)

    def test_utc_and_no_naive_datetimes(self):
        local = NOW.astimezone(timezone(timedelta(hours=2)))
        self.assertEqual(observation(measured_at=local).measured_at, NOW)
        for key in ("measured_at", "observed_at"):
            with self.assertRaises(ValueError):
                observation(**{key: NOW.replace(tzinfo=None)})
        with self.assertRaises(ValueError):
            observation().quality(NOW.replace(tzinfo=None), AGE)

    def test_frozen(self):
        with self.assertRaises(FrozenInstanceError):
            observation().value = 1


class ConfigurationTests(unittest.TestCase):
    def test_battery_ranges(self):
        for name, value in (
            ("nominal_capacity_kwh", 0), ("min_soc_pct", -1),
            ("max_soc_pct", 101), ("min_soc_pct", 90),
            ("max_charge_ac_kw", -1), ("max_discharge_ac_kw", -1),
            ("charge_efficiency", 0), ("discharge_efficiency", 1.01),
            ("nominal_capacity_kwh", True), ("max_soc_pct", float("nan")),
        ):
            with self.subTest(name=name, value=value):
                with self.assertRaises(ValueError):
                    replace(battery(), **{name: value})
        self.assertEqual(replace(battery(), max_discharge_ac_kw=0).max_discharge_ac_kw, 0)

    def test_ev_unknown_and_zero_are_distinct(self):
        self.assertIsNone(EVRequirement("ev-a", None, None).required_ac_kwh)
        self.assertEqual(EVRequirement("ev-a", 0, NOW).required_ac_kwh, 0)
        with self.assertRaises(ValueError):
            EVRequirement("ev-a", -1, NOW)
        with self.assertRaises(ValueError):
            EVRequirement("ev-a", 1, NOW.replace(tzinfo=None))

    def test_input_snapshot_immutable_and_one_source_per_signal(self):
        r = observation()
        mutable = [r]
        inputs = InputSnapshot(NOW, battery(), mutable)
        mutable.clear()
        self.assertEqual(inputs.observation(Signal.BATTERY_POWER), r)
        self.assertIsNone(inputs.observation(Signal.GRID_POWER))
        self.assertEqual(inputs.quality(Signal.GRID_POWER, AGE), Quality.MISSING)
        self.assertIsNone(inputs.fresh_value(Signal.GRID_POWER, AGE))
        self.assertEqual(inputs.fresh_value(Signal.BATTERY_POWER, AGE), -1.25)
        delayed = replace(inputs, decision_time=NOW + 2 * AGE)
        self.assertEqual(delayed.quality(Signal.BATTERY_POWER, AGE), Quality.STALE)
        self.assertIsNone(delayed.fresh_value(Signal.BATTERY_POWER, AGE))
        with self.assertRaises(ValueError):
            InputSnapshot(NOW, battery(), (r, replace(r, source="other")))
        with self.assertRaises(ValueError):
            InputSnapshot(NOW, battery(), (), (EVRequirement("a", None, None), EVRequirement("a", 0, NOW)))


if __name__ == "__main__":
    unittest.main()
