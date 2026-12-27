"""Offline Nord Pool service and market-day validation; synthetic data only."""
import asyncio
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import sys
import types
import unittest

ROOT = Path(__file__).resolve().parents[1] / "custom_components/wattnav"
package = types.ModuleType("offline_nordpool")
package.__path__ = [str(ROOT)]
sys.modules[package.__name__] = package

from offline_nordpool.energy.model import delivery_bounds
from offline_nordpool.energy.nordpool import (
    configured_areas, eligible_entries, NordPoolPrices, snapshot_from_response)

UTC = timezone.utc
DAY = date(2027, 1, 15)
ZONE = "Europe/Stockholm"
AREA = "SE4"
NOW = datetime(2027, 1, 15, 6, 0, tzinfo=UTC)
ENTRY = "synthetic-entry"


def response(day, *, price=-127.3, area=AREA):
    start, end = delivery_bounds(day, ZONE)
    rows = []
    while start < end:
        next_start = start + timedelta(minutes=15)
        rows.append({"start": start.isoformat(), "end": next_start.isoformat(), "price": price})
        start = next_start
    return {area: rows}


def entry(key=ENTRY, areas=(AREA,), state="loaded", disabled=None):
    return types.SimpleNamespace(entry_id=key, state=state, disabled_by=disabled,
                                 data={"areas": list(areas), "currency": "EUR"})


class Services:
    def __init__(self):
        self.approved = True
        self.calls = []
        self.days = {}

    def has_service(self, domain, name):
        return self.approved and (domain, name) == ("nordpool", "get_prices_for_date")

    async def async_call(self, domain, service, data, **kwargs):
        self.calls.append((domain, service, data, kwargs))
        result = self.days.get(date.fromisoformat(data["date"]))
        if isinstance(result, Exception):
            raise result
        return result


def hass(*entries):
    active = list(entries)
    return types.SimpleNamespace(services=Services(), entries=active,
                                 config_entries=types.SimpleNamespace(async_entries=lambda _: active))


def settings(**overrides):
    return {"price_source": ENTRY, "price_format": "nordpool", "price_area": AREA,
            "market_zone": ZONE, "horizon_hours": 48, **overrides}


def slots(horizon):
    return [s for s in horizon.slots if s.interval is not None]


class PriceResponseTests(unittest.TestCase):
    def test_valid_dst_days_and_conversion(self):
        for day, expected in ((DAY, 96), (date(2027, 3, 28), 92), (date(2027, 10, 31), 100)):
            snapshot = snapshot_from_response(response(day), day, AREA, ZONE, NOW)
            self.assertEqual(len(snapshot.intervals), expected)
            self.assertAlmostEqual(snapshot.intervals[0].spot_sek_kwh, -.1273)
            self.assertIsNone(snapshot.intervals[0].buy_sek_kwh)
            self.assertEqual(snapshot.observed_at, NOW)
            self.assertEqual(len({i.start for i in snapshot.intervals}), expected)

    def test_partial_and_empty_days(self):
        partial = response(DAY)
        partial[AREA] = partial[AREA][::2]
        self.assertEqual(len(snapshot_from_response(partial, DAY, AREA, ZONE, NOW).intervals), 48)
        self.assertEqual(snapshot_from_response({AREA: []}, DAY, AREA, ZONE, NOW).intervals, ())

    def test_reject_wrong_market_malformed_hourly_duplicate_and_naive(self):
        for bad in (
            lambda r: r.update(SE3=[]),
            lambda r: r[AREA].append(r[AREA][0].copy()),
            lambda r: r[AREA][0].update(start="2027-01-15T00:00:00"),
            lambda r: r[AREA][0].update(end=r[AREA][4]["start"]),
            lambda r: r[AREA][0].update(price=float("nan")),
            lambda r: r[AREA][0].update(price=True),
            lambda r: r[AREA][0].update(price="1200"),
            lambda r: r[AREA][0].update(start="2027-01-13T23:00:00+00:00",
                                         end="2027-01-13T23:15:00+00:00"),
            lambda r: r[AREA].append({"start": 2, "end": 3, "price": 0}),
        ):
            r = response(DAY)
            bad(r)
            with self.assertRaises((ValueError, KeyError, TypeError)):
                snapshot_from_response(r, DAY, AREA, ZONE, NOW)
        for malformed in (None, {}, {"SE3": []}, {AREA: "invalid"}, {AREA: [{}] * 101}):
            with self.assertRaises(ValueError):
                snapshot_from_response(malformed, DAY, AREA, ZONE, NOW)


class AdapterTests(unittest.IsolatedAsyncioTestCase):
    def test_discovery_only_loaded_official_action_and_area(self):
        h = hass(entry(), entry("other", ("SE3", AREA)), entry("off", ("SE2",), disabled="user"),
                 entry("notloaded", ("SE1",), state="not_loaded"), entry("malformed", ("", 4)))
        self.assertEqual(configured_areas(h), ("SE3", AREA))
        self.assertEqual(tuple(e.entry_id for e in eligible_entries(h, AREA)), (ENTRY, "other"))
        h.services.approved = False
        self.assertEqual(configured_areas(h), ())
        self.assertEqual(eligible_entries(h, AREA), ())

    async def test_response_only_schema_independent_missing_tomorrow_and_retry(self):
        h = hass(entry())
        h.services.days = {DAY: response(DAY), DAY + timedelta(days=1): RuntimeError("unpublished")}
        adapter = NordPoolPrices(h)
        result = await adapter.async_horizon(settings(), NOW)
        self.assertEqual(len(result.slots), 192)
        self.assertEqual(len(slots(result)), 68)
        for call, day in zip(h.services.calls, (DAY, DAY + timedelta(days=1))):
            self.assertEqual(call, ("nordpool", "get_prices_for_date",
                                    {"config_entry": ENTRY, "areas": [AREA], "currency": "SEK",
                                     "date": day.isoformat()}, {"blocking": True, "return_response": True}))
        await adapter.async_horizon(settings(), NOW + timedelta(minutes=1))
        self.assertEqual(len(h.services.calls), 2)
        h.services.days[DAY + timedelta(days=1)] = response(DAY + timedelta(days=1), price=500)
        updated = await adapter.async_horizon(settings(), NOW + timedelta(minutes=15))
        self.assertEqual(len(h.services.calls), 3)
        self.assertTrue(any(s.interval.spot_sek_kwh == .5 for s in slots(updated)))
        self.assertEqual(slots(updated)[0].snapshot_observed_at, NOW)
        # Repeated refreshes do not issue API calls each minute.
        await adapter.async_horizon(settings(), NOW + timedelta(minutes=16))
        self.assertEqual(len(h.services.calls), 3)

    async def test_diagnostics_from_native_response_and_cached_revision(self):
        from offline_nordpool.energy.ev_runtime import solve, redacted
        h = hass(entry())
        h.services.days = {DAY: response(DAY), DAY + timedelta(days=1): RuntimeError("unpublished")}
        adapter = NordPoolPrices(h)
        for now in (NOW, NOW + timedelta(minutes=1)):
            horizon = await adapter.async_horizon(settings(), now)
            report = redacted(solve((horizon, (), 11, (), {}), now))
            summary = report["price_summary"]
            self.assertEqual(summary["source"], "ha_nordpool_service")
            self.assertEqual(summary["area"], AREA)
            self.assertEqual(summary["total_slots"], 192)
            self.assertEqual(summary["usable_price_slots"], len(slots(horizon)))
            self.assertAlmostEqual(summary["spot_mean_sek_kwh"], -.1273)
            self.assertEqual(summary["latest_price_observed_at_utc"], NOW.isoformat())
            self.assertEqual(len(report["spot_sek_kwh"]), 192)
            self.assertEqual(report["spot_sek_kwh"][0], -.1273)
            self.assertIsNone(report["spot_sek_kwh"][-1])
            self.assertNotIn(ENTRY, str(report))
        self.assertEqual(len(h.services.calls), 2)

    async def test_today_failure_does_not_invalidate_tomorrow(self):
        h = hass(entry())
        h.services.days = {DAY: RuntimeError("failed"), DAY + timedelta(days=1): response(DAY + timedelta(days=1))}
        result = await NordPoolPrices(h).async_horizon(settings(), NOW)
        self.assertEqual(len(slots(result)), 96)

    async def test_failed_transport_retention_expires_and_malformed_drops_immediately(self):
        for invalid in (False, True):
            h = hass(entry())
            h.services.days[DAY] = response(DAY)
            adapter = NordPoolPrices(h)
            await adapter.async_horizon(settings(), NOW)
            h.services.days[DAY] = {AREA: [{}]} if invalid else RuntimeError("failed")
            refreshed = await adapter.async_horizon(settings(), NOW + timedelta(hours=1))
            self.assertEqual(bool(slots(refreshed)), not invalid)
            result = await adapter.async_horizon(settings(), NOW + timedelta(hours=3, minutes=1))
            self.assertFalse(slots(result))

    async def test_reconfigured_or_disabled_source_invalidates_cache(self):
        h = hass(entry())
        h.services.days[DAY] = response(DAY)
        adapter = NordPoolPrices(h)
        self.assertTrue(slots(await adapter.async_horizon(settings(), NOW)))
        h.entries[0].data["areas"] = ["SE3"]
        self.assertFalse(slots(await adapter.async_horizon(settings(), NOW + timedelta(minutes=1))))
        h.entries[0].data["areas"] = [AREA]
        self.assertTrue(slots(await adapter.async_horizon(settings(), NOW + timedelta(minutes=2))))
        self.assertFalse(slots(await adapter.async_horizon(settings(price_source="unknown"), NOW + timedelta(minutes=3))))
        h.services.approved = False
        self.assertFalse(slots(await adapter.async_horizon(settings(), NOW + timedelta(minutes=4))))

    async def test_rollover_cache_prunes_yesterday_and_reuses_tomorrow(self):
        h = hass(entry())
        tomorrow = DAY + timedelta(days=1)
        h.services.days = {DAY: response(DAY), tomorrow: response(tomorrow),
                           tomorrow + timedelta(days=1): response(tomorrow + timedelta(days=1))}
        adapter = NordPoolPrices(h)
        before_midnight = delivery_bounds(DAY, ZONE)[1] - timedelta(minutes=15)
        await adapter.async_horizon(settings(), before_midnight)
        result = await adapter.async_horizon(settings(), before_midnight + timedelta(minutes=16))
        self.assertEqual(len(h.services.calls), 3)
        self.assertEqual(set(adapter._cache), {tomorrow, tomorrow + timedelta(days=1)})
        self.assertEqual(result.slots[0].start, before_midnight + timedelta(minutes=30))

    async def test_finish_time_aligns_horizon_and_provenance(self):
        h = hass(entry())
        h.services.days[DAY] = response(DAY)
        finished = NOW + timedelta(seconds=2)
        adapter = NordPoolPrices(h, clock=lambda: finished)
        result = await adapter.async_horizon(settings(), NOW)
        self.assertEqual(result.as_of, finished)
        self.assertEqual(result.slots[0].start, NOW + timedelta(minutes=15))
        self.assertEqual(slots(result)[0].snapshot_observed_at, finished)

    async def test_cancellation_not_swallowed(self):
        h = hass(entry())
        async def cancel(*args, **kwargs):
            raise asyncio.CancelledError
        h.services.async_call = cancel
        with self.assertRaises(asyncio.CancelledError):
            await NordPoolPrices(h).async_horizon(settings(), NOW)


if __name__ == "__main__":
    unittest.main()
