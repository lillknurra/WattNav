"""User-triggered, local export of a privacy-reduced VW field inventory."""
from __future__ import annotations

import logging

from homeassistant.components import persistent_notification
from homeassistant.components.button import ButtonEntity
from homeassistant.helpers.entity import EntityCategory

from .entity import EnergyEntity
from .providers.volkswagen.field_report import write_field_report

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(hass, entry, async_add_entities):
    if entry.data.get("provider", "volkswagen") == "volkswagen":
        async_add_entities([FieldReportButton(entry.runtime_data)])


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
