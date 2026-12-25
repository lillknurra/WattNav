"""Small, privacy-minimising Volkswagen telemetry model; no HA dependencies."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from functools import lru_cache
import json
import math
from pathlib import Path
import re
from typing import Any

UTC = timezone.utc
SOC_MAX_AGE = timedelta(minutes=45)


@dataclass(frozen=True)
class Reading:
    value: Any
    measured_at: datetime | None
    source: str
    ambiguous: bool = False

    def quality(self, now: datetime | None = None) -> str:
        now = now or datetime.now(UTC)
        if self.ambiguous:
            return "ambiguous"
        if self.value is None:
            return "missing"
        if self.measured_at is None:
            return "unknown_timestamp"
        elapsed = now - self.measured_at
        if elapsed < timedelta(minutes=-2):
            return "invalid_timestamp"
        if elapsed > SOC_MAX_AGE:
            return "stale"
        if self.source != "field_timestamp":
            return "estimated_timestamp"
        return "fresh"


@dataclass(frozen=True)
class Snapshot:
    status: str
    request_detected: bool | None = None
    readings: dict[str, Reading] = field(default_factory=dict)
    dataset_time: datetime | None = None
    checked_at: datetime | None = None


def timestamp(raw: Any) -> datetime | None:
    try:
        if raw is None or isinstance(raw, bool):
            return None
        s = str(raw).strip()
        if re.fullmatch(r"\d{10}(?:\.\d+)?|\d{13}", s):
            num = float(s)
            return datetime.fromtimestamp(num / 1000 if num >= 1e12 else num, UTC)
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        # VW calls these UTC fields; do not infer timestamps from local HA time.
        return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)
    except (ValueError, TypeError, OverflowError, OSError):
        return None


@lru_cache(maxsize=1)
def field_map() -> dict:
    return json.loads(Path(__file__).with_name("field_map.json").read_text(encoding="utf-8"))


def number(value: Any, minimum: float, maximum: float) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        value = float(value)
        return value if math.isfinite(value) and minimum <= value <= maximum else None
    except (TypeError, ValueError):
        return None


def resolve(candidates: list[Reading]) -> Reading | None:
    candidates = [r for r in candidates if r.value is not None]
    if not candidates:
        return None
    # Prefer real field timestamp over inferred report timestamp.
    ranking = lambda r: (r.source == "field_timestamp", r.measured_at or datetime.min.replace(tzinfo=UTC))
    best = max(map(ranking, candidates))
    winners = [r for r in candidates if ranking(r) == best]
    if any(r.value != winners[0].value for r in winners):
        return Reading(None, winners[0].measured_at, winners[0].source, True)
    return winners[0]


def parse_payload(payload: dict, vin: str) -> dict[str, Reading]:
    """Never expose arbitrary fields, VIN, position, user ID or raw vehicle exports."""
    reported_vin = payload.get("vin")
    if reported_vin and str(reported_vin).upper() != vin.upper():
        raise ValueError("Dataset VIN mismatch")
    rows = payload.get("Data")
    if not isinstance(rows, list):
        raise ValueError("Unexpected dataset shape")
    lookup = field_map()
    selected = []
    report_times = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        meta = lookup.get(str(row.get("key")), {})
        name = meta.get("name") or row.get("dataFieldName")
        if not isinstance(name, str):
            continue
        if meta.get("charge_start"):
            continue
        # The same dotted name also describes charge-start SOC. Only the
        # explicitly mapped current-SOC key is safe for MEB vehicles.
        if name == "battery_state_report.soc" and not meta:
            continue
        if name in ("car_captured_time", "car_captured_utc_timestamp"):
            if dt := timestamp(row.get("value")):
                report_times.append(dt)
        selected.append((name, row))
    report_time = max(report_times, default=None)
    groups: dict[str, list[Reading]] = {}
    ranges: list[tuple[str, Reading]] = []
    units: dict[str, list[Reading]] = {}
    for name, row in selected:
        value = row.get("value")
        own_ts = timestamp(row.get("timestampUtc"))
        source = "field_timestamp" if own_ts else "report_timestamp" if report_time else "unknown"
        dt = own_ts or report_time
        reading = lambda v: Reading(v, dt, source)
        if name in ("battery_state_report.soc", "state_of_charge"):
            groups.setdefault("soc", []).append(reading(number(value, 0, 100)))
        elif name in ("charging_state_report.current_charge_state", "charging_state"):
            state = str(value).strip().lower().replace(" ", "").replace("-", "_")
            active = {"charging", "conservationcharging", "charge_state_charging_hv_battery", "charge_state_conservation_charging"}
            inactive = {"off", "completed", "error", "charge_state_not_ready_for_charging", "charge_state_ready_for_charging", "charge_state_charge_purpose_reached", "charge_state_discharging"}
            normalized = True if state in active else False if state in inactive else None
            groups.setdefault("charging", []).append(reading(normalized))
        elif name == "plug_connection_state" or name.endswith(".plug_connection_state"):
            state = str(value).strip().lower().replace(" ", "")
            normalized = True if state in ("connected", "plug_connection_state_connected") else False if state in ("disconnected", "plug_connection_state_disconnected") else None
            groups.setdefault("plugged", []).append(reading(normalized))
        elif name.startswith("battery_state_report.cruising_ranges.") and name.endswith((".range", ".unit")):
            # Preserve a concrete index supplied by this dataset; a wildcard
            # dictionary entry alone cannot establish which unit belongs to a range.
            actual = str(row.get("dataFieldName") or "")
            if not re.fullmatch(r"battery_state_report\.cruising_ranges\.\[\d+\]\.(range|unit)", actual):
                continue
            prefix = actual.rsplit(".", 1)[0]
            if actual.endswith(".range"):
                ranges.append((prefix, reading(number(value, 0, 3000))))
            else:
                units.setdefault(prefix, []).append(reading(str(value).upper()))
    for prefix, r in ranges:
        unit = resolve(units.get(prefix, []))
        if r.value is None or unit is None or unit.ambiguous or unit.value is None or r.measured_at != unit.measured_at:
            continue
        factor = 1 if unit.value in ("KM", "RANGE_UNIT_KM", "KILOMETERS") else 1.609344 if unit.value in ("MI", "MILES", "RANGE_UNIT_MILES", "RANGE_UNIT_MI") else None
        if factor:
            groups.setdefault("range_km", []).append(Reading(round(r.value * factor, 1), r.measured_at, r.source))
    return {key: result for key, candidates in groups.items() if (result := resolve(candidates)) is not None}


def merge_readings(old: dict[str, Reading], new: dict[str, Reading]) -> dict[str, Reading]:
    """Do not regress a known vehicle timestamp or silently resolve a conflict."""
    result = dict(old)
    for key, candidate in new.items():
        prev = result.get(key)
        if prev and prev.measured_at and (not candidate.measured_at or candidate.measured_at < prev.measured_at):
            continue
        if prev and prev.measured_at == candidate.measured_at and prev.source == candidate.source and prev.value != candidate.value and candidate.measured_at is not None:
            candidate = Reading(None, candidate.measured_at, candidate.source, True)
        result[key] = candidate
    return result
