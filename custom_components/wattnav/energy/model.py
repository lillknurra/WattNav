"""Immutable data contract for the read-only energy planner."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from enum import StrEnum
from math import isfinite
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

UTC = timezone.utc
QUARTER = timedelta(minutes=15)


class Signal(StrEnum):
    BATTERY_SOC = "battery_soc"
    BATTERY_POWER = "battery_power"  # DC, positive charge, negative discharge
    PV_POWER = "pv_power"  # AC
    HOUSE_LOAD = "house_load"  # AC, excludes EV
    EV_POWER = "ev_power"  # AC, aggregate
    GRID_POWER = "grid_power"  # AC, positive import, negative export
    PHASE_L1_CURRENT = "phase_l1_current"  # signed A, diagnostic only
    PHASE_L2_CURRENT = "phase_l2_current"
    PHASE_L3_CURRENT = "phase_l3_current"


class TimestampKind(StrEnum):
    MEASURED = "measured"
    ESTIMATED = "estimated"
    UNKNOWN = "unknown"


class Quality(StrEnum):
    FRESH = "fresh"
    MISSING = "missing"
    STALE = "stale"
    AMBIGUOUS = "ambiguous"
    INVALID_TIMESTAMP = "invalid_timestamp"
    UNKNOWN_TIMESTAMP = "unknown_timestamp"
    ESTIMATED_TIMESTAMP = "estimated_timestamp"


def utc(value: datetime) -> datetime:
    """Reject naive timestamps; always compare on the UTC timeline."""
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("An aware timestamp is required")
    return value.astimezone(UTC)


def finite(value: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("A finite numeric value is required")
    try:
        result = float(value)
    except OverflowError as err:
        raise ValueError("Value is out of range") from err
    if not isfinite(result):
        raise ValueError("A finite numeric value is required")
    return result


def quarter_boundary(value: datetime) -> datetime:
    value = utc(value)
    if value.minute % 15 or value.second or value.microsecond:
        raise ValueError("Expected a UTC quarter-hour boundary")
    return value


def nonempty(value: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Non-empty source or alias required")
    return value


def delivery_bounds(day: date, zone: str) -> tuple[datetime, datetime]:
    """Local market day boundaries, including 23/25-hour DST days."""
    if not isinstance(day, date) or isinstance(day, datetime):
        raise ValueError("Expected a market date")
    try:
        tz = ZoneInfo(zone)
    except (ZoneInfoNotFoundError, TypeError, ValueError) as err:
        raise ValueError("Invalid market time zone") from err
    return (
        quarter_boundary(datetime.combine(day, time.min, tzinfo=tz)),
        quarter_boundary(datetime.combine(day + timedelta(days=1), time.min, tzinfo=tz)),
    )


def canonical_unit(signal: Signal) -> str:
    signal = Signal(signal)
    if signal == Signal.BATTERY_SOC:
        return "%"
    if signal in (Signal.PHASE_L1_CURRENT, Signal.PHASE_L2_CURRENT, Signal.PHASE_L3_CURRENT):
        return "A"
    return "kW"


def normalize_value(signal: Signal, value: float, unit: str) -> float:
    """Normalize explicit units; never infer sign, AC/DC location or EV inclusion."""
    signal = Signal(signal)
    number = finite(value)
    target = canonical_unit(signal)
    if target == "kW" and unit == "W":
        number /= 1000
    elif target != unit:
        raise ValueError("Incompatible signal unit")
    if signal == Signal.BATTERY_SOC and not 0 <= number <= 100:
        raise ValueError("SOC outside 0–100 percent")
    if signal in (Signal.PV_POWER, Signal.HOUSE_LOAD, Signal.EV_POWER) and number < 0:
        raise ValueError("Consumption and PV magnitude cannot be negative")
    return number


@dataclass(frozen=True, slots=True)
class Observation:
    signal: Signal
    value: float | None
    unit: str
    source: str
    measured_at: datetime | None
    observed_at: datetime
    timestamp_kind: TimestampKind
    ambiguous: bool = False

    def __post_init__(self) -> None:
        signal = Signal(self.signal)
        kind = TimestampKind(self.timestamp_kind)
        object.__setattr__(self, "signal", signal)
        object.__setattr__(self, "timestamp_kind", kind)
        nonempty(self.source)
        if not isinstance(self.ambiguous, bool):
            raise ValueError("Ambiguity must be a boolean")
        if self.ambiguous and self.value is not None:
            raise ValueError("An ambiguous observation cannot carry a selected value")
        if self.value is not None:
            object.__setattr__(self, "value", normalize_value(signal, self.value, self.unit))
        elif self.unit not in (("W", "kW") if canonical_unit(signal) == "kW" else (canonical_unit(signal),)):
            raise ValueError("Incompatible signal unit")
        object.__setattr__(self, "unit", canonical_unit(signal))
        object.__setattr__(self, "observed_at", utc(self.observed_at))
        if self.measured_at is not None:
            object.__setattr__(self, "measured_at", utc(self.measured_at))
        if (self.measured_at is None) != (kind == TimestampKind.UNKNOWN):
            raise ValueError("Timestamp kind must match known or unknown measurement time")

    def quality(self, decision_time: datetime, max_age: timedelta) -> Quality:
        """Evaluate at decision time; observation time is not measurement time."""
        now = utc(decision_time)
        if not isinstance(max_age, timedelta) or max_age < timedelta(0):
            raise ValueError("A nonnegative maximum age is required")
        if self.observed_at > now or (
            self.measured_at is not None and self.measured_at > self.observed_at
        ):
            return Quality.INVALID_TIMESTAMP
        if self.ambiguous:
            return Quality.AMBIGUOUS
        if self.value is None:
            return Quality.MISSING
        if self.measured_at is None:
            return Quality.UNKNOWN_TIMESTAMP
        if now - self.measured_at > max_age:
            return Quality.STALE
        if self.timestamp_kind != TimestampKind.MEASURED:
            return Quality.ESTIMATED_TIMESTAMP
        return Quality.FRESH

    def fresh_value(self, decision_time: datetime, max_age: timedelta) -> float | None:
        return self.value if self.quality(decision_time, max_age) == Quality.FRESH else None


@dataclass(frozen=True, slots=True)
class BatteryConfig:
    nominal_capacity_kwh: float
    min_soc_pct: float
    max_soc_pct: float
    max_charge_ac_kw: float
    max_discharge_ac_kw: float
    charge_efficiency: float
    discharge_efficiency: float

    def __post_init__(self) -> None:
        for name in self.__dataclass_fields__:
            object.__setattr__(self, name, finite(getattr(self, name)))
        if self.nominal_capacity_kwh <= 0 or not 0 <= self.min_soc_pct < self.max_soc_pct <= 100:
            raise ValueError("Invalid battery capacity or SOC limits")
        if min(self.max_charge_ac_kw, self.max_discharge_ac_kw) < 0:
            raise ValueError("Battery power limits cannot be negative")
        if not (0 < self.charge_efficiency <= 1 and 0 < self.discharge_efficiency <= 1):
            raise ValueError("Efficiencies must be fractions in (0, 1]")


@dataclass(frozen=True, slots=True)
class EVRequirement:
    alias: str
    required_ac_kwh: float | None
    departure_at: datetime | None

    def __post_init__(self) -> None:
        nonempty(self.alias)
        if self.required_ac_kwh is not None:
            value = finite(self.required_ac_kwh)
            if value < 0:
                raise ValueError("EV energy requirement cannot be negative")
            object.__setattr__(self, "required_ac_kwh", value)
        if self.departure_at is not None:
            object.__setattr__(self, "departure_at", utc(self.departure_at))


@dataclass(frozen=True, slots=True)
class PriceInterval:
    """SEK/kWh; spot excluding VAT, marginal buy/sell optional and independent."""
    start: datetime
    end: datetime
    spot_sek_kwh: float
    buy_sek_kwh: float | None = None
    sell_sek_kwh: float | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "start", quarter_boundary(self.start))
        object.__setattr__(self, "end", quarter_boundary(self.end))
        if self.end - self.start != QUARTER:
            raise ValueError("Price interval must be exactly 15 elapsed minutes")
        object.__setattr__(self, "spot_sek_kwh", finite(self.spot_sek_kwh))
        for name in ("buy_sek_kwh", "sell_sek_kwh"):
            if getattr(self, name) is not None:
                object.__setattr__(self, name, finite(getattr(self, name)))


@dataclass(frozen=True, slots=True)
class PriceSnapshot:
    """One market day's available price revision, possibly incomplete."""
    market_date: date
    market_zone: str
    area: str
    source: str
    observed_at: datetime
    intervals: tuple[PriceInterval, ...]

    def __post_init__(self) -> None:
        nonempty(self.area)
        nonempty(self.source)
        object.__setattr__(self, "observed_at", utc(self.observed_at))
        start, end = delivery_bounds(self.market_date, self.market_zone)
        intervals = tuple(self.intervals)
        if any(not isinstance(i, PriceInterval) for i in intervals):
            raise ValueError("Expected price intervals")
        intervals = tuple(sorted(intervals, key=lambda i: i.start))
        previous_end = start
        for i in intervals:
            if i.start < previous_end or i.end > end:
                raise ValueError("Overlapping, duplicate or out-of-day price interval")
            previous_end = i.end
        object.__setattr__(self, "intervals", intervals)


@dataclass(frozen=True, slots=True)
class InputSnapshot:
    """A household input sample; one selected observation per signal."""
    decision_time: datetime
    battery: BatteryConfig
    observations: tuple[Observation, ...]
    ev_requirements: tuple[EVRequirement, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "decision_time", utc(self.decision_time))
        if not isinstance(self.battery, BatteryConfig):
            raise ValueError("Expected battery configuration")
        observations = tuple(self.observations)
        ev_requirements = tuple(self.ev_requirements)
        if any(not isinstance(o, Observation) for o in observations):
            raise ValueError("Expected observations")
        if any(not isinstance(e, EVRequirement) for e in ev_requirements):
            raise ValueError("Expected EV requirements")
        if len({o.signal for o in observations}) != len(observations):
            raise ValueError("Select exactly one authoritative source per signal")
        if len({e.alias for e in ev_requirements}) != len(ev_requirements):
            raise ValueError("Duplicate EV alias")
        object.__setattr__(self, "observations", observations)
        object.__setattr__(self, "ev_requirements", ev_requirements)

    def observation(self, signal: Signal) -> Observation | None:
        signal = Signal(signal)
        return next((o for o in self.observations if o.signal == signal), None)

    def quality(self, signal: Signal, max_age: timedelta) -> Quality:
        observation = self.observation(signal)
        return observation.quality(self.decision_time, max_age) if observation else Quality.MISSING

    def fresh_value(self, signal: Signal, max_age: timedelta) -> float | None:
        observation = self.observation(signal)
        return observation.fresh_value(self.decision_time, max_age) if observation else None
