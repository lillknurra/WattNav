"""Conservative, read-only adapters for EV planning scenarios."""
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from .model import PriceInterval, PriceSnapshot, finite, utc, QUARTER
from .validation import PriceHorizon, select_price_horizon
from .ev_planner import EVJob
from ..providers.easee.model import assignment_state, CONNECTED

UTC = timezone.utc
CONFIRM_AGE = timedelta(minutes=45)
MEASURED_SESSION_AGE = timedelta(hours=48)
PRICE_AGE = timedelta(hours=48)
MAX_GOALS = 12


class ChargeLimitError(ValueError):
    """Requested target exceeds a reported vehicle charge limit."""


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
        if timedelta(0) <= now - seen <= PRICE_AGE:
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
    if getattr(entry, "disabled_by", None) or getattr(coordinator, "last_update_success", False) is not True:
        return None
    return getattr(coordinator, "data", None)


def charger_entries(entries):
    return {entry.entry_id: entry for entry in entries if entry.data.get("provider") == "easee"
            and not getattr(entry, "disabled_by", None)}


def connected(charger, now):
    snapshot = runtime_snapshot(charger)
    return (snapshot is not None and snapshot.signal("plugged", now) is True
            and snapshot.value("status", now) in CONNECTED
            and snapshot.signal("power_kw", now) is not None)


def vehicle_limit(vehicle, now):
    snapshot = runtime_snapshot(vehicle)
    reading = snapshot.readings.get("target_soc") if snapshot else None
    if reading and not reading.ambiguous and reading.value is not None:
        try:
            return bounded(reading.value, 0, 100)
        except (ValueError, TypeError):
            return None
    return None


def validate_goal(data, charger, entries, now, known, market_zone=None):
    """Confirm manual intent only for currently observed connection."""
    now = utc(now)
    status, _ = assignment_state(entries, charger)
    if status != ("known" if known else "guest") or data.get("confirm") is not True or not connected(charger, now):
        raise ValueError("Confirm connection and assignment")
    if not isinstance(data.get("required", False), bool):
        raise ValueError("Invalid goal priority")
    deadline = ((local_departure(data["departure"], market_zone) if market_zone else
                 iso_time(data["departure"])) if data.get("departure") else None)
    if deadline is not None and not now < deadline <= now + timedelta(hours=48):
        raise ValueError("Departure outside horizon")
    if data.get("required") and deadline is None:
        raise ValueError("Required goal needs departure")
    goal = {"assignment": charger.options["assignment"], "confirmed_at": now.isoformat(),
            "departure": deadline.isoformat() if deadline else "", "required": bool(data.get("required")),
            "max_kw": bounded(data["max_kw"], .1, 100)}
    if known:
        capacity = bounded(data["capacity_kwh"], 1, 250)
        efficiency = bounded(data["efficiency_pct"], 50, 100) / 100
        target = bounded(data["target_pct"], 0, 100)
        soc = bounded(data["manual_soc"], 0, 100) if data.get("manual_soc") not in (None, "") else None
        vehicle = next(x for x in entries if x.entry_id == goal["assignment"])
        # Even old reported limits warn; a user must never implicitly override them.
        limit = vehicle_limit(vehicle, now)
        if limit is not None and target > limit:
            raise ChargeLimitError("Vehicle charge limit")
        goal.update(capacity_kwh=capacity, efficiency_pct=efficiency*100,
                    target_pct=target, manual_soc=soc)
    else:
        mode = data["guest_mode"]
        if mode not in {"energy", "duration"}:
            raise ValueError("Invalid guest mode")
        goal.update(guest_mode=mode, guest_amount=bounded(data["guest_amount"], .1, 250 if mode == "energy" else 48))
    return goal


def known_need(goal, vehicle, now):
    snapshot = runtime_snapshot(vehicle)
    reading = snapshot.readings.get("soc") if snapshot else None
    if (reading is not None and reading.quality(now) == "fresh" and reading.measured_at <= now
            and reading.value is not None):
        soc = bounded(reading.value, 0, 100)
        quality = "measured"
    elif goal.get("manual_soc") is not None:
        soc = bounded(goal["manual_soc"], 0, 100)
        quality = "manual_estimate"
    else:
        return None, "soc_unconfirmed"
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
    for key in ("import_kw", "export_kw", "current_l1", "current_l2", "current_l3",
                "max_current_a"):
        value = snapshot.signal(key, now)
        if value is not None:
            context[key] = value
    return context


def prepare_scenario(entries, goals, settings, price_state, now, invalidated=None):
    """Return local display data only; no commands or durable telemetry."""
    now = utc(now)
    entries = tuple(entries)
    chargers = charger_entries(entries)
    vehicles = {e.entry_id: e for e in entries}
    horizon_end = next_quarter(now) + timedelta(hours=settings["horizon_hours"])
    invalidated = invalidated if invalidated is not None else set()
    # Discard obsolete confirmation tokens; observed connection/assignment
    # loss invalidates a confirmation until the owner submits a new goal.
    valid_tokens = {(key, goal["confirmed_at"]) for key, goal in goals.items()}
    invalidated.intersection_update(valid_tokens)
    jobs, details = [], []
    for index, (charger_id, goal) in enumerate(sorted(goals.items()), 1):
        charger = chargers.get(charger_id)
        alias = f"EV {index}"
        detail = {"alias": alias, "charger": charger.title if charger else "Removed charger",
                  "status": "unavailable", "required_kwh": None}
        details.append(detail)
        token = (charger_id, goal["confirmed_at"])
        if charger is None:
            invalidated.add(token)
            continue
        status, _ = assignment_state(entries, charger)
        if status not in {"known", "guest"} or charger.options.get("assignment") != goal["assignment"]:
            detail["status"] = "assignment_changed"
            invalidated.add(token)
            continue
        detail["vehicle"] = vehicles[goal["assignment"]].title if status == "known" else "Guest"
        if not connected(charger, now):
            detail["status"] = "connection_unconfirmed"
            invalidated.add(token)
            continue
        if token in invalidated:
            detail["status"] = "reconfirm_connection"
            continue
        confirmed = iso_time(goal["confirmed_at"])
        age = now - confirmed
        # A fresh measured SOC can support the same observed connection without
        # recurring manual input. Never extend a manual estimate or guest goal.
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
        else:
            need = goal["guest_amount"] * goal["max_kw"] if goal["guest_mode"] == "duration" else goal["guest_amount"]
            quality = "manual_estimate"
        if age > CONFIRM_AGE and quality != "measured":
            invalidated.add(token)
            detail["status"] = "confirmation_expired"
            continue
        detail.update(status=quality, required_kwh=need, departure=deadline.isoformat(),
                      confirmed_at=confirmed.isoformat(), required=goal["required"],
                      max_kw=goal["max_kw"])
        if need is not None:
            jobs.append(EVJob(alias, need, deadline, goal["max_kw"], goal["required"]))
    if isinstance(price_state, PriceHorizon):
        if (price_state.as_of != now or price_state.area != settings["price_area"]
                or price_state.market_zone != settings["market_zone"]
                or price_state.slots[0].start != next_quarter(now)
                or price_state.slots[-1].end != horizon_end):
            raise ValueError("Price horizon does not match scenario")
        horizon = price_state
    else:
        horizon = price_horizon(price_state, settings, now)
    return horizon, tuple(jobs), settings["site_kw"], tuple(details), equalizer_context(entries, now)
