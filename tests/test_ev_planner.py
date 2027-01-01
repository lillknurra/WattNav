"""Synthetic advisory-planning tests, with no HA or real household data."""
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from itertools import product
from pathlib import Path
import random
import sys
import types
import unittest
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1] / "custom_components/wattnav"
package = sys.modules.setdefault("offline_wattnav_pure", types.ModuleType("offline_wattnav_pure"))
package.__path__ = [str(ROOT)]

from offline_wattnav_pure.energy.ev_planner import EVJob, plan_ev
from offline_wattnav_pure.energy.model import PriceInterval, QUARTER
from offline_wattnav_pure.energy.validation import PriceHorizon, PriceSlot

START = datetime(2030, 1, 2, tzinfo=timezone.utc)


def horizon(prices, *, as_of=START, start=START, buy=True):
    slots = []
    for i, price in enumerate(prices):
        a = start + i * QUARTER
        b = a + QUARTER
        interval = None if price is None else PriceInterval(a, b, price, price if buy else None)
        slots.append(PriceSlot(a, b, interval, as_of if interval is not None else None))
    return PriceHorizon(as_of, "test-area", "Europe/Stockholm", "synthetic", tuple(slots))


def job(alias, energy, end, kw=4, required=True, strategy=None):
    return EVJob(alias, energy, START + end * QUARTER, kw, required, strategy)


class EVPlannerTests(unittest.TestCase):
    def assert_limits(self, result, jobs, site, prices):
        for slot in prices.slots:
            used = [a for a in result.allocations if a.start == slot.start]
            self.assertLessEqual(sum(a.kwh for a in used), site / 4 + 1e-8)
            if slot.start < prices.as_of or slot.interval is None:
                self.assertEqual(used, [])
        for j in jobs:
            used = [a for a in result.allocations if a.alias == j.alias]
            self.assertTrue(all(a.end <= j.deadline and a.kwh <= j.max_kw / 4 + 1e-8
                                and a.kwh > 0 for a in used))
            self.assertAlmostEqual(sum(a.kwh for a in used) + result.unmet_kwh[j.alias],
                                   j.required_kwh)

    def test_deadline_and_global_shared_capacity(self):
        prices = horizon([1, 0, 3])
        jobs = (job("early", 2, 2), job("late", 1, 3))
        result = plan_ev(prices, jobs, 4)
        self.assertEqual(dict(result.unmet_kwh), {"early": 0, "late": 0})
        self.assertEqual([(a.alias, a.start) for a in result.allocations],
                         [("early", START), ("early", START + QUARTER),
                          ("late", START + 2 * QUARTER)])
        self.assertAlmostEqual(result.total_cost_sek, 4)
        self.assert_limits(result, jobs, 4, prices)

    def test_flexible_priority_can_reroute_mandatory_without_loss(self):
        prices = horizon([0, 10])
        jobs = (job("mandatory", 1, 2), job("flexible", 1, 1, required=False))
        result = plan_ev(prices, jobs, 4)
        self.assertEqual(dict(result.unmet_kwh), {"mandatory": 0, "flexible": 0})
        self.assertEqual([a.alias for a in result.allocations], ["flexible", "mandatory"])
        self.assert_limits(result, jobs, 4, prices)

    def test_mandatory_priority_over_flexible_when_infeasible(self):
        prices = horizon([1, 2])
        jobs = (job("flex", 2, 2, required=False), job("required", 2, 2))
        result = plan_ev(prices, jobs, 4)
        self.assertEqual(dict(result.unmet_kwh), {"required": 0, "flex": 2})
        self.assert_limits(result, jobs, 4, prices)

    def test_asap_uses_earliest_known_quarters_after_mandatory_goals(self):
        prices = horizon([9, -4, 1, 0])
        jobs = (
            job("finish", 1, 2, required=True),
            job("asap", 1, 4, required=False, strategy="asap"),
            job("economic", 1, 4, required=False, strategy="economic"),
        )
        result = plan_ev(prices, jobs, 4)
        by_alias = {alias: [a for a in result.allocations if a.alias == alias]
                    for alias in ("finish", "asap", "economic")}
        self.assertAlmostEqual(sum(a.kwh for a in by_alias["finish"]), 1)
        self.assertAlmostEqual(sum(a.kwh for a in by_alias["asap"]), 1)
        self.assertAlmostEqual(sum(a.kwh for a in by_alias["economic"]), 1)
        self.assertEqual(min(a.start for a in by_alias["asap"]), START)
        self.assertEqual(min(a.start for a in by_alias["finish"]), START + QUARTER)
        self.assertEqual(min(a.start for a in by_alias["economic"]), START + 3 * QUARTER)
        self.assert_limits(result, jobs, 4, prices)

    def test_asap_uses_known_early_price_before_cheaper_later_price(self):
        prices = horizon([3, None, -5, 1])
        asap = job("asap", 1, 4, required=False, strategy="asap")
        result = plan_ev(prices, (asap,), 4)
        self.assertEqual([a.start for a in result.allocations], [START])
        self.assertEqual(result.unmet_kwh["asap"], 0)
        self.assertEqual(result.missing_price_slots, 1)
        self.assert_limits(result, (asap,), 4, prices)

    def test_open_ended_asap_uses_earliest_quarters_without_inventing_unmet_energy(self):
        prices = horizon([3, 2, 1, 0])
        asap = EVJob("guest", None, START + 4 * QUARTER, 4, False, "asap")
        result = plan_ev(prices, (asap,), 4)
        self.assertEqual([a.start for a in result.allocations], [
            START, START + QUARTER, START + 2 * QUARTER, START + 3 * QUARTER,
        ])
        self.assertAlmostEqual(sum(a.kwh for a in result.allocations), 4)
        self.assertEqual(dict(result.unmet_kwh), {})

    def test_unknown_energy_is_only_valid_for_flexible_asap(self):
        with self.assertRaises(ValueError):
            EVJob("economic", None, START + QUARTER, 4, False, "economic")
        with self.assertRaises(ValueError):
            EVJob("required", None, START + QUARTER, 4, True, "finish_by")

    def test_asap_cannot_reduce_mandatory_delivery_and_is_deterministic(self):
        prices = horizon([8, 1, 7])
        mandatory = job("must-finish", 2, 2, required=True)
        asap = job("soon", 2, 3, required=False, strategy="asap")
        result = plan_ev(prices, (asap, mandatory), 4)
        self.assertEqual(result.unmet_kwh["must-finish"], 0)
        self.assertEqual(result.unmet_kwh["soon"], 1)
        self.assertEqual(result, plan_ev(prices, (mandatory, asap), 4))
        self.assert_limits(result, (asap, mandatory), 4, prices)

    def test_infeasible_deadline_has_explicit_unmet(self):
        prices = horizon([1, 2, 3])
        jobs = (job("required", 2, 1), job("flex", 2, 3, required=False))
        result = plan_ev(prices, jobs, 4)
        self.assertEqual(dict(result.unmet_kwh), {"required": 1, "flex": 0})
        self.assert_limits(result, jobs, 4, prices)

    def test_missing_price_not_zero_and_partial_current_slot_skipped(self):
        prices = horizon([-500, None, 2], as_of=START + timedelta(minutes=1))
        jobs = (job("required", 2, 3),)
        result = plan_ev(prices, jobs, 4)
        self.assertEqual(result.missing_price_slots, 1)
        self.assertEqual(result.usable_price_slots, 1)
        self.assertEqual(result.unmet_kwh["required"], 1)
        self.assertEqual(result.total_cost_sek, 2)
        self.assertFalse(result.price_complete)
        self.assertEqual(result.price_coverage, .5)
        self.assert_limits(result, jobs, 4, prices)

    def test_negative_price_does_not_overcharge_and_fractional_energy(self):
        prices = horizon([-.5, -2, -1])
        jobs = (job("required", .37, 3),)
        result = plan_ev(prices, jobs, 4)
        self.assertEqual(len(result.allocations), 1)
        self.assertEqual(result.allocations[0].start, START + QUARTER)
        self.assertAlmostEqual(result.allocations[0].kwh, .37)
        self.assertAlmostEqual(result.total_cost_sek, -.74)
        self.assert_limits(result, jobs, 4, prices)

    def test_marginal_price_consistency(self):
        prices = horizon([1, 2])
        slots = list(prices.slots)
        slots[0] = replace(slots[0], interval=replace(slots[0].interval, buy_sek_kwh=20))
        marginal = replace(prices, slots=tuple(slots))
        jobs = (job("required", 1, 2),)
        result = plan_ev(marginal, jobs, 4)
        self.assertEqual(result.price_basis, "marginal_buy")
        self.assertEqual(result.allocations[0].start, START + QUARTER)
        slots[1] = replace(slots[1], interval=replace(slots[1].interval, buy_sek_kwh=None))
        result = plan_ev(replace(prices, slots=tuple(slots)), jobs, 4)
        self.assertEqual(result.price_basis, "spot_only")
        self.assertEqual(result.allocations[0].start, START)
        self.assertEqual(result.total_cost_sek, 1)

    def test_no_prices_zero_capacity_and_zero_need(self):
        jobs = (job("required", 1, 2), job("none", 0, 2))
        for prices, site in ((horizon([None, None]), 4), (horizon([1, 2]), 0)):
            result = plan_ev(prices, jobs, site)
            self.assertEqual(result.allocations, ())
            self.assertEqual(dict(result.unmet_kwh), {"none": 0, "required": 1})
            self.assert_limits(result, jobs, site, prices)
        result = plan_ev(horizon([1, 2], as_of=START + 3 * QUARTER), jobs, 4)
        self.assertFalse(result.price_complete)
        self.assertEqual(result.usable_price_slots, 0)

    def test_dst_repeated_local_hour_distinct_and_exact_deadline(self):
        zone = ZoneInfo("Europe/Stockholm")
        first = datetime(2030, 10, 27, 2, tzinfo=zone, fold=0)
        second = datetime(2030, 10, 27, 2, tzinfo=zone, fold=1)
        start = first.astimezone(timezone.utc)
        prices = horizon([3, 5, 5, 5, 1, 5], start=start, as_of=start)
        job1 = EVJob("first", 1, first + timedelta(minutes=15), 4)
        # Exact second occurrence; use aware UTC arithmetic to preserve fold.
        job2 = EVJob("second", 1, second.astimezone(timezone.utc) + QUARTER, 4)
        result = plan_ev(prices, (job1, job2), 4)
        self.assertEqual([a.start.astimezone(zone).fold for a in result.allocations], [0, 1])
        self.assert_limits(result, (job1, job2), 4, prices)

    def test_partial_deadline_no_full_slot(self):
        prices = horizon([1, 2])
        j = EVJob("short", 1, START + timedelta(minutes=14), 4)
        result = plan_ev(prices, (j,), 4)
        self.assertEqual(result.unmet_kwh["short"], 1)
        self.assertEqual(result.allocations, ())

    def test_validation_duplicate_invalid_bounds_and_aware_times(self):
        for kw in (0, -1, float("nan"), float("inf"), True):
            with self.assertRaises(ValueError):
                job("bad", 1, 1, kw=kw)
        for value in (float("nan"), -1, 10001, True):
            with self.assertRaises(ValueError):
                job("bad", value, 1)
        with self.assertRaises(ValueError):
            EVJob("bad", 1, datetime(2030, 1, 2), 4)
        with self.assertRaises(ValueError):
            job("bad", 1, 1, required=1)
        with self.assertRaises(ValueError):
            plan_ev(horizon([1]), (job("duplicate", 1, 1), job("duplicate", 2, 1)), 4)
        with self.assertRaises(ValueError):
            plan_ev(horizon([1]), (), float("inf"))
        with self.assertRaises(ValueError):
            plan_ev(horizon([1] * 289), (), 4)
        with self.assertRaises(ValueError):
            plan_ev(horizon([1]), tuple(job(str(i), 1, 1) for i in range(17)), 4)

    def test_small_exact_integer_oracle_and_input_order_independence(self):
        # Integral flow networks admit integral optimum with integral caps.
        # Enumerate small integer schedules to independently verify the
        # lexicographic objective for 30 reproducible mixed-priority cases.
        rng = random.Random(30)
        for _ in range(30):
            prices = horizon([rng.randint(-3, 5) for _ in range(3)])
            strategies = [rng.choice(["finish_by", "asap", "economic"]) for _ in range(2)]
            jobs = tuple(job(str(i), rng.randint(1, 3), rng.randint(1, 3),
                             kw=rng.choice([4, 8]), required=strategies[i] == "finish_by",
                             strategy=strategies[i]) for i in range(2))
            site = rng.choice([4, 8])
            result = plan_ev(prices, jobs, site)
            best = None
            for values in product(range(3), repeat=6):
                if any(sum(values[i * 3+t] for i in range(2)) > site/4 for t in range(3)):
                    continue
                totals = [sum(values[i*3:i*3+3]) for i in range(2)]
                if any(totals[i] > j.required_kwh or
                       any(values[i*3+t] > j.max_kw/4 or
                           (values[i*3+t] and prices.slots[t].end > j.deadline)
                           for t in range(3)) for i, j in enumerate(jobs)):
                    continue
                req = sum(totals[i] for i, j in enumerate(jobs) if j.required)
                asap = sum(totals[i] for i, j in enumerate(jobs) if j.strategy == "asap")
                economic = sum(totals[i] for i, j in enumerate(jobs) if j.strategy == "economic")
                asap_time = sum(values[i*3+t] * t for i, j in enumerate(jobs)
                                if j.strategy == "asap" for t in range(3))
                cost = sum(values[i*3+t] * prices.slots[t].interval.buy_sek_kwh
                           for i in range(2) for t in range(3))
                objective = (-req, -asap, -economic, asap_time, cost)
                best = objective if best is None else min(best, objective)
            req = sum(j.required_kwh-result.unmet_kwh[j.alias] for j in jobs if j.required)
            asap = sum(j.required_kwh-result.unmet_kwh[j.alias] for j in jobs if j.strategy == "asap")
            economic = sum(j.required_kwh-result.unmet_kwh[j.alias] for j in jobs if j.strategy == "economic")
            asap_time = sum(a.kwh * int((a.start - START) / QUARTER)
                            for a in result.allocations
                            if next(j for j in jobs if j.alias == a.alias).strategy == "asap")
            self.assertEqual((-req, -asap, -economic, asap_time, result.total_cost_sek), best)
            self.assertEqual(result, plan_ev(prices, tuple(reversed(jobs)), site))
            self.assert_limits(result, jobs, site, prices)


if __name__ == "__main__":
    unittest.main()
