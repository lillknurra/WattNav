"""Shared entities for local, non-actuating EV planning controls."""
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import Entity

from ..const import DOMAIN
from ..providers.easee.model import ASSIGNMENT_GUEST, assignment_state
from .assignment_store import get_assignment_store
from .controls import get_draft, register_control_entity, set_draft, unregister_control_entity


class ChargerControl(Entity):
    _attr_has_entity_name = True

    def __init__(self, hass, charger, key, translation_key):
        self.charger = charger
        self.key = key
        self._attr_unique_id = f"{charger.entry_id}_{key}"
        self._attr_translation_key = translation_key
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, charger.unique_id)}, name=charger.title,
            manufacturer="WattNav", model="EV planning controls",
        )
        self._attr_suggested_object_id = f"wattnav_{key}_{_slug(charger.title)}"
        register_control_entity(hass, charger.entry_id, self)

    @property
    def assignment(self):
        return get_assignment_store(self.hass).assignment(self.charger.entry_id)

    @property
    def assignment_status(self):
        return assignment_state(self.hass.config_entries.async_entries(DOMAIN), self.charger,
                                self.assignment.vehicle_id,
                                get_assignment_store(self.hass).snapshot())[0]

    @property
    def extra_state_attributes(self):
        # Simulation budget is charger-scoped. Every other control carries the
        # vehicle token whose draft/value it currently represents.
        if self.key == "simulation_power_cap":
            return {}
        assignment = self.assignment
        return {"wattnav_assignment_id": assignment.vehicle_id,
                "wattnav_assignment_generation": assignment.generation}

    @property
    def draft(self):
        return get_draft(self.hass, self.charger)

    @property
    def available(self):
        from .controls import advisory_entry
        return (advisory_entry(self.hass) is not None
                and self.assignment_status in {"known", ASSIGNMENT_GUEST})

    def set_value(self, key, value, expected_assignment=None):
        set_draft(self.hass, self.charger.entry_id, key, value, expected_assignment)

    async def async_will_remove_from_hass(self):
        unregister_control_entity(self.hass, self.charger.entry_id, self)
        await super().async_will_remove_from_hass()


def _slug(value):
    import re
    result = re.sub(r"[^a-z0-9]+", "_", value.casefold()).strip("_")
    return (result or "charger")[:40]
