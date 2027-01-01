"""Local-only EV planning drafts and explicitly owner-confirmed goals."""
from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from ..const import DOMAIN
from ..providers.easee.model import ASSIGNMENT_GUEST, assignment_state
from .assignment_store import get_assignment_store
from .ev_inputs import (MAX_GOALS, GoalValidationError, charger_entries,
                        validate_goal, vehicle_profile)

_DRAFTS = f"{DOMAIN}.ev_drafts"
_LOCKS = f"{DOMAIN}.options_locks"


def advisory_entry(hass):
    return next((entry for entry in hass.config_entries.async_entries(DOMAIN)
                 if entry.data.get("provider") == "ev_advisory"), None)


def draft_for(hass, charger_id):
    all_drafts = hass.data.setdefault(_DRAFTS, {})
    return all_drafts.setdefault(charger_id, {})


def _draft_revision(hass, charger_id):
    return draft_for(hass, charger_id).get("_revision", 0)


def _draft_field_revisions(hass, charger_id):
    return dict(draft_for(hass, charger_id).get("_field_revisions", {}))


def _clear_draft_after_remove(hass, charger_id, assignment, revision):
    current = get_assignment_store(hass).assignment(charger_id)
    stored = draft_for(hass, charger_id)
    if (current.vehicle_id != assignment.vehicle_id
            or current.generation != assignment.generation
            or stored.get("_revision", 0) != revision):
        return False
    stored.clear()
    return True


def _clear_confirmed_session_fields(hass, charger_id, assignment, field_revisions):
    current = get_assignment_store(hass).assignment(charger_id)
    stored = draft_for(hass, charger_id)
    if (current.vehicle_id != assignment.vehicle_id
            or current.generation != assignment.generation):
        return False
    current_revisions = stored.get("_field_revisions", {})
    clear_fields = [key for key in ("manual_soc", "guest_amount")
                    if current_revisions.get(key) == field_revisions.get(key)]
    if not clear_fields:
        return False
    for key in clear_fields:
        stored.pop(key, None)
        current_revisions.pop(key, None)
    stored["_field_revisions"] = current_revisions
    stored["_revision"] = stored.get("_revision", 0) + 1
    return True


def default_draft(hass, charger):
    entry = advisory_entry(hass)
    assignment_store = get_assignment_store(hass)
    assignment = assignment_store.assignment(charger.entry_id)
    status, _ = assignment_state(hass.config_entries.async_entries(DOMAIN), charger,
                                 assignment.vehicle_id, assignment_store.snapshot())
    saved = dict((entry.options if entry else {}).get("goals", {}).get(charger.entry_id, {}))
    profile = (entry.options if entry else {}).get("profiles", {}).get(assignment.vehicle_id, {})
    # Session confirmation data and guest needs are never carried into a draft.
    saved.pop("confirmed_at", None)
    saved.pop("manual_soc", None)
    saved.pop("guest_amount", None)
    # Treat a generation-less legacy goal as generation zero: it remains
    # compatible with its original assignment but cannot outlive a move away
    # and back to the same charger.
    if saved and (saved.get("assignment") != assignment.vehicle_id
                  or saved.get("assignment_generation", 0) != assignment.generation):
        saved = {}
    strategy = saved.get("strategy", profile.get("strategy"))
    if strategy is None:
        strategy = "finish_by" if saved.get("required", profile.get("required", False)) else "economic"
    departure = saved.get("departure")
    if not departure and profile.get("departure_clock"):
        zone = ZoneInfo(hass.config.time_zone)
        now = datetime.now(timezone.utc)
        local_now = now.astimezone(zone)
        for day_offset in (0, 1):
            candidate = (local_now.date() + timedelta(days=day_offset)).isoformat() + " " + profile["departure_clock"]
            try:
                from .ev_inputs import local_departure
                deadline = local_departure(candidate, zone.key)
                if now < deadline <= now + timedelta(hours=24):
                    departure = candidate
                    break
            except ValueError:
                continue
    return {
        **profile, **saved,
        "strategy": strategy,
        "max_kw": saved.get("max_kw", profile.get("max_kw", 11)),
        "capacity_kwh": saved.get("capacity_kwh", profile.get("capacity_kwh")),
        "efficiency_pct": saved.get("efficiency_pct", profile.get("efficiency_pct", 90)),
        "target_pct": saved.get("target_pct", profile.get("target_pct", 80)),
        "guest_mode": "energy", "guest_amount": None,
        "departure": departure,
        "assignment": assignment.vehicle_id,
        "assignment_generation": assignment.generation,
        "assignment_status": status,
    }


def get_draft(hass, charger):
    current = default_draft(hass, charger)
    stored = draft_for(hass, charger.entry_id)
    if (stored.get("_assignment_generation") != current["assignment_generation"]
            or stored.get("_assignment") != current["assignment"]):
        stored.clear()
        stored.update(_assignment=current["assignment"],
                      _assignment_generation=current["assignment_generation"])
    return {**current, **stored}


def set_draft(hass, charger_id, key, value, expected_assignment=None):
    entries = hass.config_entries.async_entries(DOMAIN)
    charger = next((entry for entry in entries if entry.entry_id == charger_id), None)
    store = draft_for(hass, charger_id)
    if charger is None and expected_assignment is not None:
        raise ValueError("Charger is unavailable")
    if charger is not None:
        assignment = get_assignment_store(hass).assignment(charger_id)
        if expected_assignment is not None and (
                assignment.vehicle_id != expected_assignment.get("id")
                or assignment.generation != expected_assignment.get("generation")):
            raise GoalValidationError("assignment_changed")
        if (store.get("_assignment_generation") != assignment.generation
                or store.get("_assignment") != assignment.vehicle_id):
            store.clear()
            store.update(_assignment=assignment.vehicle_id,
                         _assignment_generation=assignment.generation,
                         _revision=0, _field_revisions={})
    revision = store.get("_revision", 0) + 1
    store[key] = value
    store["_revision"] = revision
    field_revisions = dict(store.get("_field_revisions", {}))
    field_revisions[key] = revision
    store["_field_revisions"] = field_revisions
    for entity in hass.data.setdefault(f"{DOMAIN}.control_entities", {}).get(charger_id, ()):
        entity.async_write_ha_state()


def register_control_entity(hass, charger_id, entity):
    refs = hass.data.setdefault(f"{DOMAIN}.control_entities", {}).setdefault(charger_id, [])
    refs.append(entity)


def unregister_control_entity(hass, charger_id, entity):
    refs = hass.data.setdefault(f"{DOMAIN}.control_entities", {}).get(charger_id, [])
    if entity in refs:
        refs.remove(entity)


async def refresh_planning(hass, charger_ids=()):
    entity_map = hass.data.setdefault(f"{DOMAIN}.control_entities", {})
    for charger_id in (charger_ids or tuple(entity_map)):
        for entity in entity_map.get(charger_id, ()):
            entity.async_write_ha_state()
    entries = hass.config_entries.async_entries(DOMAIN)
    for entry in entries:
        if entry.data.get("provider") == "ev_advisory" and getattr(entry, "runtime_data", None):
            await entry.runtime_data.async_request_refresh()
        elif (entry.data.get("provider") == "easee" and entry.entry_id in charger_ids
              and getattr(entry, "runtime_data", None)):
            await entry.runtime_data.async_request_refresh()


def _require_assignment(hass, charger_id, expected_assignment):
    current = get_assignment_store(hass).assignment(charger_id)
    if current.vehicle_id in (None, "", "unassigned"):
        raise GoalValidationError("missing_assignment")
    if expected_assignment is not None and (
            current.vehicle_id != expected_assignment.get("id")
            or current.generation != expected_assignment.get("generation")):
        raise GoalValidationError("assignment_changed")
    return current


async def save_profile(hass, charger, expected_assignment=None):
    ev_entry = advisory_entry(hass)
    if ev_entry is None:
        raise ValueError("EV planning is not configured")
    assignment = _require_assignment(hass, charger.entry_id, expected_assignment)
    status, _ = assignment_state(hass.config_entries.async_entries(DOMAIN), charger,
                                 assignment.vehicle_id,
                                 get_assignment_store(hass).snapshot())
    if status != "known":
        raise GoalValidationError("missing_assignment")
    draft = get_draft(hass, charger)
    profile = vehicle_profile(draft, hass.config.time_zone)
    def update(options):
        current = get_assignment_store(hass).assignment(charger.entry_id)
        if (current.vehicle_id != assignment.vehicle_id
                or current.generation != assignment.generation):
            raise GoalValidationError("assignment_changed")
        profiles = dict(options.get("profiles", {}))
        previous = profiles.get(assignment.vehicle_id, {})
        profiles[assignment.vehicle_id] = {**previous, **profile}
        return {**options, "profiles": profiles}
    await _async_update_options(hass, ev_entry, update)


async def confirm_goal(hass, charger, expected_assignment=None):
    ev_entry = advisory_entry(hass)
    if ev_entry is None:
        raise ValueError("EV planning is not configured")
    entries = hass.config_entries.async_entries(DOMAIN)
    chargers = charger_entries(entries)
    if charger.entry_id not in chargers:
        raise ValueError("Charger is unavailable")
    assignments = get_assignment_store(hass)
    assignment = _require_assignment(hass, charger.entry_id, expected_assignment)
    current_assignments = assignments.snapshot()
    status, _ = assignment_state(entries, charger, assignment.vehicle_id, current_assignments)
    if status not in {"known", ASSIGNMENT_GUEST}:
        raise GoalValidationError("missing_assignment")
    draft = get_draft(hass, charger)
    field_revisions = _draft_field_revisions(hass, charger.entry_id)
    known = status == "known"
    goals = dict(ev_entry.options.get("goals", {}))
    if charger.entry_id not in goals and len(goals) >= MAX_GOALS:
        raise ValueError("Maximum active goal count reached")
    if known:
        payload = {key: draft.get(key) for key in (
            "max_kw", "capacity_kwh", "efficiency_pct", "target_pct", "manual_soc")}
        # A manual value is an explicit input to this confirmation only.
        payload["manual_soc"] = draft.get("manual_soc")
    else:
        payload = {"max_kw": draft.get("max_kw")}
        if draft.get("strategy", "economic") != "asap":
            payload.update(guest_mode=draft.get("guest_mode"),
                           guest_amount=draft.get("guest_amount"))
    strategy = draft.get("strategy", "economic")
    departure = draft.get("departure") if strategy == "finish_by" else None
    payload.update(strategy=strategy, required=(strategy == "finish_by"), departure=departure,
                   confirm=True)
    try:
        goal = validate_goal(payload, charger, entries, datetime.now(timezone.utc), known,
                             ev_entry.options.get("settings", ev_entry.data["settings"]).get("market_zone"),
                             assignment=assignment.vehicle_id,
                             assignment_generation=assignment.generation,
                             assignments=current_assignments)
    except GoalValidationError:
        raise
    except (ValueError, TypeError, KeyError, OverflowError) as err:
        # Preserve the stable service contract for supported input rejection;
        # never forward raw validation details into the dashboard.
        raise GoalValidationError("invalid_input") from err
    def update(options):
        current = get_assignment_store(hass).assignment(charger.entry_id)
        if (current.vehicle_id != assignment.vehicle_id
                or current.generation != assignment.generation):
            raise GoalValidationError("assignment_changed")
        goals_now = dict(options.get("goals", {}))
        if charger.entry_id not in goals_now and len(goals_now) >= MAX_GOALS:
            raise ValueError("Maximum active goal count reached")
        goals_now[charger.entry_id] = goal
        updated = {**options, "goals": goals_now}
        if known:
            profiles = dict(options.get("profiles", {}))
            previous = profiles.get(assignment.vehicle_id, {})
            profiles[assignment.vehicle_id] = {
                **previous,
                **vehicle_profile(goal, ev_entry.options.get("settings", ev_entry.data["settings"])
                                  .get("market_zone")),
            }
            updated["profiles"] = profiles
        return updated
    await _async_update_options(
        hass, ev_entry, update,
        after_commit=lambda: _clear_confirmed_session_fields(
            hass, charger.entry_id, assignment, field_revisions),
    )
    for entity in hass.data.setdefault(f"{DOMAIN}.control_entities", {}).get(charger.entry_id, ()):
        entity.async_write_ha_state()


async def remove_goal(hass, charger_id, expected_assignment=None):
    ev_entry = advisory_entry(hass)
    if ev_entry is None:
        return
    assignment = _require_assignment(hass, charger_id, expected_assignment)
    revision = _draft_revision(hass, charger_id)
    def update(options):
        current = get_assignment_store(hass).assignment(charger_id)
        if (current.vehicle_id != assignment.vehicle_id
                or current.generation != assignment.generation):
            raise GoalValidationError("assignment_changed")
        goals = dict(options.get("goals", {}))
        goals.pop(charger_id, None)
        return {**options, "goals": goals}
    await _async_update_options(
        hass, ev_entry, update,
        after_commit=lambda: _clear_draft_after_remove(
            hass, charger_id, assignment, revision),
    )
    for entity in hass.data.setdefault(f"{DOMAIN}.control_entities", {}).get(charger_id, ()):
        entity.async_write_ha_state()


async def _async_update_options(hass, entry, options, *, after_commit=None):
    locks = hass.data.setdefault(_LOCKS, {})
    lock = locks.setdefault(entry.entry_id, asyncio.Lock())
    async with lock:
        current = dict(entry.options)
        new_options = options(current) if callable(options) else {**current, **options}
        hass.config_entries.async_update_entry(entry, options=new_options)
        if after_commit is not None:
            after_commit()
    await refresh_planning(hass)
