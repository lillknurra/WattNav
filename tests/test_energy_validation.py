from dataclasses import replace
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import sys
import types
import unittest
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1] / "custom_components/wattnav"
package = sys.modules.setdefault("offline_wattnav_pure", types.ModuleType("offline_wattnav_pure"))
package.__path__ = [str(ROOT)]

from offline_wattnav_pure.energy.model import PriceInterval, PriceSnapshot, QUARTER, delivery_bounds
from offline_wattnav_pure.energy.validation import PriceHorizon, PriceSlot, select_price_horizon

ZONE = "Europe/Stockholm"
DAY = date(2030, 1, 2)
START, END = delivery_bounds(DAY, ZONE)
CAPTURE = START - timedelta(hours=5)


def series(day=DAY, **changes):
    start, end = delivery_bounds(day, ZONE)
    intervals = tuple(PriceInterval(start + i * QUARTER, start + (i + 1) * QUARTER,
                                    -.05, .5, .01)
                      for i in range((end - start) // QUARTER))
    return PriceSnapshot(**(dict(market_date=day, market_zone=ZONE, area="SE4",
                                 source="synthetic", observed_at=CAPTURE, intervals=intervals) | changes))


def horizon(snapshots, **changes):
    return select_price_horizon(snapshots, **(dict(start=START, end=END, as_of=CAPTURE,
                                                   area="SE4", market_zone=ZONE, source="synthetic") | changes))


class PriceValidationTests(unittest.TestCase):
    def test_complete_and_negative_price(self):
        result = horizon([series()])
        self.assertTrue(result.complete)
        self.assertTrue(result.marginal_prices_complete)
        self.assertEqual(len(result.slots), 96)
        self.assertEqual(result.slots[0].interval.spot_sek_kwh, -.05)
        self.assertEqual((result.slots[0].start, result.slots[-1].end), (START, END))

    def test_missing_tariff_is_not_zero(self):
        snapshot = series()
        result = horizon([replace(snapshot, intervals=tuple(replace(i, buy_sek_kwh=None) for i in snapshot.intervals))])
        self.assertTrue(result.complete)
        self.assertFalse(result.marginal_prices_complete)
        self.assertIsNone(result.slots[0].interval.buy_sek_kwh)

    def test_latest_revision_as_of_and_no_backfill(self):
        base = series()
        new = replace(base, observed_at=CAPTURE + timedelta(minutes=1),
                      intervals=tuple(replace(i, spot_sek_kwh=.1) for i in base.intervals[1:]))
        self.assertEqual(horizon([new, base]).slots[0].interval.spot_sek_kwh, -.05)
        updated = horizon([base, new], as_of=new.observed_at)
        self.assertFalse(updated.complete)
        self.assertIsNone(updated.slots[0].interval)
        self.assertEqual(updated.slots[0].snapshot_observed_at, new.observed_at)
        self.assertEqual(updated.slots[1].interval.spot_sek_kwh, .1)
        self.assertEqual(updated, horizon([new, base], as_of=new.observed_at))

    def test_conflicting_same_time_rejected_and_duplicates_idempotent(self):
        base = series()
        conflict = replace(base, intervals=base.intervals[1:])
        self.assertEqual(horizon([base]), horizon([base, base]))
        for items in ([base, conflict], [conflict, base]):
            with self.assertRaises(ValueError):
                horizon(items)
        later = replace(base, observed_at=CAPTURE + timedelta(minutes=1))
        self.assertTrue(horizon([base, conflict, later], as_of=later.observed_at).complete)
        self.assertTrue(horizon([later, conflict, base], as_of=later.observed_at).complete)

    def test_wrong_source_and_unavailable_day_do_not_fill(self):
        result = horizon([series(source="other"), series(area="SE3"),
                          series(observed_at=CAPTURE + timedelta(seconds=1))])
        self.assertFalse(result.complete)
        self.assertTrue(all(s.interval is None and s.snapshot_observed_at is None for s in result.slots))

    def test_intervals_overlapping_duplicate_or_outside_day(self):
        base = series()
        with self.assertRaises(ValueError):
            replace(base, intervals=base.intervals + (base.intervals[0],))
        with self.assertRaises(ValueError):
            replace(base, intervals=(PriceInterval(START - QUARTER, START, 1),))
        with self.assertRaises(ValueError):
            replace(base, intervals=(PriceInterval(END, END + QUARTER, 1),))
        with self.assertRaises(ValueError):
            PriceInterval(START, START + 2 * QUARTER, 1)
        with self.assertRaises(ValueError):
            PriceInterval(START + timedelta(minutes=1), START + QUARTER + timedelta(minutes=1), 1)
        with self.assertRaises(ValueError):
            PriceInterval(START, START + QUARTER, float("nan"))
        with self.assertRaises(ValueError):
            PriceInterval(START.replace(tzinfo=None), START + QUARTER, 1)

    def test_daylight_saving_92_and_100(self):
        for day, expected in ((date(2030, 3, 31), 92), (date(2030, 10, 27), 100)):
            with self.subTest(day=day):
                start, end = delivery_bounds(day, ZONE)
                snapshot = series(day, observed_at=start - timedelta(hours=1))
                result = horizon([snapshot], start=start, end=end, as_of=snapshot.observed_at)
                self.assertEqual(len(result.slots), expected)
                self.assertTrue(result.complete)
                self.assertEqual(len({s.start for s in result.slots}), expected)
                local_hours = [s.start.astimezone(ZoneInfo(ZONE)).hour for s in result.slots]
                self.assertEqual(local_hours.count(2), 0 if expected == 92 else 8)

    def test_multiday_missing_day_and_bounds(self):
        result = horizon([series()], start=END - QUARTER, end=END + QUARTER)
        self.assertEqual(len(result.slots), 2)
        self.assertIsNotNone(result.slots[0].interval)
        self.assertIsNone(result.slots[1].interval)
        with self.assertRaises(ValueError):
            horizon([], start=END, end=END)
        with self.assertRaises(ValueError):
            horizon([], end=START + timedelta(hours=73))
        with self.assertRaises(ValueError):
            horizon([], market_zone="nonexistent/zone")

    def test_horizon_direct_construction_validates_provenance(self):
        result = horizon([series()])
        a, b = result.slots[:2]
        with self.assertRaises(ValueError):
            replace(a, snapshot_observed_at=None)
        with self.assertRaises(ValueError):
            replace(result, slots=(a, replace(b, snapshot_observed_at=CAPTURE + QUARTER)))
        with self.assertRaises(ValueError):
            replace(result, slots=(a, result.slots[2]))
        with self.assertRaises(ValueError):
            PriceHorizon(CAPTURE, "SE4", ZONE, "synthetic", ())
        self.assertEqual(PriceSlot(START, START + QUARTER, None, None).interval, None)


if __name__ == "__main__":
    unittest.main()
