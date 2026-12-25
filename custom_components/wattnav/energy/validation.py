"""As-of price horizon selection, independent of HA and device APIs."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Iterable
from zoneinfo import ZoneInfo

from .model import (
    QUARTER, PriceInterval, PriceSnapshot, delivery_bounds, nonempty,
    quarter_boundary, utc,
)


@dataclass(frozen=True, slots=True)
class PriceSlot:
    start: datetime
    end: datetime
    interval: PriceInterval | None
    snapshot_observed_at: datetime | None

    def __post_init__(self) -> None:
        object.__setattr__(self, "start", quarter_boundary(self.start))
        object.__setattr__(self, "end", quarter_boundary(self.end))
        if self.end - self.start != QUARTER:
            raise ValueError("Invalid price slot duration")
        if self.snapshot_observed_at is not None:
            object.__setattr__(self, "snapshot_observed_at", utc(self.snapshot_observed_at))
        if self.interval is not None and (
            not isinstance(self.interval, PriceInterval)
            or self.interval.start != self.start or self.interval.end != self.end
            or self.snapshot_observed_at is None
        ):
            raise ValueError("Price interval must match its slot and have provenance")


@dataclass(frozen=True, slots=True)
class PriceHorizon:
    as_of: datetime
    area: str
    market_zone: str
    source: str
    slots: tuple[PriceSlot, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "as_of", utc(self.as_of))
        nonempty(self.area)
        nonempty(self.source)
        slots = tuple(self.slots)
        if not slots or any(not isinstance(slot, PriceSlot) for slot in slots):
            raise ValueError("Expected a non-empty price horizon")
        delivery_bounds(slots[0].start.date(), self.market_zone)
        for index, slot in enumerate(slots):
            if index and slots[index - 1].end != slot.start:
                raise ValueError("Horizon must have contiguous slots, including missing prices")
            if slot.snapshot_observed_at is not None and slot.snapshot_observed_at > self.as_of:
                raise ValueError("Future price knowledge is not allowed")
        object.__setattr__(self, "slots", slots)

    @property
    def complete(self) -> bool:
        """All delivery intervals have spot prices, not necessarily buy/sell."""
        return bool(self.slots) and all(slot.interval is not None for slot in self.slots)

    @property
    def marginal_prices_complete(self) -> bool:
        return self.complete and all(
            slot.interval.buy_sek_kwh is not None and slot.interval.sell_sek_kwh is not None
            for slot in self.slots
        )


def select_price_horizon(
    snapshots: Iterable[PriceSnapshot],
    *,
    start: datetime,
    end: datetime,
    as_of: datetime,
    area: str,
    market_zone: str,
    source: str,
) -> PriceHorizon:
    """Select the latest known revision per local delivery day.

    A revision may have gaps. Do not mix it with older revisions or turn gaps
    into zeros. Conflicting snapshots at the selected timestamp are rejected.
    Slots are half-open in UTC, including repeated local hours on DST days.
    """
    start, end, as_of = quarter_boundary(start), quarter_boundary(end), utc(as_of)
    if start >= end or end - start > timedelta(hours=72):
        raise ValueError("Expected a non-empty horizon of at most 72 elapsed hours")
    nonempty(area)
    nonempty(source)
    delivery_bounds(start.date(), market_zone)  # validate market timezone
    tz = ZoneInfo(market_zone)
    selected: dict[date, PriceSnapshot] = {}
    conflicts: set[date] = set()
    for snapshot in snapshots:
        if not isinstance(snapshot, PriceSnapshot):
            raise ValueError("Expected a price snapshot")
        if (
            snapshot.area != area or snapshot.market_zone != market_zone
            or snapshot.source != source or snapshot.observed_at > as_of
        ):
            continue
        day = snapshot.market_date
        day_start, day_end = delivery_bounds(day, market_zone)
        if day_start >= end or day_end <= start:
            continue
        previous = selected.get(day)
        if previous is None or snapshot.observed_at > previous.observed_at:
            selected[day] = snapshot
            conflicts.discard(day)
        elif snapshot.observed_at == previous.observed_at and snapshot != previous:
            conflicts.add(day)
    if conflicts:
        raise ValueError("Conflicting price revisions at the selected timestamp")

    by_day = {
        day: {interval.start: interval for interval in snapshot.intervals}
        for day, snapshot in selected.items()
    }
    slots = []
    current = start
    while current < end:
        day = current.astimezone(tz).date()
        snapshot = selected.get(day)
        interval = by_day.get(day, {}).get(current)
        slots.append(PriceSlot(current, current + QUARTER, interval,
                               snapshot.observed_at if snapshot is not None else None))
        current += QUARTER
    return PriceHorizon(as_of, area, market_zone, source, tuple(slots))
