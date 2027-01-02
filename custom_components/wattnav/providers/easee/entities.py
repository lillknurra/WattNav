"""Charger device sensors, separate from vehicle telemetry and identity."""
from datetime import datetime
from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import PERCENTAGE, UnitOfEnergy, UnitOfPower, UnitOfElectricCurrent
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from ...const import DOMAIN
from ...energy.assignment_store import get_assignment_store
from .model import STATUS_VALUES, assignment_state, connection_assessment


class ChargerEntity(CoordinatorEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator, key):
        super().__init__(coordinator)
        entry = coordinator.entry
        self.key = key
        self._attr_unique_id = f"{entry.unique_id}_{key}"
        self._attr_translation_key = f"easee_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.unique_id)},
            name=entry.data["nickname"], manufacturer="Easee",
        )

    def assignment(self):
        store = get_assignment_store(self.hass)
        selected = store.assignment(self.coordinator.entry.entry_id).vehicle_id
        return assignment_state(self.hass.config_entries.async_entries(DOMAIN),
                                self.coordinator.entry, selected, store.snapshot())

    @property
    def extra_state_attributes(self):
        if self.key in {"assignment", "checked_at", "source_quality"}:
            return {}
        d = self.coordinator.data
        if d is None:
            return {}
        if self.key == "status":
            reading = d.readings.get("status")
            return {
                "data_quality": d.status_quality(),
                "source_reason": d.source_reason_for("status"),
                "observed_at": reading.observed_at.isoformat() if reading else None,
                "timestamp_source": "ha_observation",
            }
        # For derived signals show all relevant observation times, never device times.
        keys = ("status", "pilot", "online") if self.key in {"plugged", "charging"} else (self.key, "status", "online")
        attributes = {"ha_observed_at": {k: d.readings[k].observed_at.isoformat()
                                         for k in keys if k in d.readings},
                      "timestamp_source": "ha_observation"}
        if self.key in {"power_kw", "session_kwh", "equalizer_limit_a"}:
            attributes["data_quality"] = d.quality_for(self.key)
            attributes["source_reason"] = d.source_reason_for(self.key)
            reading = d.readings.get(self.key)
            attributes["observed_at"] = reading.observed_at.isoformat() if reading else None
        return attributes


class ChargerSensor(ChargerEntity, SensorEntity):
    def __init__(self, coordinator, key):
        super().__init__(coordinator, key)
        if key == "power_kw":
            self._attr_device_class = SensorDeviceClass.POWER
            self._attr_native_unit_of_measurement = UnitOfPower.KILO_WATT
            self._attr_state_class = SensorStateClass.MEASUREMENT
        elif key == "equalizer_limit_a":
            self._attr_device_class = SensorDeviceClass.CURRENT
            self._attr_native_unit_of_measurement = UnitOfElectricCurrent.AMPERE
            self._attr_entity_category = EntityCategory.DIAGNOSTIC
        elif key == "session_kwh":
            self._attr_device_class = SensorDeviceClass.ENERGY
            self._attr_native_unit_of_measurement = UnitOfEnergy.KILO_WATT_HOUR
        elif key in {"status", "assignment", "source_quality", "connection_diagnosis"}:
            self._attr_device_class = SensorDeviceClass.ENUM
            self._attr_options = {
                "status": sorted(STATUS_VALUES | {"unknown"}),
                "assignment": ["unassigned", "guest", "known", "conflict", "missing_vehicle"],
                "source_quality": ["observed", "unavailable", "offline"],
                "connection_diagnosis": ["connected", "disconnected", "unknown"],
            }[key]
            if key in {"source_quality", "connection_diagnosis"}:
                self._attr_entity_category = EntityCategory.DIAGNOSTIC
        elif key == "checked_at":
            self._attr_device_class = SensorDeviceClass.TIMESTAMP
            self._attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def native_value(self):
        if self.key == "assignment":
            return self.assignment()[0]
        d = self.coordinator.data
        if d is None:
            return None
        if self.key == "checked_at":
            return d.checked_at
        if self.key == "source_quality":
            return d.quality()
        if self.key == "connection_diagnosis":
            diagnosis = getattr(self.coordinator, "connection_diagnosis", None)
            return diagnosis.get("state", "unknown") if diagnosis else "unknown"
        if self.key == "status":
            reading = d.readings.get("status")
            quality = d.status_quality()
            if quality == "offline":
                return "offline"
            if quality == "missing":
                return "unknown"
            return reading.value if reading and quality in {"observed", "stale"} else None
        if self.key in {"power_kw", "session_kwh", "equalizer_limit_a"}:
            return d.latest_value(self.key)
        return d.signal(self.key)

    @property
    def extra_state_attributes(self):
        if self.key == "connection_diagnosis":
            diagnosis = getattr(self.coordinator, "connection_diagnosis", None) or {}
            return {
                "reason": diagnosis.get("reason", "snapshot_missing"),
                "charger_status": diagnosis.get("charger_status"),
                "source_entities": diagnosis.get("source_entities", {}),
                "source_reasons": diagnosis.get("source_reasons", {}),
                "source_observed_at": diagnosis.get("source_observed_at", {}),
                "last_known_connection": diagnosis.get("last_known_connection", "unknown"),
                "last_known_connection_observed_at":
                    diagnosis.get("last_known_connection_observed_at", {}),
                "last_transition": getattr(self.coordinator, "connection_transition", None),
                "retention": "runtime_only",
            }
        if self.key == "assignment":
            return {"vehicle": self.assignment()[1], "identity_confirmed": False}
        if self.key == "plugged":
            d = self.coordinator.data
            attributes = super().extra_state_attributes
            if d is not None:
                retained = getattr(self.coordinator, "last_known_connection", {})
                attributes = {**attributes,
                              "last_known_connection": retained.get("state", "unknown"),
                              "last_known_connection_observed_at": retained.get("observed_at", {})}
            return attributes
        return super().extra_state_attributes

    @property
    def available(self):
        return super().available and self.native_value is not None


class ChargerControlSensor(ChargerEntity, SensorEntity):
    """Separate command evidence from Easee's observed charger state."""

    def __init__(self, coordinator):
        super().__init__(coordinator, "control_state")
        self._attr_device_class = SensorDeviceClass.ENUM
        self._attr_entity_category = EntityCategory.DIAGNOSTIC
        self._attr_options = [
            "disabled", "not_configured", "action_missing", "waiting_for_plan", "request_sent",
            "start_observed", "stop_observed", "feedback_unknown",
            "feedback_unconfirmed", "feedback_mismatch", "charger_disconnected",
            "command_failed", "action_invalid",
            "target_unavailable",
        ]

    @property
    def native_value(self):
        from ...energy.easee_control import CONTROL_ENABLED, CONTROL_STATE_DATA

        plan = next((entry for entry in self.hass.config_entries.async_entries(DOMAIN)
                     if entry.data.get("provider") == "ev_advisory"), None)
        if plan is None or plan.options.get(CONTROL_ENABLED, False) is not True:
            return "disabled"
        actions = self.coordinator.entry.options.get("control_actions", {})
        if not isinstance(actions, dict) or not actions.get("start") or not actions.get("stop"):
            return "not_configured"
        return self.hass.data.get(CONTROL_STATE_DATA, {}).get(
            self.coordinator.entry.entry_id, {}).get("status", "waiting_for_plan")

    @property
    def extra_state_attributes(self):
        from ...energy.easee_control import CONTROL_STATE_DATA

        state = self.hass.data.get(CONTROL_STATE_DATA, {}).get(
            self.coordinator.entry.entry_id, {})
        return {key: state.get(key) for key in ("desired", "observed", "requested_at")}

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        from ...energy.easee_control import CONTROL_STATE_ENTITIES

        self.hass.data.setdefault(CONTROL_STATE_ENTITIES, {}).setdefault(
            self.coordinator.entry.entry_id, []).append(self)

    async def async_will_remove_from_hass(self):
        from ...energy.easee_control import CONTROL_STATE_ENTITIES

        entities = self.hass.data.get(CONTROL_STATE_ENTITIES, {}).get(
            self.coordinator.entry.entry_id, [])
        if self in entities:
            entities.remove(self)
        await super().async_will_remove_from_hass()

    @property
    def available(self):
        return super().available and self.native_value is not None


class ChargerSignal(ChargerEntity, BinarySensorEntity):
    def __init__(self, coordinator, key):
        super().__init__(coordinator, key)
        self._attr_device_class = {
            "plugged": BinarySensorDeviceClass.PLUG,
            "charging": BinarySensorDeviceClass.BATTERY_CHARGING,
        }[key]
        self._plan_coordinator = None
        self._plan_remove = None
        self._unloaded_plan_coordinator = None

    @property
    def is_on(self):
        d = self.coordinator.data
        if self.key != "plugged":
            return d.signal(self.key) if d else None

        # A previously confirmed plan is only a display continuity aid. It
        # must not suppress a new live charger observation when a cable is
        # plugged in after the last plan confirmation. Prefer current source
        # evidence (including an explicit disconnection) before consulting the
        # plan's retained connection state.
        if d is not None:
            live_state = connection_assessment(
                d, allow_status_only=True)
            if live_state != "unknown":
                return True if live_state == "connected" else False

        # The coordinator retains a source-scoped last-known classification
        # when only age or temporary source unavailability prevents a live
        # assessment. Show that status without a timeout on the default card;
        # this fallback is intentionally not used by Easee control gates.
        retained = getattr(self.coordinator, "last_known_connection", None)
        if isinstance(retained, dict) and retained.get("state") in {"connected", "disconnected"}:
            return retained["state"] == "connected"

        # The plan may preserve an already-confirmed connection through an
        # observation gap. Use that result only for the same charger and the
        # exact current assignment revision. Planning itself consumes only the
        # raw snapshot, so this presentation fallback cannot feed back into it.
        charger_id = self.coordinator.entry.entry_id
        assignment = get_assignment_store(self.hass).assignment(charger_id)
        continuity = None
        disconnect_observed = False
        interruption_observed = False
        disconnect_at = self.hass.data.get("wattnav_easee_disconnect_observations", {}).get(charger_id)
        interruption = self.hass.data.get("wattnav_easee_connection_interruptions", {}).get(charger_id)
        entries = self.hass.config_entries.async_entries(DOMAIN)
        for entry in entries:
            if entry.data.get("provider") != "ev_advisory":
                continue
            plan_coordinator = getattr(entry, "runtime_data", None)
            if plan_coordinator is self._unloaded_plan_coordinator:
                continue
            if getattr(plan_coordinator, "last_update_success", False) is not True:
                continue
            plan = getattr(plan_coordinator, "data", None)
            for detail in getattr(plan, "details", ()) if plan is not None else ():
                if detail.get("charger_id") != charger_id:
                    continue
                continuity = {**detail, "state": detail.get("connection_state")}
                confirmed_at = detail.get("confirmed_at")
                if disconnect_at is not None and isinstance(confirmed_at, str):
                    try:
                        disconnect_observed = disconnect_at > datetime.fromisoformat(
                            confirmed_at.replace("Z", "+00:00"))
                    except ValueError:
                        disconnect_observed = True
                if isinstance(interruption, dict) and isinstance(confirmed_at, str):
                    try:
                        interruption_observed = interruption["at"] > datetime.fromisoformat(
                            confirmed_at.replace("Z", "+00:00"))
                    except (KeyError, TypeError, ValueError):
                        interruption_observed = True
                break
            if continuity is not None:
                break

        state = connection_assessment(
            d, charger_id=charger_id, assignment_id=assignment.vehicle_id,
            assignment_generation=assignment.generation, continuity=continuity,
            observed_disconnected=disconnect_observed,
            observed_interrupted=interruption_observed,
            allow_status_only=continuity is None)
        return True if state == "connected" else False if state == "disconnected" else None

    @property
    def available(self):
        return super().available and self.is_on is not None

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        if self.key == "plugged":
            self.hass.data.setdefault(f"{DOMAIN}.charger_signal_entities", {}).setdefault(
                self.coordinator.entry.entry_id, []).append(self)
            self._attach_plan_listener()

    async def async_will_remove_from_hass(self):
        entities = self.hass.data.get(f"{DOMAIN}.charger_signal_entities", {}).get(
            self.coordinator.entry.entry_id, [])
        if self in entities:
            entities.remove(self)
        if self._plan_remove:
            self._plan_remove()
            self._plan_remove = None
            self._plan_coordinator = None
        await super().async_will_remove_from_hass()

    def _attach_plan_listener(self):
        plan_coordinator = next((
            getattr(entry, "runtime_data", None)
            for entry in self.hass.config_entries.async_entries(DOMAIN)
            if entry.data.get("provider") == "ev_advisory"
            and getattr(entry, "runtime_data", None) is not None
        ), None)
        if plan_coordinator is self._unloaded_plan_coordinator:
            plan_coordinator = None
        if plan_coordinator is self._plan_coordinator:
            return
        if plan_coordinator is not self._unloaded_plan_coordinator:
            self._unloaded_plan_coordinator = None
        if self._plan_remove:
            self._plan_remove()
            self._plan_remove = None
        self._plan_coordinator = plan_coordinator
        if plan_coordinator is not None:
            self._plan_remove = plan_coordinator.async_add_listener(self._handle_plan_update)

    def _handle_plan_update(self):
        self.async_write_ha_state()

    def _handle_plan_unloaded(self, plan_coordinator):
        if plan_coordinator is not self._plan_coordinator:
            return
        if self._plan_remove:
            self._plan_remove()
        self._plan_remove = None
        self._plan_coordinator = None
        self._unloaded_plan_coordinator = plan_coordinator
        self.async_write_ha_state()


class AssignedVehicleSoc(ChargerEntity, SensorEntity):
    """Fresh SOC for the manually assigned vehicle; assignment is not identity."""

    _attr_device_class = SensorDeviceClass.BATTERY
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator):
        super().__init__(coordinator, "assigned_vehicle_soc")
        self._vehicle_remove = None

    def _vehicle_entry(self):
        from .model import vehicle_entries
        assignment = get_assignment_store(self.hass).assignment(self.coordinator.entry.entry_id)
        return vehicle_entries(self.hass.config_entries.async_entries(DOMAIN)).get(assignment.vehicle_id)

    def _reading(self):
        entry = self._vehicle_entry()
        snapshot = getattr(getattr(entry, "runtime_data", None), "data", None) if entry else None
        return snapshot.readings.get("soc") if snapshot else None

    @property
    def native_value(self):
        from datetime import datetime, timezone
        reading = self._reading()
        if reading is None or reading.quality(datetime.now(timezone.utc)) in {
                "ambiguous", "invalid_timestamp", "missing"}:
            return None
        return reading.value

    @property
    def available(self):
        return self.native_value is not None

    @property
    def extra_state_attributes(self):
        from datetime import datetime, timezone
        assignment = get_assignment_store(self.hass).assignment(self.coordinator.entry.entry_id)
        reading = self._reading()
        entry = self._vehicle_entry()
        now = datetime.now(timezone.utc)
        return {
            "wattnav_assignment_id": assignment.vehicle_id,
            "wattnav_assignment_generation": assignment.generation,
            "data_quality": reading.quality(now) if reading else "missing",
            "measured_at": reading.measured_at.isoformat() if reading and reading.measured_at else None,
            "observed_at": reading.observed_at.isoformat() if reading and reading.observed_at else None,
            "reported_at": reading.reported_at.isoformat() if reading and reading.reported_at else None,
            "timestamp_source": reading.source if reading else None,
            "manual_assignment_only": True,
            "identity_confirmed": False,
            "assigned_vehicle_available": entry is not None,
        }

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        self.hass.data.setdefault(f"{DOMAIN}.assignment_soc_entities", {}).setdefault(
            self.coordinator.entry.entry_id, []).append(self)
        self._attach_vehicle_listener()

    def _handle_coordinator_update(self):
        self._attach_vehicle_listener()
        super()._handle_coordinator_update()

    async def async_will_remove_from_hass(self):
        entities = self.hass.data.get(f"{DOMAIN}.assignment_soc_entities", {}).get(
            self.coordinator.entry.entry_id, [])
        if self in entities:
            entities.remove(self)
        if self._vehicle_remove:
            self._vehicle_remove()
            self._vehicle_remove = None
        await super().async_will_remove_from_hass()

    def _attach_vehicle_listener(self):
        if self._vehicle_remove:
            self._vehicle_remove()
            self._vehicle_remove = None
        entry = self._vehicle_entry()
        coordinator = getattr(entry, "runtime_data", None) if entry else None
        if coordinator:
            self._vehicle_remove = coordinator.async_add_listener(self._handle_vehicle_update)

    def _handle_vehicle_update(self):
        self._attach_vehicle_listener()
        self.async_write_ha_state()
