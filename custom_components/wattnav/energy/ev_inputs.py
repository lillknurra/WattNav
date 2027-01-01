"""Conservative, read-only adapters for EV planning scenarios."""
from datetime import datetime, time, timedelta, timezone
from math import fsum
import re
from zoneinfo import ZoneInfo
from .model import PriceInterval, PriceSnapshot, finite, utc, QUARTER
from .validation import PriceHorizon, select_price_horizon
from .ev_planner import EVJob
from ..providers.easee.model import assignment_state, CONNECTED
from ..providers.volkswagen.model import SOC_MAX_AGE

UTC = timezone.utc
CONFIRM_AGE = timedelta(minutes=45)
MEASURED_SESSION_AGE = timedelta(hours=48)
MAX_GOALS = 12


class ChargeLimitError(ValueError):
    """Requested target exceeds a reported vehicle charge limit."""

    reason = "invalid_target"


class GoalValidationError(ValueError):
    """A goal confirmation rejection with a stable, non-sensitive reason."""

    def __init__(self, reason):
        self.reason = reason
        super().__init__(reason)


def bounded(value, lo, hi):
    if isinstance(value, bool):
        raise ValueError("Invalid number")
    number = finite(float(value))
    if not lo <= number <= hi:
        raise ValueError("Number outside bounds")
    return number


def iso_time(value):
    if not isinstance(value, str) or len(value) > 40:
        raise ValueError("Invalid timestamp")
    return utc(datetime.fromisoformat(value.replace("Z", "+00:00")))


def local_departure(value, market_zone):
    """Convert HA datetime selector output, rejecting ambiguous/nonexistent DST times."""
    if not isinstance(value, str) or not 11 <= len(value) <= 40:
        raise ValueError("Invalid departure")
    local = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if local.tzinfo is not None:
        return utc(local)
    zone = ZoneInfo(market_zone)
    candidates = {utc(local.replace(tzinfo=zone, fold=fold)) for fold in (0, 1)}
    valid = [candidate for candidate in candidates
             if candidate.astimezone(zone).replace(tzinfo=None) == local]
    if len(valid) != 1:
        raise ValueError("Ambiguous or nonexistent local departure")
    return valid[0]


def local_time_deadline(value, market_zone, now):
    """Resolve HH:MM to the next upcoming local instant within 24 hours.

    A time earlier than or equal to the current local clock time means the
    following local date. Ambiguous and nonexistent wall times are rejected
    rather than guessing a daylight-saving fold or gap adjustment.
    """
    if not isinstance(value, str) or not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", value):
        raise ValueError("Invalid local time")
    now = utc(now)
    zone = ZoneInfo(market_zone)
    local_now = now.astimezone(zone)
    selected_time = time.fromisoformat(value)
    date = local_now.date()
    if selected_time <= local_now.timetz().replace(tzinfo=None):
        date += timedelta(days=1)
    local_value = datetime.combine(date, selected_time).isoformat(sep=" ")
    deadline = local_departure(local_value, market_zone)
    if not now < deadline <= now + timedelta(hours=24):
        raise ValueError("Local time is outside the next 24 hours")
    return deadline


def vehicle_profile(data, market_zone):
    """Validate and return only durable, vehicle-scoped planning preferences.

    Confirmation timestamps, manual SOC and guest-session needs intentionally
    have no representation in this profile contract.
    """
    strategy = data.get("strategy", "economic")
    if strategy not in {"economic", "finish_by", "asap"}:
        raise ValueError("Invalid charging strategy")
    profile = {
        "target_pct": bounded(data.get("target_pct"), 0, 100),
        "capacity_kwh": bounded(data.get("capacity_kwh"), 1, 250),
        "max_kw": bounded(data.get("max_kw"), .1, 100),
        "efficiency_pct": bounded(data.get("efficiency_pct"), 50, 100),
        "strategy": strategy,
    }
    departure = data.get("departure")
    if strategy == "finish_by":
        if not departure:
            raise ValueError("Finish-by profile needs a deadline")
        if isinstance(departure, datetime):
            instant = utc(departure)
        elif isinstance(departure, str):
            parsed = datetime.fromisoformat(departure.replace("Z", "+00:00"))
            instant = (local_departure(departure, market_zone)
                       if parsed.tzinfo is None else utc(parsed))
        else:
            raise ValueError("Invalid departure")
        profile["departure_clock"] = instant.astimezone(ZoneInfo(market_zone)).strftime("%H:%M:%S")
    return profile


def next_quarter(now):
    now = utc(now)
    floor = now.replace(minute=now.minute // 15 * 15, second=0, microsecond=0)
    return floor if floor == now else floor + QUARTER


def validate_settings(data, market_zone):
    source = data["price_source"]
    if not isinstance(data["price_area"], str):
        raise ValueError("Invalid price area")
    area = data["price_area"].strip().upper()
    if not isinstance(source, str) or not source or not 1 <= len(area) <= 16:
        raise ValueError("Invalid price source")
    if data["price_format"] not in {"explicit", "raw_spot", "nordpool"}:
        raise ValueError("Invalid price format")
    if data["price_format"] != "nordpool" and not source.startswith("sensor."):
        raise ValueError("Invalid price sensor")
    ZoneInfo(market_zone)
    horizon_hours = bounded(data["horizon_hours"], 24, 48)
    if horizon_hours not in (24, 48):
        raise ValueError("Invalid horizon")
    return {"price_source": source, "price_area": area, "market_zone": market_zone,
            "price_format": data["price_format"], "site_kw": bounded(data["site_kw"], .1, 100),
            "horizon_hours": int(horizon_hours)}


def price_horizon(state, settings, now):
    """Use one observed HA revision; never invent future/absent intervals."""
    now = utc(now)
    start = next_quarter(now)
    end = start + timedelta(hours=settings["horizon_hours"])
    snapshots = []
    if state is not None and state.state not in {"unknown", "unavailable"}:
        seen = utc(getattr(state, "last_reported", None) or state.last_updated)
        # A cached HA state can contain valid quarter intervals even when the
        # sensor itself has not changed recently. Interval timestamps, not HA
        # state age, determine whether a price can enter this horizon.
        if seen <= now:
            attributes = state.attributes
            zone = ZoneInfo(settings["market_zone"])
            explicit = settings["price_format"] == "explicit"
            if explicit:
                rows = attributes.get("wattnav_prices", [])
                unit = attributes.get("wattnav_price_unit")
            else:
                today, tomorrow = attributes.get("raw_today", []), attributes.get("raw_tomorrow", [])
                if not isinstance(today, (tuple, list)) or not isinstance(tomorrow, (tuple, list)):
                    raise ValueError("Invalid price rows")
                rows = list(today) + list(tomorrow)
                unit = attributes.get("unit_of_measurement")
            if not isinstance(rows, (list, tuple)) or len(rows) > 300:
                raise ValueError("Invalid price rows")
            factor = {"SEK/kWh": 1, "öre/kWh": .01}.get(unit)
            if rows and (factor is None or explicit and unit != "SEK/kWh"):
                raise ValueError("Invalid price unit")
            days = {}
            for row in rows:
                if not isinstance(row, dict):
                    raise ValueError("Invalid price row")
                a = iso_time(row["start"]) if isinstance(row["start"], str) else utc(row["start"])
                b = iso_time(row["end"]) if isinstance(row["end"], str) else utc(row["end"])
                # Only true quarter-hour records. No hourly interpolation.
                spot = bounded(row["spot_sek_kwh"] if explicit else row["value"], -10000, 10000) * factor
                buy = row.get("buy_sek_kwh") if explicit else None
                if buy is not None:
                    buy = bounded(buy, -10000, 10000)
                interval = PriceInterval(a, b, spot, buy)
                days.setdefault(a.astimezone(zone).date(), []).append(interval)
            snapshots = [PriceSnapshot(day, settings["market_zone"], settings["price_area"],
                                       "ha_price_sensor", seen, tuple(items)) for day, items in days.items()]
    return select_price_horizon(snapshots, start=start, end=end, as_of=now,
                                area=settings["price_area"], market_zone=settings["market_zone"],
                                source="ha_price_sensor")


def runtime_snapshot(entry):
    coordinator = getattr(entry, "runtime_data", None)
    if getattr(entry, "disabled_by", None):
        return None
    return getattr(coordinator, "data", None)


def charger_entries(entries):
    return {entry.entry_id: entry for entry in entries if entry.data.get("provider") == "easee"
            and not getattr(entry, "disabled_by", None)}


def connected(charger, now):
    """Whether known inputs can support a local simulation, not live proof."""
    snapshot = runtime_snapshot(charger)
    if snapshot is None:
        return False
    if snapshot.confirmed_disconnected(now):
        return False
    # A current conflicting value remains a barrier. A stale value cannot
    # prove the charger is disconnected/offline, so it must not suppress a
    # clearly labeled historical-input simulation.
    status = snapshot.value("status", now)
    pilot = snapshot.value("pilot", now) if snapshot.pilot_required else None
    online = snapshot.value("online", now) if snapshot.online_required else True
    if status is not None and status not in CONNECTED:
        return False
    if pilot is not None and pilot not in {"b", "c", "d"}:
        return False
    if online is False:
        return False
    required = {"status"}
    if snapshot.pilot_required:
        required.add("pilot")
    if snapshot.online_required:
        required.add("online")
    if not snapshot.pilot_required:
        required.add("power_kw")
    return all(snapshot.latest_value(key, now) is not None for key in required)


def goal_connection_reason(charger, now):
    """Reject current disconnect evidence, but do not gate on stale values."""
    snapshot = runtime_snapshot(charger)
    if snapshot is None:
        return "connection_unknown"
    if snapshot.confirmed_disconnected(now):
        return "vehicle_not_connected"
    status = snapshot.value("status", now)
    pilot = snapshot.value("pilot", now) if snapshot.pilot_required else None
    online = snapshot.value("online", now) if snapshot.online_required else True
    if status is not None and status not in CONNECTED:
        return "connection_unknown"
    if pilot is not None and pilot not in {"b", "c", "d"}:
        return "connection_unknown"
    if online is False:
        return "connection_unknown"
    required = {"status"}
    if snapshot.pilot_required:
        required.add("pilot")
    if snapshot.online_required:
        required.add("online")
    if not snapshot.pilot_required:
        required.add("power_kw")
    if not all(snapshot.latest_value(key, now) is not None for key in required):
        return "source_unavailable"
    return None


def vehicle_limit(vehicle, now):
    snapshot = runtime_snapshot(vehicle)
    reading = snapshot.readings.get("target_soc") if snapshot else None
    if reading and not reading.ambiguous and reading.value is not None:
        try:
            return bounded(reading.value, 0, 100)
        except (ValueError, TypeError):
            return None
    return None


def select_reported_soc(vehicle, now):
    """Select a valid last-reported SOC without promoting it to fresh data.

    Measurement time is preferred when present. Otherwise use the provider's
    report/HA observation time, never the current coordinator check time.
    """
    snapshot = runtime_snapshot(vehicle)
    reading = snapshot.readings.get("soc") if snapshot else None
    if reading is None or reading.value is None or reading.ambiguous:
        return None
    # The shared provider quality helper tolerates small future skew for
    # non-planning observations. A future SOC measurement cannot drive a plan.
    if reading.measured_at is not None and reading.measured_at > now:
        return None
    try:
        value = bounded(reading.value, 0, 100)
    except (ValueError, TypeError, OverflowError):
        return None
    quality = reading.quality(now)
    if quality in {"ambiguous", "invalid_timestamp", "missing"}:
        return None
    reported_at = (getattr(reading, "reported_at", None)
                   or reading.observed_at
                   or (snapshot.dataset_time if reading.source != "last_known" else None))
    anchor = reading.measured_at or reported_at
    # Age does not disqualify an observed SOC from a clearly labeled local
    # simulation. A future timestamp is still invalid evidence.
    if anchor is not None and now - anchor < timedelta(minutes=-2):
        return None
    if anchor is not None and now - anchor > SOC_MAX_AGE:
        quality = "stale"
    return {"value": value, "quality": quality, "reading": reading,
            "reported_at": reported_at}


def select_planning_soc(goal, vehicle, now):
    """Shared source-selection rule for confirmation and each plan refresh."""
    reported = select_reported_soc(vehicle, now)
    if reported is not None:
        reading = reported["reading"]
        basis = "measured" if reported["quality"] == "fresh" else "reported_soc"
        return {"value": reported["value"], "basis": basis,
                "quality": reported["quality"],
                "measured_at": reading.measured_at,
                "reported_at": reported["reported_at"],
                "timestamp_source": reading.source}
    manual = goal.get("manual_soc")
    telemetry_confirmed = goal.get("confirmation_basis") in {"measured", "reported_soc"}
    manual_fallback_valid = True
    if telemetry_confirmed:
        confirmed_at = iso_time(goal.get("confirmed_at"))
        manual_fallback_valid = (confirmed_at is not None
                                 and timedelta(0) <= now - confirmed_at <= CONFIRM_AGE)
    if manual is not None and manual_fallback_valid:
        try:
            return {"value": bounded(manual, 0, 100), "basis": "manual_estimate",
                    "quality": "manual_estimate", "measured_at": None,
                    "reported_at": None, "timestamp_source": "manual"}
        except (ValueError, TypeError, OverflowError):
            pass
    return {"value": None, "basis": "soc_unconfirmed", "quality": "missing",
            "measured_at": None, "reported_at": None, "timestamp_source": None}


def validate_goal(data, charger, entries, now, known, market_zone=None,
                  assignment=None, assignment_generation=0, assignments=None):
    """Confirm manual intent from latest known connection data, regardless of age."""
    now = utc(now)
    selected_assignment = (getattr(assignment, "vehicle_id", assignment)
                           if assignment is not None else charger.options.get("assignment"))
    status, _ = assignment_state(entries, charger, selected_assignment, assignments)
    if status != ("known" if known else "guest"):
        raise GoalValidationError("missing_assignment")
    if data.get("confirm") is not True:
        raise GoalValidationError("invalid_input")
    connection_reason = goal_connection_reason(charger, now)
    if connection_reason:
        raise GoalValidationError(connection_reason)
    explicit_strategy = data.get("strategy")
    legacy_required = data.get("required", False)
    if not isinstance(legacy_required, bool):
        raise ValueError("Invalid goal priority")
    if explicit_strategy is None:
        strategy = "finish_by" if legacy_required else "economic"
        required = legacy_required
    else:
        strategy = explicit_strategy
        if strategy not in {"economic", "finish_by", "asap"}:
            raise ValueError("Unknown charging strategy")
        required = strategy == "finish_by"
        if "required" in data and legacy_required != required:
            raise ValueError("Strategy and required priority disagree")
    try:
        deadline = ((local_departure(data["departure"], market_zone) if market_zone else
                     iso_time(data["departure"])) if data.get("departure") else None)
    except (ValueError, TypeError, OverflowError) as err:
        raise GoalValidationError("invalid_deadline") from err
    if deadline is not None and not now < deadline <= now + timedelta(hours=24):
        raise GoalValidationError("invalid_deadline")
    if strategy == "finish_by" and deadline is None:
        raise GoalValidationError("missing_deadline")
    if explicit_strategy is not None and strategy != "finish_by" and deadline is not None:
        raise ValueError("Only finish-by goals may have a deadline")
    if not isinstance(assignment_generation, int) or assignment_generation < 0:
        raise ValueError("Invalid assignment generation")
    goal = {"assignment": selected_assignment, "assignment_generation": assignment_generation,
            "confirmed_at": now.isoformat(), "departure": deadline.isoformat() if deadline else "",
            "required": required, "strategy": strategy, "max_kw": bounded(data["max_kw"], .1, 100)}
    if known:
        if data.get("capacity_kwh") in (None, ""):
            raise GoalValidationError("missing_capacity")
        try:
            capacity = bounded(data["capacity_kwh"], 1, 250)
            efficiency = bounded(data.get("efficiency_pct"), 50, 100) / 100
            target = bounded(data.get("target_pct"), 0, 100)
        except (ValueError, TypeError, OverflowError) as err:
            raise GoalValidationError("invalid_input") from err
        soc = bounded(data["manual_soc"], 0, 100) if data.get("manual_soc") not in (None, "") else None
        vehicle = next(x for x in entries if x.entry_id == goal["assignment"])
        # Even old reported limits warn; a user must never implicitly override them.
        limit = vehicle_limit(vehicle, now)
        if limit is not None and target > limit:
            raise ChargeLimitError("Vehicle charge limit")
        goal.update(capacity_kwh=capacity, efficiency_pct=efficiency*100,
                    target_pct=target, manual_soc=soc)
        selected_soc = select_planning_soc(goal, vehicle, now)
        if selected_soc["value"] is None:
            raise GoalValidationError("missing_soc")
        goal["confirmation_basis"] = selected_soc["basis"]
    else:
        if strategy == "asap" and data.get("guest_amount") in (None, ""):
            # With no requested amount, ASAP is an open-ended simulation intent:
            # allocate earliest known quarters without inventing a battery need.
            goal["confirmation_basis"] = "open_ended_asap"
        else:
            mode = data.get("guest_mode")
            if mode not in {"energy", "duration"}:
                raise GoalValidationError("invalid_input")
            if data.get("guest_amount") in (None, ""):
                raise GoalValidationError("missing_guest_need")
            try:
                amount = bounded(data["guest_amount"], .1, 250 if mode == "energy" else 48)
            except (ValueError, TypeError, OverflowError) as err:
                raise GoalValidationError("invalid_input") from err
            goal.update(guest_mode=mode, guest_amount=amount)
            goal["confirmation_basis"] = "manual_estimate"
    return goal


def known_need(goal, vehicle, now):
    selected = select_planning_soc(goal, vehicle, now)
    if selected["value"] is None:
        return None, "soc_unconfirmed"
    soc, quality = selected["value"], selected["basis"]
    limit = vehicle_limit(vehicle, now)
    if limit is not None and goal["target_pct"] > limit:
        return None, "charge_limit"
    return max(0, goal["target_pct"] - soc) / 100 * goal["capacity_kwh"] / (goal["efficiency_pct"]/100), quality


def equalizer_context(entries, now):
    """Report one unambiguous meter observation, never infer spare capacity."""
    meters = [e for e in entries if e.data.get("provider") == "equalizer"
              and not getattr(e, "disabled_by", None)]
    if len(meters) != 1:
        return {"status": "missing" if not meters else "ambiguous"}
    snapshot = runtime_snapshot(meters[0])
    if snapshot is None:
        return {"status": "unavailable"}
    context = {"status": snapshot.quality(now), "timestamp_source": "ha_observation"}
    observed_at = {}
    for key in ("import_kw", "export_kw", "current_l1", "current_l2", "current_l3",
                "max_current_a"):
        value = snapshot.signal(key, now)
        if value is not None:
            context[key] = value
            reading = snapshot.readings.get(key)
            if reading is not None:
                observed_at[key] = reading.observed_at.isoformat()
    context["observed_at"] = observed_at
    return context


def actual_ev_power(entries, now):
    """Sum latest valid AC readings only when every configured charger is known."""
    chargers = [entry for entry in entries if entry.data.get("provider") == "easee"
                and not getattr(entry, "disabled_by", None)]
    if not chargers:
        return {"status": "missing", "power_kw": None, "sources": 0, "observed_at": []}
    values, times = [], []
    stale = False
    for charger in chargers:
        snapshot = runtime_snapshot(charger)
        power = snapshot.latest_value("power_kw", now) if snapshot else None
        reading = snapshot.readings.get("power_kw") if snapshot else None
        if power is None or reading is None:
            return {"status": "partial", "power_kw": None, "sources": len(values),
                    "chargers": len(chargers), "observed_at": times}
        stale = stale or not reading.current(now)
        values.append(power)
        times.append(reading.observed_at.isoformat())
    return {"status": "stale" if stale else "observed", "power_kw": fsum(values), "sources": len(values),
            "chargers": len(chargers), "observed_at": times}


def prepare_scenario(entries, goals, settings, price_state, now, invalidated=None,
                     assignments=None, paused=None, disconnect_observations=None,
                     connection_interruptions=None):
    """Return a local plan simulation; source age and live connection do not gate it."""
    now = utc(now)
    entries = tuple(entries)
    chargers = charger_entries(entries)
    vehicles = {e.entry_id: e for e in entries}
    horizon_end = next_quarter(now) + timedelta(hours=settings["horizon_hours"])
    invalidated = invalidated if invalidated is not None else set()
    paused = paused if paused is not None else set()
    disconnect_observations = disconnect_observations or {}
    connection_interruptions = connection_interruptions if connection_interruptions is not None else {}
    # Discard obsolete confirmation tokens; observed connection/assignment
    # loss invalidates a confirmation until the owner submits a new goal.
    valid_tokens = {(key, goal["confirmed_at"]) for key, goal in goals.items()}
    invalidated.intersection_update(valid_tokens)
    if isinstance(paused, dict):
        for stale_token in set(paused) - valid_tokens:
            paused.pop(stale_token, None)
    else:
        paused.intersection_update(valid_tokens)
    jobs, details = [], []
    for index, (charger_id, goal) in enumerate(sorted(goals.items()), 1):
        charger = chargers.get(charger_id)
        alias = f"EV {index}"
        detail = {"alias": alias, "charger_id": charger_id,
                  "charger": charger.title if charger else "Removed charger",
                  "status": "unavailable", "required_kwh": None}
        details.append(detail)
        token = (charger_id, goal["confirmed_at"])
        confirmed = iso_time(goal["confirmed_at"])
        disconnected_at = disconnect_observations.get(charger_id)
        if disconnected_at is not None and disconnected_at > confirmed:
            invalidated.add(token)
        if charger is None:
            invalidated.add(token)
            continue
        interruption = connection_interruptions.get(charger_id)
        if interruption is not None and interruption["at"] > confirmed:
            if "pilot" in charger.options.get("sources", charger.data.get("sources", {})):
                if isinstance(paused, dict):
                    state = paused.get(token)
                    if state is None:
                        paused[token] = {"at": interruption["at"], "status": None, "pilot": None}
                    elif state.get("at") is None or interruption["at"] > state["at"]:
                        state["at"] = interruption["at"]
            else:
                invalidated.add(token)
        assignment_record = (assignments or {}).get(charger_id)
        current_assignment = (getattr(assignment_record, "vehicle_id", assignment_record)
                              if assignment_record is not None else charger.options.get("assignment"))
        current_generation = getattr(assignment_record, "generation", 0)
        detail.update(assignment_id=goal.get("assignment"),
                      assignment_generation=goal.get("assignment_generation", 0),
                      current_assignment_id=current_assignment,
                      current_assignment_generation=current_generation,
                      confirmed_at=confirmed.isoformat())
        status, _ = assignment_state(entries, charger, current_assignment, assignments)
        if (status not in {"known", "guest"} or current_assignment != goal["assignment"]
                or goal.get("assignment_generation", 0) != current_generation):
            detail["status"] = "assignment_changed"
            invalidated.add(token)
            (paused.pop(token, None) if isinstance(paused, dict) else paused.discard(token))
            continue
        detail["vehicle"] = vehicles[goal["assignment"]].title if status == "known" else "Guest"
        snapshot = runtime_snapshot(charger)
        if not connected(charger, now):
            sources = charger.options.get("sources", charger.data.get("sources", {}))
            pilot_required = (snapshot.pilot_required if snapshot is not None
                              else "pilot" in sources)
            if pilot_required:
                can_pause = (token not in invalidated and (snapshot is None
                             or not snapshot.confirmed_disconnected(now)))
            else:
                can_pause = (token not in invalidated and snapshot is not None
                             and not snapshot.confirmed_disconnected(now)
                             and snapshot.age_only_connection_gap(now))
            if can_pause:
                if isinstance(paused, dict):
                    readings = snapshot.readings if snapshot is not None else {}
                    state = paused.get(token)
                    if state is None:
                        paused[token] = {
                            "at": now,
                            "status": readings["status"].value if "status" in readings else None,
                            "pilot": readings["pilot"].value if "pilot" in readings else None,
                        }
                    elif state.get("at") is None:
                        state["at"] = now
                else:
                    paused.add(token)
                detail.update(status="connection_paused",
                              confirmed_at=iso_time(goal["confirmed_at"]).isoformat(),
                              confirmation_basis=goal.get("confirmation_basis", "unknown"))
            else:
                (paused.pop(token, None) if isinstance(paused, dict) else paused.discard(token))
                detail["status"] = "connection_unconfirmed"
                invalidated.add(token)
            continue
        if token in invalidated:
            (paused.pop(token, None) if isinstance(paused, dict) else paused.discard(token))
            detail["status"] = "reconfirm_connection"
            continue
        pause_at = paused.get(token) if isinstance(paused, dict) else None
        if (pause_at is not None and snapshot.pilot_required
                and pause_at.get("at") is not None
                and not snapshot.confirmed_connection(now, after=pause_at)):
            detail.update(status="connection_paused",
                          confirmed_at=iso_time(goal["confirmed_at"]).isoformat(),
                          confirmation_basis=goal.get("confirmation_basis", "unknown"))
            continue
        if isinstance(paused, dict):
            if snapshot.pilot_required:
                paused[token] = {"at": None,
                                 "status": snapshot.readings["status"].value,
                                 "pilot": snapshot.readings["pilot"].value}
            else:
                paused.pop(token, None)
            marker = connection_interruptions.get(charger_id)
            if marker is not None and marker["at"] <= now:
                connection_interruptions.pop(charger_id, None)
        else:
            paused.discard(token)
        age = now - confirmed
        # A reported vehicle SOC can support the same observed connection;
        # manual estimates and guest goals retain their shorter confirmation.
        if not timedelta(0) <= age <= MEASURED_SESSION_AGE:
            invalidated.add(token)
            detail["status"] = "confirmation_expired"
            continue
        deadline = iso_time(goal["departure"]) if goal["departure"] else horizon_end
        if deadline <= now:
            detail["status"] = "departure_passed"
            continue
        if status == "known":
            need, quality = known_need(goal, vehicles[goal["assignment"]], now)
            selected_soc = select_planning_soc(goal, vehicles[goal["assignment"]], now)
            detail.update(soc_basis=selected_soc["basis"],
                          soc_quality=selected_soc["quality"],
                          soc_measured_at=(selected_soc["measured_at"].isoformat()
                                           if selected_soc["measured_at"] else None),
                          soc_reported_at=(selected_soc["reported_at"].isoformat()
                                           if selected_soc["reported_at"] else None),
                          soc_timestamp_source=selected_soc["timestamp_source"])
        else:
            if goal.get("confirmation_basis") == "open_ended_asap":
                need = None
                quality = "open_ended_asap"
            else:
                need = (goal["guest_amount"] * goal["max_kw"]
                        if goal["guest_mode"] == "duration" else goal["guest_amount"])
                quality = "manual_estimate"
        # A telemetry-confirmed goal may wait through a temporary SOC gap
        # without turning the missing value into an estimate or invalidating
        # the owner's confirmation. Manual estimates and guest goals still
        # expire after CONFIRM_AGE.
        awaiting_telemetry = (status == "known" and quality == "soc_unconfirmed"
                              and goal.get("confirmation_basis") in {"measured", "reported_soc"})
        if (age > CONFIRM_AGE and quality not in {"measured", "reported_soc"}
                and not awaiting_telemetry):
            invalidated.add(token)
            detail["status"] = "confirmation_expired"
            continue
        from ..providers.easee.model import connection_assessment
        detail["connection_state"] = connection_assessment(
            snapshot, now, allow_status_only=True)
        charger_cap = charger.options.get("simulation_max_kw")
        if charger_cap is not None:
            try:
                charger_cap = bounded(charger_cap, .1, 100)
            except (ValueError, TypeError):
                detail["status"] = "invalid_charger_power_limit"
                continue
        effective_kw = min(goal["max_kw"], charger_cap) if charger_cap is not None else goal["max_kw"]
        open_ended_asap = quality == "open_ended_asap"
        detail.update(status=quality, required_kwh=need, open_ended_asap=open_ended_asap,
                      departure=deadline.isoformat(),
                      confirmed_at=confirmed.isoformat(), required=goal["required"],
                      strategy=goal.get("strategy", "finish_by" if goal["required"] else "economic"),
                      target_pct=goal.get("target_pct") if status == "known" else None,
                      confirmation_basis=goal.get("confirmation_basis", "unknown"),
                      max_kw=effective_kw)
        if need is not None or open_ended_asap:
            strategy = goal.get("strategy", "finish_by" if goal["required"] else "economic")
            jobs.append(EVJob(alias, need, deadline, effective_kw, goal["required"], strategy))
    if isinstance(price_state, PriceHorizon):
        if (price_state.as_of != now or price_state.area != settings["price_area"]
                or price_state.market_zone != settings["market_zone"]
                or price_state.slots[0].start != next_quarter(now)
                or price_state.slots[-1].end != horizon_end):
            raise ValueError("Price horizon does not match scenario")
        horizon = price_state
    else:
        horizon = price_horizon(price_state, settings, now)
    context = equalizer_context(entries, now)
    context["actual_ev_power"] = actual_ev_power(entries, now)
    return horizon, tuple(jobs), settings["site_kw"], tuple(details), context
