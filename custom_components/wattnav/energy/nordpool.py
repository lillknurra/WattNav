"""Read official Home Assistant Nord Pool quarter prices for advisory plans.

The response-only ``get_prices_for_date`` action uses SEK/MWh; no template
helpers, private config IDs, rounded UI prices or device commands are needed.
"""
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
import asyncio
import re

from .model import PriceInterval, PriceSnapshot, finite, utc
from .validation import select_price_horizon
from .ev_inputs import next_quarter

DOMAIN = "nordpool"
SERVICE = "get_prices_for_date"
SOURCE = "ha_nordpool_service"
REFRESH = timedelta(hours=1)
RETRY = timedelta(minutes=15)
MAX_RETRY = timedelta(minutes=30)
MAX_AGE = timedelta(hours=3)


def _active_entries(hass):
    """Use loaded entries only, and require the core response action."""
    if not hass.services.has_service(DOMAIN, SERVICE):
        return ()
    return tuple(e for e in hass.config_entries.async_entries(DOMAIN)
                 if not getattr(e, "disabled_by", None)
                 and getattr(getattr(e, "state", None), "value", getattr(e, "state", None)) == "loaded")


def _entry_areas(entry):
    areas = entry.data.get("areas")
    if not isinstance(areas, (tuple, list)):
        return ()
    return tuple(a for a in areas if isinstance(a, str) and re.fullmatch(r"[A-Z0-9]{2,16}", a))


def configured_areas(hass):
    """Market areas configured on loaded Nord Pool entries with the action."""
    return tuple(sorted({area for entry in _active_entries(hass) for area in _entry_areas(entry)}))


def eligible_entries(hass, area):
    """Identify, but never silently guess between, matching config entries."""
    return tuple(entry for entry in _active_entries(hass) if area in _entry_areas(entry))


def _timestamp(value):
    if isinstance(value, str) and len(value) <= 40:
        value = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return utc(value)


def snapshot_from_response(response, day, area, zone, now):
    """Validate the requested day's actual UTC intervals and convert SEK/MWh.

    One malformed or duplicate row invalidates the revision; missing rows in a
    valid revision remain gaps, not zeros. The supplied timestamp is the local
    refresh observation, not the market publication time.
    """
    if not isinstance(response, dict) or set(response) != {area}:
        raise ValueError("Unexpected market response")
    rows = response[area]
    if not isinstance(rows, (list, tuple)) or len(rows) > 100:
        raise ValueError("Unexpected number of price intervals")
    intervals = []
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("Invalid market interval")
        raw = finite(row["price"])
        if abs(raw) > 10_000_000:
            raise ValueError("Price out of bounds")
        intervals.append(PriceInterval(_timestamp(row["start"]), _timestamp(row["end"]), raw / 1000))
    # PriceSnapshot enforces local delivery boundaries, overlap and duplicates.
    return PriceSnapshot(day, zone, area, SOURCE, now, tuple(intervals))


@dataclass(slots=True)
class _Cache:
    snapshot: PriceSnapshot | None
    attempted: datetime
    next_attempt: datetime
    failures: int = 0


class NordPoolPrices:
    """Per-coordinator in-memory, independently refreshed market-date revisions."""

    def __init__(self, hass, clock=None):
        self.hass = hass
        self._clock = clock
        self._source = None
        self._cache: dict[date, _Cache] = {}
        self._lock = asyncio.Lock()

    def _time(self, reference):
        return utc(self._clock()) if self._clock is not None else reference

    async def _fetch_day(self, source, area, zone, day, now):
        cached = self._cache.get(day)
        if cached and now < cached.attempted:
            # Clock jumps must not admit a future revision or block refresh.
            cached = None
            self._cache.pop(day)
        if cached and now < cached.next_attempt:
            return
        previous = cached.snapshot if cached else None
        failures = cached.failures if cached else 0
        try:
            async with asyncio.timeout(20):
                result = await self.hass.services.async_call(
                    DOMAIN, SERVICE,
                    {"config_entry": source, "areas": [area], "currency": "SEK", "date": day.isoformat()},
                    blocking=True, return_response=True)
        except Exception:
            # Confine error handling to the upstream HA service call (which may
            # raise different HA exception types or timeout on different HA versions).
            # Do not log service parameters, response bodies or exception details.
            # CancelledError propagates (BaseException), so unload may cancel.
            failures += 1
            seen = self._time(now)
            self._cache[day] = _Cache(previous, seen, seen + min(MAX_RETRY, RETRY * failures), failures)
            return
        seen = self._time(now)
        try:
            snapshot = snapshot_from_response(result, day, area, zone, seen)
        except (ValueError, KeyError, TypeError, OverflowError):
            # An invalid response must not be presented as the new known price
            # revision; discard even a previous cache rather than cover gaps.
            snapshot = None
        if snapshot is None or not snapshot.intervals:
            failures += 1
            self._cache[day] = _Cache(None, seen, seen + min(MAX_RETRY, RETRY * failures), failures)
        else:
            self._cache[day] = _Cache(snapshot, seen, seen + REFRESH)

    async def async_horizon(self, settings, now):
        """Fetch today's and optionally tomorrow's revision; preserve unknowns."""
        now = utc(now)
        area = settings["price_area"]
        zone = settings["market_zone"]
        source = settings["price_source"]
        market_today = now.astimezone(ZoneInfo(zone)).date()
        days = (market_today, market_today + timedelta(days=1))
        async with self._lock:
            source_key = (source, area, zone)
            if self._source != source_key:
                self._cache.clear()
                self._source = source_key
            for day in tuple(self._cache):
                if day not in days:
                    del self._cache[day]
            # Source might have been removed, disabled or reconfigured; do not
            # continue using a cached result from a no-longer-eligible entry.
            if any(e.entry_id == source for e in eligible_entries(self.hass, area)):
                # Separate transport/validation errors must not remove today's
                # prices merely because tomorrow hasn't been published yet.
                await asyncio.gather(*(self._fetch_day(source, area, zone, day, now) for day in days))
            else:
                self._cache.clear()
            now = self._time(now)
            if not any(e.entry_id == source for e in eligible_entries(self.hass, area)):
                self._cache.clear()
            snapshots = tuple(c.snapshot for c in self._cache.values()
                              if c.snapshot is not None and timedelta(0) <= now - c.snapshot.observed_at <= MAX_AGE)
        start = next_quarter(now)
        end = start + timedelta(hours=settings["horizon_hours"])
        return select_price_horizon(snapshots, start=start, end=end, as_of=now,
                                    area=area, market_zone=zone, source=SOURCE)
