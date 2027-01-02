"""One coordinator per selected vehicle; no commands and no raw data persistence."""
from datetime import timedelta
import asyncio
import logging

import aiohttp
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import DOMAIN, UPDATE_INTERVAL
from .providers.sources import effective_sources
from .providers.volkswagen.api import ApiError, AuthError, ConsentRequiredError
from .providers.volkswagen.client import Reader, make_client, new_session
from .providers.volkswagen.model import Snapshot, observed_capabilities

_LOGGER = logging.getLogger(__name__)


class EnergyCoordinator(DataUpdateCoordinator[Snapshot]):
    def __init__(self, hass, entry):
        super().__init__(hass, _LOGGER, name=DOMAIN, config_entry=entry,
                         update_interval=UPDATE_INTERVAL)
        self.entry = entry
        self.session = new_session()
        self.reader = Reader(make_client(self.session, entry.data), entry.data["vin"])
        self.failures = 0
        self.capabilities = observed_capabilities(entry.data.get("observed_telemetry", []), {})

    async def close(self):
        await self.session.close()

    async def _async_update_data(self):
        try:
            async with asyncio.timeout(90):
                data = await self.reader.refresh()
        except ConsentRequiredError:
            self.update_interval = timedelta(minutes=30)
            previous = getattr(self, "data", None)
            return Snapshot(
                "consent_required",
                readings=previous.readings if previous else {},
                dataset_time=previous.dataset_time if previous else None,
                checked_at=previous.checked_at if previous else None,
                field_inventory=previous.field_inventory if previous else (),
                field_inventory_truncated=(previous.field_inventory_truncated if previous else False),
            )
        except AuthError:
            raise ConfigEntryAuthFailed("Volkswagen authentication failed") from None
        except (ApiError, aiohttp.ClientError, TimeoutError, ValueError, TypeError, KeyError) as err:
            self.failures += 1
            status = getattr(err, "status", None)
            self.update_interval = timedelta(minutes=min(60, 15 * 2 ** min(self.failures, 2)))
            raise UpdateFailed(f"Volkswagen data unavailable (HTTP {status or 'unknown'}); retry later") from None
        self.failures = 0
        self.update_interval = UPDATE_INTERVAL
        capabilities = observed_capabilities(self.capabilities, data.readings)
        if capabilities != self.capabilities:
            self.capabilities = capabilities
            self.hass.config_entries.async_update_entry(
                self.entry, data={**self.entry.data, "observed_telemetry": sorted(capabilities)}
            )
        return data


class StellantisCoordinator(DataUpdateCoordinator[Snapshot]):
    """Read cached HA source states once per minute; never poll/wake the car."""
    def __init__(self, hass, entry):
        super().__init__(hass, _LOGGER, name="wattnav_stellantis", config_entry=entry,
                         update_interval=timedelta(minutes=1))
        self.entry = entry
        self._source_signature = None
        self.capabilities = observed_capabilities(entry.data.get("observed_telemetry", []), {})

    async def close(self):
        pass

    async def _async_update_data(self):
        from homeassistant.helpers import entity_registry as er
        from .providers.stellantis.model import read_snapshot, retain_last_known_soc

        registry = er.async_get(self.hass)
        sources = effective_sources(self.entry)
        self.capabilities &= sources.keys()
        data = read_snapshot(sources, registry.async_get,
                             self.hass.states.get, self.entry.data["source_device"])
        if getattr(self, "_source_signature", None) == sources:
            data = retain_last_known_soc(getattr(self, "data", None), data)
        self._source_signature = dict(sources)
        capabilities = observed_capabilities(self.capabilities, data.readings)
        if capabilities != self.capabilities:
            self.capabilities = capabilities
            self.hass.config_entries.async_update_entry(
                self.entry, data={**self.entry.data, "observed_telemetry": sorted(capabilities)}
            )
        return data


class EaseeCoordinator(DataUpdateCoordinator):
    """Read the selected cached states, independently of vehicle login."""
    def __init__(self, hass, entry):
        super().__init__(hass, _LOGGER, name="wattnav_easee", config_entry=entry,
                         update_interval=timedelta(seconds=30))
        self.entry = entry
        self._source_signature = None

    async def close(self):
        pass

    async def _async_update_data(self):
        from homeassistant.helpers import entity_registry as er
        from .providers.easee.model import (
            connection_diagnosis, connection_transition, read_snapshot,
            retain_last_known_connection,
            remember_disconnection, remember_connection_interruption, retain_last_known)

        sources = effective_sources(self.entry)
        snapshot = read_snapshot(sources, er.async_get(self.hass).async_get,
                                 self.hass.states.get, self.entry.data["source_device"])
        if getattr(self, "_source_signature", None) != sources:
            previous = None
            self._source_signature = dict(sources)
        else:
            previous = getattr(self, "data", None)
        snapshot = retain_last_known(previous, snapshot)
        diagnosis = connection_diagnosis(snapshot, snapshot.checked_at)
        diagnosis["source_entities"] = {
            key: sources[key] for key in ("status", "pilot", "online") if sources.get(key)
        }
        self.last_known_connection = retain_last_known_connection(
            getattr(self, "last_known_connection", None), diagnosis,
            candidate=snapshot.last_known_connection(snapshot.checked_at))
        diagnosis["last_known_connection"] = self.last_known_connection["state"]
        diagnosis["last_known_connection_observed_at"] = self.last_known_connection["observed_at"]
        prior_diagnosis = getattr(self, "connection_diagnosis", None)
        transition = connection_transition(prior_diagnosis, diagnosis, snapshot.checked_at)
        if transition is not None:
            self.connection_transition = transition
        self.connection_diagnosis = diagnosis
        for plan_entry in self.hass.config_entries.async_entries(DOMAIN):
            if plan_entry.data.get("provider") != "ev_advisory":
                continue
            plan_coordinator = getattr(plan_entry, "runtime_data", None)
            control = getattr(plan_coordinator, "control", None)
            if control is not None:
                control.async_refresh_feedback(self.entry.entry_id, snapshot)
        remember_disconnection(
            self.hass.data.setdefault("wattnav_easee_disconnect_observations", {}),
            self.entry.entry_id, snapshot)
        remember_connection_interruption(
            self.hass.data.setdefault("wattnav_easee_connection_interruptions", {}),
            self.entry.entry_id, snapshot)
        return snapshot

class EqualizerCoordinator(DataUpdateCoordinator):
    """Independent, read-only household meter observations."""
    def __init__(self, hass, entry):
        super().__init__(hass, _LOGGER, name="wattnav_equalizer", config_entry=entry,
                         update_interval=timedelta(seconds=30))
        self.entry = entry

    async def close(self):
        pass

    async def _async_update_data(self):
        from homeassistant.helpers import device_registry as dr, entity_registry as er
        from .providers.equalizer.model import read_snapshot

        return read_snapshot(effective_sources(self.entry), er.async_get(self.hass).async_get,
                             self.hass.states.get, dr.async_get(self.hass).async_get,
                             self.entry.data["source_device"])


class EnergyResourceCoordinator(DataUpdateCoordinator):
    """Read-only normalized sensors for PV, battery, and household load."""

    def __init__(self, hass, entry):
        super().__init__(hass, _LOGGER, name=f"wattnav_{entry.data['provider']}",
                         config_entry=entry, update_interval=timedelta(seconds=30))
        self.entry = entry

    async def close(self):
        pass

    async def _async_update_data(self):
        from .energy.resource import read_resource
        return read_resource(self.entry.data["provider"], self.entry.data.get("sources", {}),
                             self.hass.states)


class EVAdvisoryCoordinator(DataUpdateCoordinator):
    """One local advisory entry, independent of all provider authentication."""
    def __init__(self, hass, entry):
        super().__init__(hass, _LOGGER, name="wattnav_ev_advisory", config_entry=entry,
                         update_interval=timedelta(minutes=1))
        self.entry = entry
        from datetime import datetime, timezone
        from .energy.nordpool import NordPoolPrices
        self.nordpool = NordPoolPrices(hass, clock=lambda: datetime.now(timezone.utc))
        # Do not silently restore a prior run's session confirmations after an
        # HA restart. Keep invalidations across options-triggered reloads.
        confirmations = hass.data.setdefault("wattnav_ev_confirmations", {})
        existing = entry.options.get("goals", {})
        self.invalidated = confirmations.setdefault(entry.entry_id, {
            (key, goal["confirmed_at"]) for key, goal in existing.items()
        })
        # A source interruption and prior connection fingerprint survive
        # options-triggered coordinator reloads, but never HA restart (goals
        # are invalidated above). Keep state per goal/charger until verified.
        self.paused = hass.data.setdefault("wattnav_ev_connection_pauses", {}).setdefault(
            entry.entry_id, {})
        from .energy.easee_control import EaseePlanController
        self.control = EaseePlanController(hass, entry)

    async def close(self):
        await self.control.close()

    async def _async_update_data(self):
        from datetime import datetime, timezone
        from .energy.ev_inputs import prepare_scenario
        from .energy.ev_runtime import AdvisorySnapshot, solve

        settings = self.entry.options.get("settings", self.entry.data.get("settings", {}))
        goals = self.entry.options.get("goals", {})
        from .energy.assignment_store import get_assignment_store
        assignment_store = get_assignment_store(self.hass)
        await assignment_store.async_load()
        now = datetime.now(timezone.utc)
        try:
            # Capture HA state/provider data on the event loop; only detached
            # immutable planner inputs are passed into the executor.
            if settings["price_format"] == "nordpool":
                source = await self.nordpool.async_horizon(settings, now)
                now = source.as_of
            else:
                source = self.hass.states.get(settings["price_source"])
            prepared = prepare_scenario(self.hass.config_entries.async_entries(DOMAIN),
                                        goals, settings, source, now, self.invalidated,
                                        assignment_store.snapshot(), self.paused,
                                        self.hass.data.get("wattnav_easee_disconnect_observations", {}),
                                        self.hass.data.get("wattnav_easee_connection_interruptions", {}))
        except (ValueError, KeyError, TypeError, OverflowError):
            return AdvisorySnapshot("invalid_inputs", now)
        assignment_versions = {key: value.generation for key, value in assignment_store.snapshot().items()}
        result = await self.hass.async_add_executor_job(solve, prepared, now)
        if assignment_versions != {key: value.generation
                                   for key, value in assignment_store.snapshot().items()}:
            return AdvisorySnapshot("inputs_changed", datetime.now(timezone.utc))
        await self.control.async_set_plan(result)
        return result
