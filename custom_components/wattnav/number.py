"""Numeric controls edit WattNav simulation drafts only."""
from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.const import PERCENTAGE, UnitOfEnergy, UnitOfPower, UnitOfTime
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import EntityCategory

from .const import DOMAIN
from .energy.control_entities import ChargerControl
from .energy.controls import _async_update_options

_FIELDS = {
    "capacity_kwh": (1, 250, .1, UnitOfEnergy.KILO_WATT_HOUR, "ev_capacity_control"),
    "efficiency_pct": (50, 100, 1, PERCENTAGE, "ev_efficiency_control"),
    "target_pct": (0, 100, 1, PERCENTAGE, "ev_target_control"),
    "manual_soc": (0, 100, 1, PERCENTAGE, "ev_manual_soc_control"),
    "max_kw": (.1, 100, .1, UnitOfPower.KILO_WATT, "ev_max_power_control"),
    "guest_amount": (.1, 250, .1, None, "ev_guest_amount_control"),
}


async def async_setup_entry(hass, entry, async_add_entities):
    if entry.data.get("provider") == "easee":
        async_add_entities([
            *[PlanningNumber(hass, entry, key) for key in (
                "capacity_kwh", "efficiency_pct", "target_pct", "manual_soc", "max_kw", "guest_amount")],
            ChargerPowerCap(hass, entry),
        ])
        return
    if entry.data.get("provider") != "ev_advisory":
        return
    async_add_entities([SiteBudgetNumber(hass, entry)])


class PlanningNumber(ChargerControl, NumberEntity):
    _attr_entity_category = EntityCategory.CONFIG
    _attr_mode = NumberMode.BOX

    def __init__(self, hass, charger, key):
        super().__init__(hass, charger, key, _FIELDS[key][4])
        self._attr_native_min_value, self._attr_native_max_value, self._attr_native_step, self._attr_native_unit_of_measurement, _ = _FIELDS[key]

    @property
    def native_value(self):
        value = self.draft.get(self.key)
        return float(value) if value is not None else None

    @property
    def native_unit_of_measurement(self):
        if self.key == "guest_amount":
            return (UnitOfTime.HOURS if self.draft.get("guest_mode") == "duration"
                    else UnitOfEnergy.KILO_WATT_HOUR)
        return self._attr_native_unit_of_measurement

    @property
    def native_max_value(self):
        if self.key == "guest_amount" and self.draft.get("guest_mode") == "duration":
            return 48
        return self._attr_native_max_value

    @property
    def available(self):
        if not super().available:
            return False
        if self.key in {"capacity_kwh", "efficiency_pct", "target_pct", "manual_soc"}:
            return self.assignment_status == "known"
        if self.key == "guest_amount":
            return self.assignment_status == "guest"
        return True

    async def async_set_native_value(self, value, expected_assignment=None):
        number = float(value)
        if not self._attr_native_min_value <= number <= self.native_max_value:
            raise ValueError("Out-of-range planning value")
        if not self.available:
            raise ValueError("Planning control is unavailable")
        self.set_value(self.key, number, expected_assignment)


class SiteBudgetNumber(NumberEntity):
    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.CONFIG
    _attr_unique_id = "ev_advisory_site_budget"
    _attr_translation_key = "ev_site_budget_control"
    _attr_native_min_value = .1
    _attr_native_max_value = 100
    _attr_native_step = .1
    _attr_native_unit_of_measurement = UnitOfPower.KILO_WATT
    _attr_mode = NumberMode.BOX
    _attr_device_info = DeviceInfo(identifiers={(DOMAIN, "ev_advisory")},
                                   name="WattNav EV planning", manufacturer="WattNav")

    def __init__(self, hass, entry):
        self.hass = hass
        self.entry = entry

    @property
    def native_value(self):
        settings = self.entry.options.get("settings", self.entry.data.get("settings", {}))
        return float(settings.get("site_kw", 11))

    async def async_set_native_value(self, value):
        if not .1 <= float(value) <= 100:
            raise ValueError("Out-of-range simulation budget")
        def update(options):
            settings = dict(options.get("settings", self.entry.data.get("settings", {})))
            settings["site_kw"] = float(value)
            return {**options, "settings": settings}
        await _async_update_options(self.hass, self.entry, update)
        self.async_write_ha_state()

class ChargerPowerCap(ChargerControl, NumberEntity):
    """Owner-configured local simulation cap; never sent to the charger."""
    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.CONFIG
    _attr_translation_key = "ev_charger_power_cap"
    _attr_native_min_value = .1
    _attr_native_max_value = 100
    _attr_native_step = .1
    _attr_native_unit_of_measurement = UnitOfPower.KILO_WATT
    _attr_mode = NumberMode.BOX

    def __init__(self, hass, charger):
        super().__init__(hass, charger, "simulation_power_cap", "ev_charger_power_cap")
        self.entry = charger

    @property
    def available(self):
        from .energy.controls import advisory_entry
        return advisory_entry(self.hass) is not None

    @property
    def native_value(self):
        value = self.entry.options.get("simulation_max_kw", 100)
        return float(value) if value is not None else None

    async def async_set_native_value(self, value, expected_assignment=None):
        number = float(value)
        if not .1 <= number <= 100:
            raise ValueError("Out-of-range simulation charger cap")
        if expected_assignment is not None:
            from .energy.controls import _require_assignment
            _require_assignment(self.hass, self.entry.entry_id, expected_assignment)
        def update(options):
            if expected_assignment is not None:
                from .energy.controls import _require_assignment
                _require_assignment(self.hass, self.entry.entry_id, expected_assignment)
            return {**options, "simulation_max_kw": number}
        await _async_update_options(self.hass, self.entry, update)
        self.async_write_ha_state()
