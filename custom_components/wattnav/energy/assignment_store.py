"""Atomic local intent for vehicle-to-charger assignments; no device writes."""
from __future__ import annotations

import asyncio
from dataclasses import dataclass

from ..const import DOMAIN
from ..providers.easee.model import ASSIGNMENT_GUEST, ASSIGNMENT_NONE, vehicle_entries

_LOCAL_CHOICES = {ASSIGNMENT_NONE, ASSIGNMENT_GUEST}
_STORE_KEY = f"{DOMAIN}.vehicle_assignments"


@dataclass(frozen=True)
class Assignment:
    """Local selection and a charger-local authorization revision."""

    vehicle_id: str = ASSIGNMENT_NONE
    generation: int = 0


class AssignmentStore:
    """Load v0.3.2 options on demand and persist one whole assignment map."""

    def __init__(self, storage, entries):
        self._storage = storage
        self._entries = entries
        self._lock = asyncio.Lock()
        self._assignments: dict[str, Assignment] | None = None

    async def async_load(self) -> None:
        async with self._lock:
            await self._async_load_locked()

    async def _async_load_locked(self) -> None:
        if self._assignments is not None:
            return
        saved = await self._storage.async_load()
        assignments = {}
        if saved is not None:
            if not isinstance(saved, dict) or not isinstance(saved.get("assignments"), dict):
                raise ValueError("Invalid stored charger assignments")
            for charger_id, data in saved["assignments"].items():
                if not isinstance(charger_id, str) or not isinstance(data, dict):
                    raise ValueError("Invalid stored charger assignment")
                vehicle_id = data.get("vehicle_id")
                generation = data.get("generation")
                if (not isinstance(vehicle_id, str) or not vehicle_id
                        or type(generation) is not int or generation < 0):
                    raise ValueError("Invalid stored charger assignment")
                assignments[charger_id] = Assignment(vehicle_id, generation)
            self._validate_unique(assignments)
        self._assignments = assignments

    def snapshot(self) -> dict[str, Assignment]:
        """Return a detached view of current chargers, including disabled ones."""
        return self._snapshot(self._entries())

    def _snapshot(self, entries) -> dict[str, Assignment]:
        if self._assignments is None:
            raise RuntimeError("Load charger assignments before reading")
        snapshot = {}
        for entry in entries:
            if entry.data.get("provider") != "easee":
                continue
            if entry.entry_id in self._assignments:
                snapshot[entry.entry_id] = self._assignments[entry.entry_id]
            else:
                legacy = entry.options.get("assignment")
                snapshot[entry.entry_id] = Assignment(
                    legacy if isinstance(legacy, str) and legacy else ASSIGNMENT_NONE)
        return snapshot

    def assignment(self, charger_id: str) -> Assignment:
        return self.snapshot().get(charger_id, Assignment())

    async def async_assign(self, charger_id: str, selection: str) -> frozenset[str]:
        """Apply one swap/move and return the set of affected charger IDs.

        Once submitted, a transaction finishes or fails independently of
        caller cancellation. It retains the lock until persistence and
        publication finish, so subsequent writers cannot race that save.
        """
        task = asyncio.create_task(self._async_assign_locked(charger_id, selection))
        try:
            return await asyncio.shield(task)
        except asyncio.CancelledError:
            # The transaction may still fail; retrieve that exception even
            # though the original caller is no longer waiting for a result.
            task.add_done_callback(self._consume_cancelled_result)
            raise

    @staticmethod
    def _consume_cancelled_result(task: asyncio.Task) -> None:
        if not task.cancelled():
            task.exception()

    async def _async_assign_locked(self, charger_id: str, selection: str) -> frozenset[str]:
        async with self._lock:
            await self._async_load_locked()
            entries = tuple(self._entries())
            if not isinstance(charger_id, str) or not any(
                entry.entry_id == charger_id
                and entry.data.get("provider") == "easee"
                and not getattr(entry, "disabled_by", None)
                for entry in entries
            ):
                raise ValueError("Unknown or disabled charger")
            vehicles = vehicle_entries(entries)
            if not isinstance(selection, str) or (selection not in _LOCAL_CHOICES and selection not in vehicles):
                raise ValueError("Unknown or disabled vehicle")

            updated = self._snapshot(entries)
            previous = updated[charger_id]
            if selection == previous.vehicle_id:
                self._validate_unique(updated)
                return frozenset()

            changed = {charger_id}
            updated[charger_id] = Assignment(selection, previous.generation + 1)
            if selection not in _LOCAL_CHOICES:
                owners = [key for key, value in updated.items()
                          if key != charger_id and value.vehicle_id == selection]
                if len(owners) > 1:
                    raise ValueError("Resolve conflicting legacy charger assignments")
                if owners:
                    owner = owners[0]
                    replacement = previous.vehicle_id if previous.vehicle_id in vehicles else ASSIGNMENT_NONE
                    updated[owner] = Assignment(replacement, updated[owner].generation + 1)
                    changed.add(owner)

            self._validate_unique(updated)
            await self._storage.async_save({"assignments": {
                key: {"vehicle_id": value.vehicle_id, "generation": value.generation}
                for key, value in updated.items()
            }})
            self._assignments = updated
            return frozenset(changed)

    @staticmethod
    def _validate_unique(assignments: dict[str, Assignment]) -> None:
        named = [value.vehicle_id for value in assignments.values()
                 if value.vehicle_id not in _LOCAL_CHOICES]
        if len(named) != len(set(named)):
            raise ValueError("Conflicting charger assignments")


def get_assignment_store(hass) -> AssignmentStore:
    """Share one HA Store and lock across all WattNav config entries."""
    store = hass.data.get(_STORE_KEY)
    if store is None:
        from homeassistant.helpers.storage import Store

        store = AssignmentStore(
            Store(hass, 1, _STORE_KEY, private=True, atomic_writes=True),
            lambda: hass.config_entries.async_entries(DOMAIN),
        )
        hass.data[_STORE_KEY] = store
    return store
