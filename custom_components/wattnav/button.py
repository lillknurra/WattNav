"""User-triggered, local export of a privacy-reduced VW field inventory."""
from __future__ import annotations

import logging

from homeassistant.components import persistent_notification
from homeassistant.components.button import ButtonEntity
from homeassistant.helpers.entity import EntityCategory

from .entity import EnergyEntity
from .providers.volkswagen.field_report import write_field_report
from .energy.controls import confirm_goal, remove_goal, save_profile
from .energy.control_entities import ChargerControl
from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(hass, entry, async_add_entities):
    if entry.data.get("provider", "volkswagen") == "volkswagen":
        async_add_entities([FieldReportButton(entry.runtime_data)])
    elif entry.data.get("provider") == "easee":
        async_add_entities([
            GoalActionButton(hass, entry, action)
            for action in ("confirm", "save_profile", "remove")
        ])


class FieldReportButton(EnergyEntity, ButtonEntity):
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_icon = "mdi:file-download-outline"

    def __init__(self, coordinator):
        super().__init__(coordinator, "field_report", "Create field report")

    @property
    def available(self):
        return (
            super().available
            and self.coordinator.data is not None
            and bool(self.coordinator.data.field_inventory)
        )

    async def async_press(self):
        snapshot = self.coordinator.data
        if snapshot is None or not snapshot.field_inventory:
            return
        try:
            path = await self.hass.async_add_executor_job(
                write_field_report, self.hass.config.config_dir, snapshot
            )
        except OSError as err:
            _LOGGER.error("Could not write the WattNav field report (%s)", type(err).__name__)
            persistent_notification.async_create(
                self.hass,
                "WattNav could not save the field report in its configuration folder.",
                title="WattNav field report",
                notification_id=f"{self.coordinator.entry.entry_id}_field_report",
            )
            return
        persistent_notification.async_create(
            self.hass,
            f"Privacy-reduced field report saved to {path}. Download that file using your existing Home Assistant file access, then attach it here.",
            title="WattNav field report ready",
            notification_id=f"{self.coordinator.entry.entry_id}_field_report",
        )


class GoalActionButton(ChargerControl, ButtonEntity):
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, hass, charger, action):
        labels = {"confirm": "ev_confirm_goal", "save_profile": "ev_save_profile",
                  "remove": "ev_remove_goal"}
        super().__init__(hass, charger, action, labels[action])
        self.action = action

    @property
    def available(self):
        if self.action == "remove":
            from .energy.controls import advisory_entry
            entry = advisory_entry(self.hass)
            return bool(entry and self.charger.entry_id in entry.options.get("goals", {}))
        if self.action == "save_profile":
            from .energy.controls import advisory_entry
            return (advisory_entry(self.hass) is not None
                    and self.assignment_status == "known")
        return super().available

    async def async_press(self, expected_assignment=None):
        try:
            if self.action == "confirm":
                await confirm_goal(self.hass, self.charger, expected_assignment)
            elif self.action == "save_profile":
                await save_profile(self.hass, self.charger, expected_assignment)
            else:
                await remove_goal(self.hass, self.charger.entry_id, expected_assignment)
        except (ValueError, TypeError, KeyError):
            persistent_notification.async_create(
                self.hass,
                "WattNav could not apply this local planning change. Check the charger assignment, current connection, entered values and departure time.",
                title="WattNav planning control",
                notification_id=f"{self.charger.entry_id}_planning_control",
            )
            if expected_assignment is not None:
                raise
