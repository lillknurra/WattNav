"""Local EV strategy and one-to-one charger assignment selectors."""
from homeassistant.components.select import SelectEntity
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import EntityCategory

from .const import DOMAIN
from .energy.assignment_store import get_assignment_store
from .energy.control_entities import ChargerControl
from .energy.controls import refresh_planning, set_draft
from .providers.easee.model import ASSIGNMENT_GUEST, ASSIGNMENT_NONE, assignment_state, vehicle_entries


async def async_setup_entry(hass, entry, async_add_entities):
    entities = []
    if entry.data.get("provider") == "easee":
        entities.append(AssignmentSelect(hass, entry))
        entities.extend(PlanningSelect(hass, None, entry, key)
                        for key in ("strategy", "guest_mode"))
    elif entry.data.get("provider") == "ev_advisory":
        entities.append(HorizonSelect(hass, entry))
    if entities:
        async_add_entities(entities)


class AssignmentSelect(SelectEntity):
    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.CONFIG
    _attr_translation_key = "charger_assignment"

    def __init__(self, hass, charger):
        self.charger = charger
        self._attr_unique_id = f"{charger.entry_id}_assignment"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, charger.unique_id)},
                                            name=charger.title, manufacturer="WattNav")
        self._attr_suggested_object_id = f"wattnav_assignment_{_slug(charger.title)}"
        self._options_map = {}

    @property
    def options(self):
        entries = self.hass.config_entries.async_entries(DOMAIN)
        vehicles = vehicle_entries(entries)
        language = getattr(self.hass.config, "language", "en")
        swedish = isinstance(language, str) and language.startswith("sv")
        reserved = (("Ej tilldelad", ASSIGNMENT_NONE),
                    ("Gästbil / okänd", ASSIGNMENT_GUEST)) if swedish else (
                    ("Unassigned", ASSIGNMENT_NONE),
                    ("Guest / unknown", ASSIGNMENT_GUEST))
        vehicle_name_counts = {}
        for vehicle in vehicles.values():
            vehicle_name_counts[vehicle.title] = vehicle_name_counts.get(vehicle.title, 0) + 1

        self._options_map = dict(reserved)
        reserved_labels = set(self._options_map)
        for index, (vehicle_id, vehicle) in enumerate(sorted(vehicles.items()), 1):
            suffix = "bil" if swedish else "vehicle"
            label = vehicle.title
            if vehicle_name_counts[label] > 1 or label in reserved_labels:
                label = f"{label} ({suffix} {index})"
            candidate, duplicate = label, 2
            while candidate in self._options_map:
                candidate = f"{label} ({duplicate})"
                duplicate += 1
            self._options_map[candidate] = vehicle_id
        return list(self._options_map)

    @property
    def current_option(self):
        _ = self.options
        selected = get_assignment_store(self.hass).assignment(self.charger.entry_id).vehicle_id
        return next((label for label, value in self._options_map.items() if value == selected),
                    next(iter(self._options_map)))

    @property
    def extra_state_attributes(self):
        store = get_assignment_store(self.hass)
        assignment = store.assignment(self.charger.entry_id)
        status, _ = assignment_state(self.hass.config_entries.async_entries(DOMAIN), self.charger,
                                     assignment.vehicle_id, store.snapshot())
        return {"wattnav_assignment_id": assignment.vehicle_id,
                "wattnav_assignment_generation": assignment.generation,
                "wattnav_assignment_status": status}

    @property
    def available(self):
        return super().available

    async def async_select_option(self, option):
        if option not in self.options:
            return
        changed = await get_assignment_store(self.hass).async_assign(
            self.charger.entry_id, self._options_map[option])
        await refresh_planning(self.hass, changed)
        selectors = self.hass.data.setdefault(f"{DOMAIN}.assignment_selects", {})
        for charger_id in changed:
            for entity in selectors.get(charger_id, ()):
                entity.async_write_ha_state()
            for entity in self.hass.data.setdefault(f"{DOMAIN}.charger_signal_entities", {}).get(charger_id, ()):
                entity.async_write_ha_state()
            for entity in self.hass.data.setdefault(f"{DOMAIN}.assignment_soc_entities", {}).get(charger_id, ()):
                entity.async_write_ha_state()

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        selectors = self.hass.data.setdefault(f"{DOMAIN}.assignment_selects", {})
        selectors.setdefault(self.charger.entry_id, []).append(self)

    async def async_will_remove_from_hass(self):
        selectors = self.hass.data.setdefault(f"{DOMAIN}.assignment_selects", {})
        entities = selectors.get(self.charger.entry_id, [])
        if self in entities:
            entities.remove(self)
        await super().async_will_remove_from_hass()


class PlanningSelect(ChargerControl, SelectEntity):
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, hass, ev_entry, charger, key):
        super().__init__(hass, charger, f"{key}_control", f"ev_{key}_control")
        self.key = key
        self.ev_entry = ev_entry

    @property
    def options(self):
        return (["economic", "finish_by", "asap"] if self.key == "strategy"
                else ["energy", "duration"])

    @property
    def current_option(self):
        return self.draft.get(self.key) or self.options[0]

    @property
    def available(self):
        status = self.assignment_status
        if self.key == "guest_mode":
            return super().available and status == ASSIGNMENT_GUEST
        return super().available and status in {"known", ASSIGNMENT_GUEST}

    async def async_select_option(self, option, expected_assignment=None):
        if option not in self.options or not self.available:
            raise ValueError("Planning selector is unavailable")
        self.set_value(self.key, option, expected_assignment)


class HorizonSelect(SelectEntity):
    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.CONFIG
    _attr_unique_id = "ev_advisory_planning_horizon"
    _attr_translation_key = "ev_horizon_control"
    _attr_device_info = DeviceInfo(identifiers={(DOMAIN, "ev_advisory")},
                                   name="WattNav EV planning", manufacturer="WattNav")

    def __init__(self, hass, entry):
        self.hass = hass
        self.entry = entry

    @property
    def options(self):
        return ["24", "48"]

    @property
    def current_option(self):
        return str(self.entry.options.get("settings", self.entry.data["settings"]).get("horizon_hours", 48))

    async def async_select_option(self, option):
        if option not in self.options:
            return
        def update(options):
            settings = dict(options.get("settings", self.entry.data["settings"]))
            settings["horizon_hours"] = int(option)
            return {**options, "settings": settings}
        await _save_settings(self.hass, self.entry, update)
        self.async_write_ha_state()


async def _save_settings(hass, entry, settings):
    from .energy.controls import _async_update_options
    await _async_update_options(hass, entry, settings)


def _slug(value):
    import re
    return (re.sub(r"[^a-z0-9]+", "_", value.casefold()).strip("_") or "charger")[:40]
