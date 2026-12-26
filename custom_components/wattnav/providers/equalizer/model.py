"""Read Equalizer HA observations, without estimating safe available current."""
from dataclasses import dataclass
from datetime import datetime, timezone

from ..easee.model import Observation
from ..volkswagen.model import number

SOURCE_PLATFORM = "easee"
SOURCE_KEYS = {
    "import_kw": ("sensor", "import_power"),
    "export_kw": ("sensor", "export_power"),
    "current": ("sensor", "current"),
    "voltage": ("sensor", "voltage"),
    "max_current_a": ("sensor", "max_continuous_limit"),
    "online": ("binary_sensor", "online"),
}
REQUIRED = {"import_kw", "export_kw"}
PHASES = ("l1", "l2", "l3")


def is_equalizer(device):
    return device is not None and device.manufacturer == "Easee" and device.model == "Equalizer"


def valid_record(key, entity_id, record, device_id=None):
    if key not in SOURCE_KEYS or not isinstance(entity_id, str) or record is None:
        return False
    domain, translation_key = SOURCE_KEYS[key]
    return (entity_id.startswith(domain + ".") and record.platform == SOURCE_PLATFORM
            and getattr(record, "translation_key", None) == translation_key and bool(record.device_id)
            and (device_id is None or record.device_id == device_id))


def validate_sources(sources, lookup, device_lookup):
    if not REQUIRED <= sources.keys() or set(sources) - SOURCE_KEYS.keys():
        raise ValueError("Missing or unsupported source")
    device_id = None
    for key, entity_id in sources.items():
        if not isinstance(entity_id, str) or not valid_record(key, entity_id, lookup(entity_id), device_id):
            raise ValueError("Select matching Equalizer sources")
        device_id = lookup(entity_id).device_id
    if not is_equalizer(device_lookup(device_id)):
        raise ValueError("Select an Easee Equalizer, not a charger")
    return device_id


def output_keys(sources):
    keys = set(sources) - {"current", "voltage", "online"}
    for kind in ("current", "voltage"):
        if kind in sources:
            keys.update(f"{kind}_{phase}" for phase in PHASES)
    return keys


def normalize(key, state, now):
    if state is None:
        return {}
    observed = getattr(state, "last_reported", None) or state.last_updated
    if not isinstance(observed, datetime) or observed.tzinfo is None:
        return {}
    if not Observation(None, observed).current(now) or state.state in {"unknown", "unavailable"}:
        return {}
    attrs = state.attributes
    unit = attrs.get("unit_of_measurement")
    values = {}
    if key == "online":
        values[key] = {"on": True, "off": False}.get(state.state)
    elif key in ("import_kw", "export_kw"):
        factor = {"W": .001, "kW": 1}.get(unit)
        raw = number(state.state, 0, 1000000)
        values[key] = number(raw * factor, 0, 1000) if raw is not None and factor is not None else None
    elif key == "max_current_a" and unit == "A":
        values[key] = number(state.state, 0, 1000)
    elif key in ("current", "voltage"):
        expected_unit = "A" if key == "current" else "V"
        if unit != expected_unit or number(state.state, -1000, 1000) is None:
            return {}
        # The source scalar is the maximum of phases (voltage also includes
        # line-to-line). Read only explicit upstream phase attributes.
        for phase in PHASES:
            attr = ("state_current" if key == "current" else "state_voltageN") + phase.upper()
            values[f"{key}_{phase}"] = number(attrs.get(attr), -1000 if key == "current" else 1, 1000)
    return {k: Observation(v, observed) for k, v in values.items() if v is not None}


@dataclass(frozen=True)
class EqualizerSnapshot:
    readings: dict
    checked_at: datetime
    online_required: bool

    def value(self, key, now=None):
        now = now or datetime.now(timezone.utc)
        reading = self.readings.get(key)
        return reading.value if reading and reading.current(now) else None

    def quality(self, now=None):
        now = now or datetime.now(timezone.utc)
        if self.value("online", now) is False:
            return "offline"
        if self.online_required and self.value("online", now) is not True:
            return "unavailable"
        return "observed" if all(self.value(k, now) is not None for k in REQUIRED) else "unavailable"

    def signal(self, key, now=None):
        now = now or datetime.now(timezone.utc)
        if self.online_required and self.value("online", now) is not True:
            return None
        return self.value(key, now)


def read_snapshot(sources, lookup, get_state, device_lookup, device_id, now=None):
    now = now or datetime.now(timezone.utc)
    readings = {}
    if is_equalizer(device_lookup(device_id)):
        for key, entity_id in sources.items():
            if valid_record(key, entity_id, lookup(entity_id), device_id):
                readings.update(normalize(key, get_state(entity_id), now))
    return EqualizerSnapshot(readings, now, "online" in sources)
