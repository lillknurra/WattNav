"""Local deadline draft control; it never schedules hardware actions."""
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from homeassistant.components.datetime import DateTimeEntity
from homeassistant.helpers.entity import EntityCategory

from .const import DOMAIN
from .energy.control_entities import ChargerControl
from .energy.ev_inputs import GoalValidationError, local_departure, local_time_deadline


async def async_setup_entry(hass, entry, async_add_entities):
    if entry.data.get("provider") != "easee":
        return
    async_add_entities([DeadlineControl(hass, entry)])


class DeadlineControl(ChargerControl, DateTimeEntity):
    _attr_entity_category = EntityCategory.CONFIG
    _attr_has_date = True
    _attr_has_time = True

    def __init__(self, hass, charger):
        super().__init__(hass, charger, "departure", "ev_deadline_control")

    @property
    def native_value(self):
        if self.draft.get("strategy") != "finish_by":
            return None
        value = self.draft.get("departure")
        if not value:
            return None
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=ZoneInfo(self.hass.config.time_zone))
            return parsed
        except (ValueError, TypeError):
            return None

    @property
    def available(self):
        return super().available and self.draft.get("strategy") == "finish_by"

    async def async_set_value(self, value, expected_assignment=None):
        if not isinstance(value, datetime):
            raise GoalValidationError("invalid_deadline")
        if expected_assignment is not None and not self.available:
            raise ValueError("Deadline control is unavailable")
        now = datetime.now(timezone.utc)
        try:
            deadline = (value.astimezone(timezone.utc) if value.tzinfo is not None else
                        local_departure(value.isoformat(sep=" "), self.hass.config.time_zone))
        except (ValueError, TypeError, OverflowError) as err:
            raise GoalValidationError("invalid_deadline") from err
        self._store_deadline(deadline, expected_assignment, now)

    async def async_set_time(self, value, expected_assignment=None):
        if expected_assignment is not None and not self.available:
            raise ValueError("Deadline control is unavailable")
        now = datetime.now(timezone.utc)
        try:
            deadline = local_time_deadline(value, self.hass.config.time_zone, now)
        except (ValueError, TypeError, OverflowError) as err:
            raise GoalValidationError("invalid_deadline") from err
        self._store_deadline(deadline, expected_assignment, now)

    def _store_deadline(self, deadline, expected_assignment, now):
        if not now < deadline <= now + timedelta(hours=24):
            raise GoalValidationError("invalid_deadline")
        self.set_value("departure", deadline.isoformat(), expected_assignment)
