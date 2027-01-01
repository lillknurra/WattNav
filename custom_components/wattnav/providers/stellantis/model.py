"""Normalize explicitly assigned HA states, not undocumented vendor endpoints."""
from dataclasses import replace
from datetime import datetime, timezone

from ..volkswagen.model import Reading, Snapshot, number, SOC_MAX_AGE

PROVIDER = "stellantis"
SOURCE_PLATFORM = "stellantis_vehicles"
SOURCE_DOMAINS = {"soc": "sensor", "range_km": "sensor",
                  "charging": "binary_sensor", "plugged": "binary_sensor"}


def validate_sources(sources, lookup, device_id=None):
    """Require one upstream device; reject self references and wrong domains."""
    if not sources.get("soc") or set(sources) - SOURCE_DOMAINS.keys():
        raise ValueError("Missing or unsupported source")
    if any(not isinstance(value, str) for value in sources.values()):
        raise ValueError("Invalid source identifier")
    if len(set(sources.values())) != len(sources):
        raise ValueError("Duplicate source")
    for key, entity_id in sources.items():
        if not isinstance(entity_id, str) or not entity_id.startswith(SOURCE_DOMAINS[key] + "."):
            raise ValueError("Invalid source domain")
        record = lookup(entity_id)
        if (record is None or record.platform != SOURCE_PLATFORM or
                not record.device_id or (device_id is not None and record.device_id != device_id)):
            raise ValueError("Sources must belong to the same Stellantis vehicle")
        device_id = record.device_id
    return device_id


def normalize_state(key, state, now):
    if state is None:
        return None
    observed = state.last_updated
    if not isinstance(observed, datetime) or observed.tzinfo is None:
        return None
    elapsed = now - observed
    # HA's last_updated is observation time only; reject future or old
    # volatile observations, never promote them to a vehicle measurement time.
    if elapsed.total_seconds() < -120 or (key != "soc" and elapsed > SOC_MAX_AGE):
        return None
    if key == "soc":
        value = number(state.state, 0, 100) if state.attributes.get("unit_of_measurement") == "%" else None
    elif key == "range_km":
        unit = state.attributes.get("unit_of_measurement")
        raw = number(state.state, 0, 3000)
        value = raw if unit == "km" else round(raw * 1.609344, 1) if unit == "mi" and raw is not None else None
        if value is not None and value > 3000:
            value = None
    elif key in ("charging", "plugged"):
        value = {"on": True, "off": False}.get(state.state)
    else:
        return None
    if value is None:
        return None
    return Reading(value, None, "ha_observation", observed_at=observed)


def retain_last_known_soc(previous, current):
    """Keep the last valid SOC through transient source loss in this runtime."""
    if previous is None or "soc" in current.readings:
        return current
    reading = previous.readings.get("soc")
    if reading is None or reading.value is None or reading.ambiguous:
        return current
    return replace(current, readings={**current.readings, "soc": reading})


def read_snapshot(sources, lookup, get_state, device_id, now=None):
    """No service calls, explicit updates, credentials or controls."""
    now = now or datetime.now(timezone.utc)
    readings = {}
    for key, entity_id in sources.items():
        # Revalidate provenance on every read so a renamed/reused entity ID
        # cannot silently bind a different car or WattNav's own sensors.
        record = lookup(entity_id)
        if (key not in SOURCE_DOMAINS or not entity_id.startswith(SOURCE_DOMAINS[key] + ".")
                or record is None or record.platform != SOURCE_PLATFORM or
                record.device_id != device_id):
            continue
        if reading := normalize_state(key, get_state(entity_id), now):
            readings[key] = reading
    times = [r.observed_at for r in readings.values() if r.observed_at is not None]
    return Snapshot("data_received" if readings else "waiting_for_data",
                    readings=readings, dataset_time=max(times, default=None), checked_at=now)
