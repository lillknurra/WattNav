"""Read-only Easee HA inputs; no physical identity inferred from a charger."""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from ..volkswagen.model import number

SOURCE_PLATFORM = "easee"
SOURCE_KEYS = {
    "status": ("sensor", "easee_status"),
    "power_kw": ("sensor", "power"),
    "session_kwh": ("sensor", "session_energy"),
    "pilot": ("sensor", "pilot_mode"),
    "online": ("binary_sensor", "online"),
    "equalizer_limit_a": ("sensor", "equalizer_limit"),
}
REQUIRED = {"status", "power_kw"}
MAX_OBSERVATION_AGE = timedelta(minutes=10)
# Upstream Easee status values; transitional/fault states do not prove a plug.
CONNECTED = {"awaiting_start", "charging", "ready_to_charge", "completed",
             "awaiting_load_balancing", "awaiting_scheduled_start",
             "awaiting_smart_start", "paused_due_to_equalizer",
             "awaiting_authentication", "awaiting_authorization"}
STATUS_VALUES = CONNECTED | {"disconnected", "error", "offline", "authenticating",
    "de_authorizing", "erratic_ev", "error_dead_powerboard", "error_overcurrent",
    "error_pen_fault", "error_temperature_too_high", "searching_for_master",
    "start_charging", "stop_charging"}
WAITING_STATUSES = {
    "awaiting_start", "awaiting_load_balancing", "awaiting_scheduled_start",
    "awaiting_smart_start", "awaiting_authentication", "awaiting_authorization",
}
ASSIGNMENT_NONE = "unassigned"
ASSIGNMENT_GUEST = "guest"


def valid_record(key, entity_id, record, device_id=None):
    if key not in SOURCE_KEYS or not isinstance(entity_id, str) or record is None:
        return False
    domain, translation_key = SOURCE_KEYS[key]
    return (entity_id.startswith(domain + ".") and record.platform == SOURCE_PLATFORM
            and getattr(record, "translation_key", None) == translation_key and bool(record.device_id)
            and (device_id is None or record.device_id == device_id))


def validate_sources(sources, lookup):
    if not REQUIRED <= sources.keys() or set(sources) - SOURCE_KEYS.keys():
        raise ValueError("Missing or unsupported source")
    device_id = None
    for key, entity_id in sources.items():
        if not isinstance(entity_id, str):
            raise ValueError("Invalid source")
        record = lookup(entity_id)
        if not valid_record(key, entity_id, record, device_id):
            raise ValueError("Select matching Easee sensors from one charger")
        device_id = record.device_id
    return device_id


@dataclass(frozen=True)
class Observation:
    value: object
    observed_at: datetime
    changed_at: datetime | None = None

    def current(self, now):
        return timedelta(0) <= now - self.observed_at <= MAX_OBSERVATION_AGE

    def expired(self, now):
        return now - self.observed_at > MAX_OBSERVATION_AGE


def normalize(key, state, now):
    if state is None:
        return None
    # last_reported includes repeated HA state reports; it is not device time.
    observed = getattr(state, "last_reported", None) or state.last_updated
    if not isinstance(observed, datetime) or observed.tzinfo is None:
        return None
    raw = state.state
    if key == "status":
        value = raw if raw in STATUS_VALUES else None
    elif key == "pilot":
        value = raw if raw in {"a", "b", "c", "d", "f"} else None
    elif key == "online":
        value = {"on": True, "off": False}.get(raw)
    elif key == "equalizer_limit_a":
        value = number(raw, 0, 1000) if state.attributes.get("unit_of_measurement") == "A" else None
    else:
        units = {"W": .001, "kW": 1} if key == "power_kw" else {"Wh": .001, "kWh": 1}
        factor = units.get(state.attributes.get("unit_of_measurement"))
        raw_number = number(raw, 0, 1000000)
        value = raw_number * factor if raw_number is not None and factor is not None else None
        if value is not None and value > (100 if key == "power_kw" else 1000):
            value = None
    if value is None:
        return None
    # Keep a valid last observation after it ages out so planning can
    # distinguish a temporary age gap from a missing/invalid source. Consumers
    # still have to call current() before using it as live evidence.
    changed_at = getattr(state, "last_updated", None)
    result = Observation(value, observed, changed_at)
    return result if result.current(now) or result.expired(now) else None


@dataclass(frozen=True)
class ChargerSnapshot:
    readings: dict
    checked_at: datetime
    online_required: bool
    pilot_required: bool
    status_source_state: str | None = None
    source_states: dict | None = None

    def source_reason_for(self, key, now=None):
        now = now or datetime.now(timezone.utc)
        state = (self.source_states or {}).get(key)
        if state is None or state == "source_missing":
            return "source_missing"
        if state == "source_mismatch":
            return "source_mismatch"
        if state in {"invalid_timestamp", "invalid_value_or_unit"}:
            return state
        if state in {"unknown", "unavailable"}:
            return "source_unavailable" if key in self.readings else state
        if key not in self.readings:
            return "invalid_timestamp" if state == "invalid_timestamp" else "invalid_value_or_unit"
        if state in {"observed", "stale"}:
            return "stale" if self.readings[key].expired(now) else "observed"
        return "invalid_value_or_unit"

    def value(self, key, now=None):
        now = now or datetime.now(timezone.utc)
        reading = self.readings.get(key)
        if self.source_states is not None and self.source_reason_for(key, now) != "observed":
            return None
        return reading.value if reading and reading.current(now) else None

    def latest_value(self, key, now=None):
        """Return the latest valid observation for local simulation only.

        This intentionally ignores age. Callers must not use it as evidence of
        current physical state; the observation timestamp remains attached.
        """
        now = now or datetime.now(timezone.utc)
        reading = self.readings.get(key)
        if (self.source_states is not None
                and self.source_reason_for(key, now) not in {"observed", "stale"}):
            return None
        return reading.value if reading and reading.observed_at <= now else None

    def last_known_connection(self, now=None):
        """Return a historical connection assessment without calling it live."""
        now = now or datetime.now(timezone.utc)
        status = self.latest_value("status", now)
        pilot = self.latest_value("pilot", now) if self.pilot_required else None
        if status == "disconnected":
            if not self.pilot_required:
                return "disconnected"
            return "disconnected" if pilot == "a" else "unknown"
        if status not in CONNECTED:
            return "unknown"
        if not self.pilot_required:
            return "connected"
        physical = {"a": False, "b": True, "c": True, "d": True}.get(pilot)
        return "connected" if physical is True else "unknown"

    def last_known_connection_observed_at(self):
        readings = [self.readings.get("status")]
        if self.pilot_required:
            readings.append(self.readings.get("pilot"))
        if any(reading is None for reading in readings):
            return None
        return max(reading.observed_at for reading in readings).isoformat()

    def quality_for(self, key, now=None):
        now = now or datetime.now(timezone.utc)
        reading = self.readings.get(key)
        if reading is None:
            return "missing"
        if (self.source_states is not None
                and self.source_reason_for(key, now) not in {"observed", "stale"}):
            return "unavailable"
        if reading.observed_at > now:
            return "invalid_timestamp"
        return "observed" if reading.current(now) else "stale"

    def confirmed_disconnected(self, now=None):
        """Whether a current Easee field explicitly reports an unplugged car."""
        now = now or datetime.now(timezone.utc)
        status = self.value("status", now)
        pilot = self.value("pilot", now) if self.pilot_required else None
        return status == "disconnected" or (self.pilot_required and pilot == "a")

    def age_only_connection_gap(self, now=None):
        """True only when otherwise-valid prior connected evidence has expired."""
        now = now or datetime.now(timezone.utc)
        keys = {"status", "power_kw"}
        if self.online_required:
            keys.add("online")
        if self.pilot_required:
            keys.add("pilot")
        readings = {key: self.readings.get(key) for key in keys}
        if any(reading is None or reading.value is None
               or reading.observed_at > now for reading in readings.values()):
            return False
        if not any(reading.expired(now) for reading in readings.values()):
            return False
        status = readings["status"].value
        if status not in CONNECTED:
            return False
        if self.online_required and readings["online"].value is not True:
            return False
        if self.pilot_required and readings["pilot"].value not in {"b", "c", "d"}:
            return False
        return True

    def usable(self, now=None):
        now = now or datetime.now(timezone.utc)
        status = self.value("status", now)
        return (status is not None and status != "offline"
                and (not self.online_required or self.value("online", now) is True))

    def quality(self, now=None):
        now = now or datetime.now(timezone.utc)
        if self.value("status", now) == "offline" or self.value("online", now) is False:
            return "offline"
        return "observed" if self.usable(now) else "unavailable"

    def status_quality(self, now=None):
        """Describe status freshness separately from the retained status value."""
        now = now or datetime.now(timezone.utc)
        status = self.readings.get("status")
        if self.online_required and self.value("online", now) is False:
            return "offline"
        if status is not None and self.latest_value("status", now) is None:
            return "unavailable"
        if status is None:
            if self.status_source_state in {
                "unavailable", "source_missing", "source_mismatch", "invalid_timestamp",
                "invalid_value_or_unit",
            }:
                return "unavailable"
            return "missing"
        if status.current(now) and status.value == "offline":
            return "offline"
        if status.current(now):
            return "observed"
        if status.expired(now):
            return "stale"
        return "unavailable"

    def signal(self, key, now=None):
        now = now or datetime.now(timezone.utc)
        if not self.usable(now):
            return None
        status = self.value("status", now)
        pilot = self.value("pilot", now)
        if key == "plugged":
            reported = True if status in CONNECTED else False if status == "disconnected" else None
            if self.pilot_required:
                physical = {"a": False, "b": True, "c": True, "d": True}.get(pilot)
                if physical is None or (reported is not None and physical != reported):
                    return None
                return physical
            return reported
        if key == "charging":
            if status == "charging":
                return True if not self.pilot_required or pilot == "c" else None
            if status in (CONNECTED | {"disconnected"}) - {"charging"}:
                return None if self.pilot_required and (pilot is None or pilot == "c" or self.signal("plugged", now) is None) else False
            return None
        return self.value(key, now)

    def confirmed_connection(self, now=None, *, after=None):
        """Use configured pilot and compatible status, not power, as plug proof.

        For an already-confirmed goal, retained status/pilot values may remain
        valid across an age-only gap. After an observed interruption, both
        values must have changed after that interruption; last_reported alone
        is deliberately insufficient because HA can re-publish cached values.
        """
        now = now or datetime.now(timezone.utc)
        if not self.pilot_required:
            return (self.signal("plugged", now) is True
                    and self.value("status", now) in CONNECTED
                    and self.signal("power_kw", now) is not None)
        if self.online_required and self.value("online", now) is not True:
            return False
        status = self.readings.get("status")
        pilot = self.readings.get("pilot")
        if status is None or pilot is None or status.observed_at > now or pilot.observed_at > now:
            return False
        if status.value not in CONNECTED or pilot.value not in {"b", "c", "d"}:
            return False
        if after is not None:
            if (not isinstance(after, dict)
                    or after.get("status") in (None, status.value)
                    or after.get("pilot") in (None, pilot.value)
                    or status.changed_at is None or pilot.changed_at is None
                    or status.changed_at <= after["at"] or pilot.changed_at <= after["at"]):
                return False
        return True


def connection_diagnosis(snapshot, now=None):
    """Summarize current connection evidence without treating history as live.

    The result is safe to expose in the local Diagnostics view. It contains
    source keys and HA observation times, but no raw telemetry values beyond
    the normalized charger status.
    """
    now = now or datetime.now(timezone.utc)
    if snapshot is None:
        return {"state": "unknown", "reason": "snapshot_missing",
                "charger_status": None, "source_reasons": {},
                "source_observed_at": {}}

    keys = ["status"]
    if snapshot.pilot_required:
        keys.append("pilot")
    if snapshot.online_required:
        keys.append("online")
    reasons = {key: snapshot.source_reason_for(key, now) for key in keys}
    observed_at = {
        key: snapshot.readings[key].observed_at.isoformat()
        for key in keys if key in snapshot.readings
    }
    status = snapshot.value("status", now)
    pilot = snapshot.value("pilot", now) if snapshot.pilot_required else None
    if status == "disconnected" or (snapshot.pilot_required and pilot == "a"):
        return {"state": "disconnected", "reason": "explicit_disconnect",
                "charger_status": status, "source_reasons": reasons,
                "source_observed_at": observed_at}

    # A current offline signal is newer evidence about the source's availability
    # and must not be hidden by old status/pilot data that otherwise forms a
    # retained display candidate.
    if status == "offline" or (snapshot.online_required and snapshot.value("online", now) is False):
        return {"state": "unknown", "reason": "charger_offline",
                "charger_status": status, "source_reasons": reasons,
                "source_observed_at": observed_at}

    precedence = (
        "source_mismatch", "source_missing", "source_unavailable",
        "unknown", "unavailable", "invalid_timestamp", "invalid_value_or_unit", "stale",
    )
    reason = next((candidate for candidate in precedence
                   if candidate in reasons.values()), None)
    if reason is not None:
        if reason in {"unknown", "unavailable"}:
            reason = "source_unavailable"
        return {"state": "unknown", "reason": reason,
                "charger_status": status, "source_reasons": reasons,
                "source_observed_at": observed_at}

    if connection_assessment(snapshot, now, allow_status_only=True) == "connected":
        state = "connected"
        reason = "charger_waiting" if status in WAITING_STATUSES else "connection_confirmed"
    else:
        state, reason = "unknown", "insufficient_connection_evidence"
    return {"state": state, "reason": reason, "charger_status": status,
            "source_reasons": reasons, "source_observed_at": observed_at}


def retain_last_known_connection(previous, current, *, candidate=None):
    """Retain only a previously confirmed connection classification in memory.

    This is presentation history, not live evidence. It is scoped to the exact
    configured source entities and is intentionally not restored after restart.
    """
    source_entities = dict(current.get("source_entities", {}))
    reasons = current.get("source_reasons", {})
    confirmed = (
        current.get("state") == "disconnected"
        and current.get("reason") == "explicit_disconnect"
    ) or (
        current.get("state") == "connected"
        and reasons and all(reason == "observed" for reason in reasons.values())
    )
    if confirmed:
        return {
            "state": current["state"],
            "observed_at": current.get("source_observed_at", {}),
            "source_entities": source_entities,
        }

    # A coordinator can start after a valid status/pilot report has already
    # aged out. Retain the coherent last-known classification for display from
    # that initial snapshot too; age alone must not erase a known connection.
    # This is presentation history, not fresh evidence for physical control.
    if (previous is None and current.get("reason") == "stale"
            and candidate in {"connected", "disconnected"}):
        return {
            "state": candidate,
            "observed_at": current.get("source_observed_at", {}),
            "source_entities": source_entities,
        }

    if (previous is not None
            and previous.get("state") in {"connected", "disconnected"}
            and previous.get("source_entities") == source_entities
            and current.get("reason") in {"stale", "source_unavailable"}):
        return previous

    return {"state": "unknown", "observed_at": {}, "source_entities": source_entities}


def connection_transition(previous, current, changed_at):
    """Return one bounded runtime-only record when the diagnosis changes."""
    if previous is not None and all(
        previous.get(key) == current.get(key)
        for key in ("state", "reason", "charger_status", "source_entities", "source_reasons")
    ):
        return None
    source_changed = (previous is not None
                      and previous.get("source_entities", {}) != current.get("source_entities", {}))
    return {
        "from_state": previous.get("state", "not_observed") if previous else "not_observed",
        "to_state": current["state"],
        "reason": current["reason"],
        "source_changed": source_changed,
        "changed_at": changed_at.isoformat(),
        "previous_status": previous.get("charger_status") if previous else None,
        "current_status": current.get("charger_status"),
        "source_entities": dict(current.get("source_entities", {})),
        "source_reasons": dict(current.get("source_reasons", {})),
        "source_observed_at": dict(current.get("source_observed_at", {})),
    }


def connection_assessment(snapshot, now=None, *, charger_id=None, assignment_id=None,
                          assignment_generation=None, continuity=None,
                          observed_disconnected=False, observed_interrupted=False,
                          allow_retained=False, allow_status_only=False):
    """Share a conservative plug assessment without using plan output as input.

    Raw Easee disconnection always wins. A plan's previously accepted
    continuity may fill a gap only when it is explicitly scoped to the same
    charger and exact assignment revision. Planning callers omit continuity;
    only presentation entities may supply it.
    """
    now = now or datetime.now(timezone.utc)
    if observed_disconnected or (snapshot is not None and snapshot.confirmed_disconnected(now)):
        return "disconnected"
    if observed_interrupted:
        return "unknown"
    exact_continuity = (isinstance(continuity, dict)
                        and continuity.get("charger_id") == charger_id
                        and continuity.get("assignment_id") == assignment_id
                        and continuity.get("assignment_generation") == assignment_generation
                        and continuity.get("current_assignment_id") == assignment_id
                        and continuity.get("current_assignment_generation") == assignment_generation)
    if (exact_continuity and continuity.get("status") in {
            "connection_paused", "connection_unconfirmed", "reconfirm_connection"}):
        return "unknown"
    if snapshot is not None:
        status = snapshot.value("status", now)
        if (snapshot.pilot_required and status in CONNECTED
                and snapshot.signal("plugged", now) is True):
            return "connected"
        if (not snapshot.pilot_required and snapshot.signal("plugged", now) is True
                and (allow_status_only or snapshot.signal("power_kw", now) is not None)):
            return "connected"
    if exact_continuity and continuity.get("state") == "connected":
        return "connected"
    if allow_retained and snapshot is not None and snapshot.confirmed_connection(now):
        return "connected"
    return "unknown"


def remember_disconnection(observations, charger_id, snapshot):
    """Keep the newest disconnection actually observed by Easee polling."""
    observed_at = snapshot.checked_at
    if snapshot.confirmed_disconnected(observed_at):
        previous = observations.get(charger_id)
        if previous is None or observed_at > previous:
            observations[charger_id] = observed_at


def remember_connection_interruption(observations, charger_id, snapshot):
    """Latch a real missing/conflicting connection, not a mere age threshold."""
    # This stricter interruption latch is only meaningful with a configured
    # pilot. Online is optional; when configured, confirmed_connection checks it.
    # Pilot-less chargers have no pilot-specific continuity latch; age alone
    # still does not create an interruption.
    if not snapshot.pilot_required:
        return
    observed_at = snapshot.checked_at
    # Explicit, current unplug evidence is a hard barrier. Historical values
    # can inform simulation, but polling an old negative value must not create
    # a new interruption at the current poll time.
    if snapshot.confirmed_disconnected(observed_at):
        status_reading = snapshot.readings.get("status")
        pilot_reading = snapshot.readings.get("pilot")
        previous = observations.get(charger_id)
        if previous is None or observed_at > previous["at"]:
            observations[charger_id] = {
                "at": observed_at,
                "status": status_reading.value if status_reading is not None else None,
                "pilot": pilot_reading.value if pilot_reading is not None else None,
            }
        return
    status = snapshot.value("status", observed_at)
    pilot = snapshot.value("pilot", observed_at)
    online = snapshot.value("online", observed_at) if snapshot.online_required else True
    if status in CONNECTED and pilot in {"b", "c", "d"} and online is True:
        return
    current_conflict = ((status is not None and status not in CONNECTED)
                        or (pilot is not None and pilot not in {"b", "c", "d"})
                        or online is False)
    if not current_conflict:
        keys = {"status", "pilot"}
        if snapshot.online_required:
            keys.add("online")
        if any((reading := snapshot.readings.get(key)) is not None
               and reading.expired(observed_at) for key in keys):
            return
    status_reading = snapshot.readings.get("status")
    pilot_reading = snapshot.readings.get("pilot")
    previous = observations.get(charger_id)
    if previous is None or observed_at > previous["at"]:
        observations[charger_id] = {
            "at": observed_at,
            "status": status_reading.value if status_reading is not None else None,
            "pilot": pilot_reading.value if pilot_reading is not None else None,
        }


def read_snapshot(sources, lookup, get_state, device_id, now=None):
    now = now or datetime.now(timezone.utc)
    readings = {}
    source_states = {}
    status_source_state = None
    for key, entity_id in sources.items():
        source_states[key] = "source_missing"
        record = lookup(entity_id)
        if not valid_record(key, entity_id, record, device_id):
            source_states[key] = "source_mismatch" if record is not None else "source_missing"
            if key == "status":
                status_source_state = source_states[key]
            continue
        state = get_state(entity_id)
        source_states[key] = "source_missing" if state is None else state.state
        if key == "status":
            status_source_state = source_states[key]
        observed = ((getattr(state, "last_reported", None) or state.last_updated)
                    if state is not None else None)
        if (state is not None and (not isinstance(observed, datetime)
                                   or observed.tzinfo is None or observed > now)):
            source_states[key] = "invalid_timestamp"
            if key == "status":
                status_source_state = source_states[key]
        reading = normalize(key, state, now)
        if reading is not None:
            readings[key] = reading
            source_states[key] = "stale" if reading.expired(now) else "observed"
        elif (state is not None
              and source_states[key] not in {"unknown", "unavailable", "invalid_timestamp"}):
            source_states[key] = "invalid_value_or_unit"
        if key == "status":
            status_source_state = source_states[key]
    return ChargerSnapshot(readings, now, "online" in sources, "pilot" in sources,
                           status_source_state, source_states)


def retain_last_known(previous, current):
    """Keep valid prior observations when HA temporarily loses a source state.

    The cache is owned by the coordinator and is intentionally not persisted.
    Values retain their original timestamps and therefore remain stale in UI.
    """
    if previous is None:
        return current
    readings = dict(current.readings)
    for key, reading in previous.readings.items():
        if key not in readings and reading.value is not None:
            readings[key] = reading
    if readings == current.readings:
        return current
    return ChargerSnapshot(readings, current.checked_at, current.online_required,
                           current.pilot_required, current.status_source_state,
                           current.source_states)


def vehicle_entries(entries):
    """Known vehicles only; no dependency on vehicle runtime/authentication."""
    return {entry.entry_id: entry for entry in entries
            if entry.data.get("provider", "volkswagen") in {"volkswagen", "stellantis"}
            and not getattr(entry, "disabled_by", None)}


def assignment_state(entries, charger, selection=None, assignments=None):
    """Detect missing and conflicting assignments even after config changes."""
    selection = charger.options.get("assignment", ASSIGNMENT_NONE) if selection is None else selection
    if selection in {ASSIGNMENT_NONE, ASSIGNMENT_GUEST}:
        return selection, None
    vehicle = vehicle_entries(entries).get(selection)
    if vehicle is None:
        return "missing_vehicle", None
    if assignments is not None:
        conflict = any(key != charger.entry_id and getattr(value, "vehicle_id", value) == selection
                       for key, value in assignments.items())
    else:
        conflict = any(entry.entry_id != charger.entry_id and entry.data.get("provider") == "easee"
                       and entry.options.get("assignment") == selection for entry in entries)
    if conflict:
        return "conflict", None
    return "known", vehicle.title
