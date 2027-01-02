"""Read-only Home Assistant energy-resource source mapping."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from .model import Signal, TimestampKind, normalize_value


RESOURCE_SOURCES = {
    "solar": {"pv_power": (Signal.PV_POWER, True), "pv_measured_at": (None, False)},
    "battery": {"soc": (Signal.BATTERY_SOC, True),
                "battery_power": (Signal.BATTERY_POWER, False),
                "battery_measured_at": (None, False)},
    "household_load": {"house_load": (Signal.HOUSE_LOAD, True),
                       "house_load_measured_at": (None, False)},
}

TIME_SOURCE_BY_SIGNAL = {
    "pv_power": "pv_measured_at",
    "soc": "battery_measured_at",
    "battery_power": "battery_measured_at",
    "house_load": "house_load_measured_at",
}


@dataclass(frozen=True, slots=True)
class ResourceReading:
    """A normalized value with source measurement and HA observation times."""

    value: float | None
    unit: str
    measured_at: datetime | None
    observed_at: datetime | None
    timestamp_kind: TimestampKind
    reason: str | None = None


def _validate_source_mapping(
    provider: str, sources: dict[str, str]
) -> dict[str, tuple[Signal | None, bool]]:
    """Validate the resource's sensor keys and required signal contract."""
    spec = RESOURCE_SOURCES.get(provider)
    if spec is None:
        raise ValueError("Unsupported energy resource")
    if not isinstance(sources, dict):
        raise ValueError("Resource sources must be a mapping")
    if any(key not in sources for key, (_, required) in spec.items() if required):
        raise ValueError("Required resource source is missing")
    for key, entity_id in sources.items():
        if key not in spec or not isinstance(entity_id, str) or not entity_id.startswith("sensor."):
            raise ValueError("Invalid resource source")
    return spec


def validate_resource_sources(provider: str, sources: dict[str, str], entity_lookup) -> str:
    """Require registered sensor entities; resource signals may span HA devices."""
    spec = _validate_source_mapping(provider, sources)
    entries = {}
    for key, entity_id in sources.items():
        entry = entity_lookup(entity_id)
        if entry is None or getattr(entry, "domain", None) != "sensor":
            raise ValueError("Resource source is not a registered sensor")
        entries[key] = entry

    # Keep one stable identity per provider/device where possible. Sensors
    # without a device are still valid and use the required signal's entity ID.
    primary_key = next(key for key, (_, required) in spec.items() if required)
    primary_entity_id = sources[primary_key]
    primary_device_id = getattr(entries[primary_key], "device_id", None)
    return primary_device_id or primary_entity_id


def _parse_timestamp(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        return None
    return parsed


def read_resource(provider: str, sources: dict[str, str], states) -> dict[str, ResourceReading]:
    """Read mapped sensors without inferring units, timestamps, or zeroes."""
    spec = _validate_source_mapping(provider, sources)
    result: dict[str, ResourceReading] = {}
    for key, entity_id in sources.items():
        signal, _ = spec[key]
        if signal is None:
            continue
        unit = "%" if signal == Signal.BATTERY_SOC else "kW"
        state = states.get(entity_id)
        if state is None or state.state in {"unknown", "unavailable"}:
            result[key] = ResourceReading(None, unit, None, None, TimestampKind.UNKNOWN, "missing")
            continue
        seen = getattr(state, "last_reported", None) or getattr(state, "last_updated", None)
        if not isinstance(seen, datetime) or seen.tzinfo is None or seen.utcoffset() is None:
            seen = None
        timestamp_key = TIME_SOURCE_BY_SIGNAL.get(key)
        measured_at = None
        time_reason = "measurement_time_unknown"
        if timestamp_key and (timestamp_entity := sources.get(timestamp_key)):
            timestamp_state = states.get(timestamp_entity)
            if timestamp_state is not None:
                measured_at = _parse_timestamp(timestamp_state.state)
                time_reason = "measurement_time_unknown" if measured_at else "invalid_measurement_time"
                if measured_at and seen and measured_at > seen:
                    measured_at = None
                    time_reason = "invalid_measurement_time"
        try:
            raw = float(state.state)
            normalized = normalize_value(signal, raw, state.attributes.get("unit_of_measurement", ""))
        except (TypeError, ValueError, OverflowError):
            result[key] = ResourceReading(None, unit, measured_at, seen,
                                          TimestampKind.MEASURED if measured_at else TimestampKind.UNKNOWN,
                                          "invalid_value_or_unit")
            continue
        result[key] = ResourceReading(normalized, unit, measured_at, seen,
                                      TimestampKind.MEASURED if measured_at else TimestampKind.UNKNOWN,
                                      None if measured_at else time_reason)
    return result
