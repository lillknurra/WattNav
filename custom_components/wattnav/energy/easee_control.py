"""Opt-in, plan-following calls to explicitly selected Easee HA actions.

This module never configures Easee protections or inspects/changes other
automations. Service calls are limited to one configured entity on the same
HA device as the WattNav charger sources. A current status and power reading
are required before a call; retained or stale observations are not authority
to operate a charger.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import re

from homeassistant.helpers.event import async_track_point_in_utc_time

from ..const import DOMAIN
from ..providers.easee.model import CONNECTED, connection_assessment

CONTROL_ENABLED = "easee_control_enabled"
CONTROL_ACTIONS = "control_actions"
CONTROL_STATE_DATA = f"{DOMAIN}.easee_control_states"
CONTROL_STATE_ENTITIES = f"{DOMAIN}.easee_control_state_entities"
MAX_FEEDBACK_WAIT = timedelta(minutes=2)


def direct_action(raw):
    """Return a single direct HA service and target; reject script behavior."""
    if isinstance(raw, list):
        if len(raw) != 1:
            raise ValueError("Exactly one service action is required")
        raw = raw[0]
    if (not isinstance(raw, dict) or set(raw) - {"action", "service", "target", "data"}
            or raw.get("data", {}) not in ({}, None)):
        raise ValueError("Only one direct service action is allowed")
    service = raw.get("action", raw.get("service"))
    if not isinstance(service, str) or service.count(".") != 1:
        raise ValueError("Invalid service")
    domain, name = service.split(".", 1)
    if (not re.fullmatch(r"[a-z0-9_]+", domain)
            or not re.fullmatch(r"[a-z0-9_]+", name)
            or domain in {"script", "automation", "scene"}):
        raise ValueError("Only direct service actions are allowed")
    target = raw.get("target")
    if not isinstance(target, dict) or set(target) != {"entity_id"}:
        raise ValueError("A single entity target is required")
    entity_id = target["entity_id"]
    if isinstance(entity_id, list):
        if len(entity_id) != 1:
            raise ValueError("A single entity target is required")
        entity_id = entity_id[0]
    if not isinstance(entity_id, str) or entity_id.count(".") != 1:
        raise ValueError("Invalid entity target")
    return domain, name, entity_id


def validate_direct_action(hass, charger_entry, raw):
    """Validate action identity against this charger's configured source device."""
    from homeassistant.helpers import entity_registry as er

    domain, service, entity_id = direct_action(raw)
    entity = er.async_get(hass).async_get(entity_id)
    if (entity is None or entity.device_id != charger_entry.data.get("source_device")
            or not hass.services.has_service(domain, service)):
        raise ValueError("Action must target this configured Easee charger")
    return {"domain": domain, "service": service, "entity_id": entity_id}


def current_feedback(snapshot, now):
    """Classify fresh, paired status/power evidence as charging, idle or unknown."""
    if snapshot is None:
        return "unknown"
    status = snapshot.readings.get("status")
    power = snapshot.readings.get("power_kw")
    if (status is None or power is None or not status.current(now) or not power.current(now)):
        return "unknown"
    online = snapshot.readings.get("online")
    if snapshot.online_required and (
            online is None or not online.current(now) or online.value is not True):
        return "unknown"
    connected = connection_assessment(snapshot, now, allow_status_only=True)
    if connected == "unknown":
        return "unknown"
    if connected == "disconnected":
        return "disconnected"
    if status.value == "charging" or power.value > 0.05:
        return "charging"
    if status.value in CONNECTED and power.value <= 0.05:
        return "idle"
    return "unknown"


def _slot_start(value):
    return value.replace(minute=(value.minute // 15) * 15, second=0, microsecond=0)


class EaseePlanController:
    """Retain the next planned quarter and issue each requested state once."""

    def __init__(self, hass, entry):
        self.hass = hass
        self.entry = entry
        self.schedule = {}
        self.remove_timer = None
        self.last_request = {}

    async def close(self):
        if self.remove_timer:
            self.remove_timer()
            self.remove_timer = None

    async def async_set_plan(self, snapshot):
        """Replace future schedule from a fresh simulation, preserving its active quarter."""
        now = datetime.now(timezone.utc)
        current = _slot_start(now)
        active = self.schedule.get(current, {})
        previously_scheduled = {charger_id for row in self.schedule.values()
                                for charger_id in row}
        details = {detail.get("charger_id"): detail for detail in snapshot.details
                   if isinstance(detail.get("charger_id"), str)}
        managed = previously_scheduled | set(details)
        active = {charger_id: desired for charger_id, desired in active.items()
                  if charger_id in managed}
        self.schedule = {current: active} if active else {}

        start = snapshot.checked_at.replace(second=0, microsecond=0)
        first_future = start + timedelta(minutes=15 - start.minute % 15)
        if snapshot.result is None or snapshot.prices is None or not snapshot.result.usable_price_slots:
            if managed:
                self.schedule.setdefault(first_future, {}).update(
                    {charger_id: False for charger_id in managed})
            await self._schedule_next()
            return

        allocated = {}
        aliases = {detail.get("alias"): charger_id for charger_id, detail in details.items()}
        for allocation in snapshot.result.allocations:
            charger_id = aliases.get(allocation.alias)
            if charger_id is not None:
                allocated[(allocation.start, charger_id)] = True

        for price_slot in snapshot.prices.slots:
            if price_slot.start < first_future:
                continue
            row = self.schedule.setdefault(price_slot.start, {})
            for charger_id in managed:
                row[charger_id] = bool(
                    price_slot.interval is not None
                    and allocated.get((price_slot.start, charger_id), False))
        horizon_end = max((price_slot.start for price_slot in snapshot.prices.slots),
                          default=None)
        if horizon_end is not None:
            self.schedule.setdefault(horizon_end + timedelta(minutes=15), {}).update(
                {charger_id: False for charger_id in managed})
        await self._schedule_next()

    async def _schedule_next(self):
        if self.remove_timer:
            self.remove_timer()
            self.remove_timer = None
        if not self.schedule:
            return
        now = datetime.now(timezone.utc)
        current = _slot_start(now)
        due = sorted(slot for slot in self.schedule if slot >= current)
        if not due:
            self.schedule.clear()
            return
        self.remove_timer = async_track_point_in_utc_time(self.hass, self._timer_fired, due[0])

    def _timer_fired(self, when):
        self.remove_timer = None
        self.hass.async_create_task(self.async_dispatch_slot(when))

    async def async_dispatch_slot(self, when):
        slot = _slot_start(when)
        now = datetime.now(timezone.utc)
        current = _slot_start(now)
        if slot != current:
            self.schedule.pop(slot, None)
            await self._schedule_next()
            return
        desired = self.schedule.pop(slot, {})
        for charger_id, should_charge in desired.items():
            await self._async_apply(charger_id, should_charge, now)
        await self._schedule_next()

    async def _async_apply(self, charger_id, should_charge, now):
        if self.entry.options.get(CONTROL_ENABLED, False) is not True:
            self._set_state(charger_id, "disabled", desired=should_charge)
            return
        charger = next((entry for entry in self.hass.config_entries.async_entries(DOMAIN)
                        if entry.entry_id == charger_id and entry.data.get("provider") == "easee"
                        and not getattr(entry, "disabled_by", None)), None)
        if charger is None:
            self._set_state(charger_id, "target_unavailable", desired=should_charge)
            return
        actions = charger.options.get(CONTROL_ACTIONS, {})
        raw = actions.get("start" if should_charge else "stop") if isinstance(actions, dict) else None
        if raw is None:
            self._set_state(charger_id, "action_missing", desired=should_charge)
            return
        try:
            action = validate_direct_action(self.hass, charger, raw)
        except (ValueError, KeyError, TypeError):
            self._set_state(charger_id, "action_invalid", desired=should_charge)
            return
        coordinator = getattr(charger, "runtime_data", None)
        snapshot = getattr(coordinator, "data", None)
        feedback = current_feedback(snapshot, now)
        if feedback == "unknown":
            self._set_state(charger_id, "feedback_unknown", desired=should_charge)
            return
        if feedback == "disconnected":
            self._set_state(charger_id, "charger_disconnected" if should_charge else "stop_observed",
                            desired=should_charge, observed=feedback)
            return
        if feedback == ("charging" if should_charge else "idle"):
            self._set_state(charger_id, "start_observed" if should_charge else "stop_observed",
                            desired=should_charge, observed=feedback)
            return
        previous = self.last_request.get(charger_id)
        if previous == should_charge:
            self._set_state(charger_id, "feedback_unconfirmed", desired=should_charge,
                            observed=feedback)
            return
        try:
            await self.hass.services.async_call(
                action["domain"], action["service"], {"entity_id": action["entity_id"]},
                blocking=True)
        except Exception:
            self.last_request[charger_id] = should_charge
            self._set_state(charger_id, "command_failed", desired=should_charge,
                            observed=feedback)
            return
        self.last_request[charger_id] = should_charge
        self._set_state(charger_id, "request_sent", desired=should_charge,
                        observed=feedback, requested_at=now.isoformat())

    def async_refresh_feedback(self, charger_id, snapshot):
        state = self.hass.data.setdefault(CONTROL_STATE_DATA, {}).get(charger_id)
        if not isinstance(state, dict) or state.get("status") not in {
                "request_sent", "feedback_unconfirmed", "feedback_unknown",
                "feedback_mismatch"}:
            return
        now = datetime.now(timezone.utc)
        feedback = current_feedback(snapshot, now)
        expected = state.get("desired")
        if feedback == "unknown":
            status = "feedback_unknown"
        elif feedback == ("charging" if expected else "idle"):
            status = "start_observed" if expected else "stop_observed"
        else:
            requested_at = state.get("requested_at")
            try:
                age = now - datetime.fromisoformat(requested_at) if requested_at else MAX_FEEDBACK_WAIT
            except (TypeError, ValueError):
                age = MAX_FEEDBACK_WAIT
            status = "feedback_mismatch" if age >= MAX_FEEDBACK_WAIT else "request_sent"
        self._set_state(charger_id, status, desired=expected, observed=feedback,
                        requested_at=state.get("requested_at"))

    def _set_state(self, charger_id, status, *, desired=None, observed="unknown", requested_at=None):
        states = self.hass.data.setdefault(CONTROL_STATE_DATA, {})
        states[charger_id] = {"status": status, "desired": desired,
                              "observed": observed, "requested_at": requested_at}
        for entity in self.hass.data.get(CONTROL_STATE_ENTITIES, {}).get(charger_id, ()):
            entity.async_write_ha_state()
