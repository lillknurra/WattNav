"""HA advisory result entities; no services, switches or commands."""
from homeassistant.components.sensor import SensorEntity, SensorDeviceClass
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.const import UnitOfEnergy, UnitOfPower
from ..const import DOMAIN


class EVPlanSensor(CoordinatorEntity, SensorEntity):
    _attr_has_entity_name = True
    # Keep the full live timeline for the dashboard while avoiding the
    # Recorder attribute-size limit on long (48-hour) plans.
    _unrecorded_attributes = frozenset({"timeline"})

    def __init__(self, coordinator, key):
        super().__init__(coordinator)
        self.key = key
        self._attr_unique_id = f"{coordinator.entry.unique_id}_{key}"
        self._attr_translation_key = f"ev_plan_{key}"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, coordinator.entry.unique_id)},
                                            name=coordinator.entry.title, manufacturer="WattNav")
        if key in {"actual_ev_power", "network_import"}:
            self._attr_device_class = SensorDeviceClass.POWER
            self._attr_native_unit_of_measurement = UnitOfPower.KILO_WATT
            self._attr_suggested_display_precision = 2
        elif key == "energy":
            self._attr_device_class = SensorDeviceClass.ENERGY
            self._attr_native_unit_of_measurement = UnitOfEnergy.KILO_WATT_HOUR
        elif key == "price_coverage":
            self._attr_native_unit_of_measurement = "%"
        elif key == "cost":
            self._attr_native_unit_of_measurement = "SEK"
        elif key == "checked":
            self._attr_device_class = SensorDeviceClass.TIMESTAMP
        elif key == "status":
            self._attr_device_class = SensorDeviceClass.ENUM
            self._attr_options = ["no_goals", "invalid_inputs", "inputs_changed", "waiting_for_prices", "partial", "simulated"]

    @property
    def native_value(self):
        data = self.coordinator.data
        if data is None:
            return None
        if self.key == "status":
            return data.status
        if self.key == "checked":
            return data.checked_at
        if self.key == "price_coverage":
            if data.result is None:
                return None
            total = data.result.usable_price_slots + data.result.missing_price_slots
            return round(100 * data.result.usable_price_slots / total, 1) if total else None
        if self.key == "actual_ev_power":
            observation = (data.site_context or {}).get("actual_ev_power", {})
            return observation.get("power_kw") if observation.get("status") in {"observed", "stale"} else None
        if self.key == "network_import":
            # prepare_scenario supplies the Equalizer context directly;
            # display_attributes nests it only on the aggregate status entity.
            observation = data.site_context or {}
            return observation.get("import_kw")
        if self.key == "status":
            return data.status
        if (data.result is None or data.result.usable_price_slots == 0
                or not (data.result.unmet_kwh
                        or any(detail.get("open_ended_asap") for detail in data.details))):
            return None
        if self.key == "energy":
            return round(sum(a.kwh for a in data.result.allocations), 3)
        return round(data.result.total_cost_sek, 2)

    @property
    def available(self):
        return super().available and self.native_value is not None

    @property
    def extra_state_attributes(self):
        data = self.coordinator.data
        if data is None:
            return {}
        if self.key == "actual_ev_power":
            observation = (data.site_context or {}).get("actual_ev_power", {})
            return {**observation, "timestamp_source": "ha_observation"}
        if self.key == "network_import":
            observation = data.site_context or {}
            return {"data_quality": observation.get("status"),
                    "observed_at": (observation.get("observed_at") or {}).get("import_kw"),
                    "timestamp_source": "ha_observation"}
        if self.key != "status":
            return {}
        from .ev_runtime import display_attributes
        return display_attributes(data)
