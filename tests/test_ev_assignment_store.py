"""Verify assignment persistence and concurrency with synthetic config entries."""
import asyncio
from copy import deepcopy
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1] / "custom_components/wattnav"
package = types.ModuleType("offline_wattnav_assignment_store")
package.__path__ = [str(ROOT)]
sys.modules[package.__name__] = package

from offline_wattnav_assignment_store.energy.assignment_store import (
    Assignment, AssignmentStore, get_assignment_store,
)


def charger(key, vehicle=None, disabled=False):
    return types.SimpleNamespace(
        entry_id=key, data={"provider": "easee"},
        options={} if vehicle is None else {"assignment": vehicle},
        disabled_by="user" if disabled else None,
    )


def car(key, provider="volkswagen", disabled=False):
    return types.SimpleNamespace(
        entry_id=key, data={"provider": provider}, options={},
        disabled_by="user" if disabled else None,
    )


class MemoryStorage:
    """Deliberately yields during a save, just as a disk writer can."""

    def __init__(self):
        self.data = None
        self.loads = 0
        self.saves = 0
        self.error = None
        self.started = asyncio.Event()
        self.continue_save = asyncio.Event()
        self.continue_save.set()

    async def async_load(self):
        self.loads += 1
        return deepcopy(self.data)

    async def async_save(self, data):
        self.saves += 1
        self.started.set()
        await self.continue_save.wait()
        if self.error is not None:
            raise self.error
        self.data = deepcopy(data)


class AssignmentStoreTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.entries = [
            charger("charger-a", "car-one"),
            charger("charger-b", "car-two"),
            charger("charger-c"),
            car("car-one"),
            car("car-two", "stellantis"),
            car("car-three"),
        ]
        self.storage = MemoryStorage()
        self.store = AssignmentStore(self.storage, lambda: self.entries)

    async def test_home_assistant_uses_one_private_atomic_store_without_eager_io(self):
        hass = types.SimpleNamespace(
            data={}, config_entries=types.SimpleNamespace(async_entries=lambda _: self.entries),
        )
        storage = types.ModuleType("homeassistant.helpers.storage")
        storage.Store = Mock(return_value=self.storage)
        with patch.dict(sys.modules, {"homeassistant.helpers.storage": storage}):
            first = get_assignment_store(hass)
            self.assertIs(get_assignment_store(hass), first)
        storage.Store.assert_called_once_with(hass, 1, "wattnav.vehicle_assignments",
                                             private=True, atomic_writes=True)
        self.assertEqual(self.storage.loads, 0)
        await first.async_load()
        self.assertEqual(first.assignment("charger-a"), Assignment("car-one"))

    async def test_v032_assignments_are_read_without_saving_and_persisted_after_change(self):
        await asyncio.gather(self.store.async_load(), self.store.async_load())
        self.assertEqual(self.storage.loads, 1)
        self.assertEqual(self.storage.saves, 0)
        self.assertEqual(self.store.snapshot(), {
            "charger-a": Assignment("car-one"),
            "charger-b": Assignment("car-two"),
            "charger-c": Assignment(),
        })

        await self.store.async_assign("charger-c", "car-three")
        # A stale legacy value must not override the migrated map on restart.
        self.entries[0].options["assignment"] = "guest"
        restarted = AssignmentStore(self.storage, lambda: self.entries)
        await restarted.async_load()
        self.assertEqual(restarted.assignment("charger-a"), Assignment("car-one"))
        self.assertEqual(restarted.assignment("charger-c"), Assignment("car-three", 1))
        # A newly configured charger still has a legacy/unassigned seed.
        self.entries.append(charger("charger-d", "guest"))
        self.assertEqual(restarted.assignment("charger-d"), Assignment("guest"))
        detached = restarted.snapshot()
        detached.clear()
        self.assertEqual(len(restarted.snapshot()), 4)

    async def test_swap_moves_both_known_vehicles_without_overwriting_other_options(self):
        self.entries[0].options["charger_max_kw"] = 4
        self.entries[1].options["charger_max_kw"] = 7
        changed = await self.store.async_assign("charger-a", "car-two")
        self.assertEqual(changed, {"charger-a", "charger-b"})
        self.assertEqual(self.store.assignment("charger-a"), Assignment("car-two", 1))
        self.assertEqual(self.store.assignment("charger-b"), Assignment("car-one", 1))
        self.assertEqual(self.store.assignment("charger-c"), Assignment())
        self.assertEqual(self.entries[0].options["charger_max_kw"], 4)
        self.assertEqual(self.entries[1].options["charger_max_kw"], 7)
        self.assertEqual(self.storage.saves, 1)
        self.assertEqual(self.storage.data["assignments"]["charger-b"], {
            "vehicle_id": "car-one", "generation": 1,
        })

    async def test_move_to_unassigned_or_guest_does_not_transfer_guest(self):
        for original in ("unassigned", "guest"):
            with self.subTest(original=original):
                self.entries[2].options["assignment"] = original
                store = AssignmentStore(MemoryStorage(), lambda: self.entries)
                self.assertEqual(await store.async_assign("charger-c", "car-one"),
                                 {"charger-a", "charger-c"})
                self.assertEqual(store.assignment("charger-a"), Assignment("unassigned", 1))
                self.assertEqual(store.assignment("charger-c"), Assignment("car-one", 1))

    async def test_guest_and_unassigned_can_repeat_and_noop_keeps_generation(self):
        self.assertEqual(await self.store.async_assign("charger-a", "guest"), {"charger-a"})
        self.assertEqual(await self.store.async_assign("charger-b", "guest"), {"charger-b"})
        self.assertEqual(await self.store.async_assign("charger-a", "guest"), set())
        self.assertEqual(self.store.assignment("charger-a"), Assignment("guest", 1))
        self.assertEqual(await self.store.async_assign("charger-a", "unassigned"), {"charger-a"})
        self.assertEqual(self.store.assignment("charger-a"), Assignment("unassigned", 2))
        self.assertEqual(self.storage.saves, 3)

    async def test_unknown_disabled_and_non_vehicle_ids_are_rejected(self):
        self.entries.extend([
            car("disabled-car", disabled=True), charger("disabled-charger", disabled=True),
            types.SimpleNamespace(entry_id="meter", data={"provider": "equalizer"}, options={}),
        ])
        for charger_id, selection in (
            ("charger-a", "missing"), ("charger-a", "disabled-car"), ("charger-a", "meter"),
            ("charger-a", None), ("disabled-charger", "guest"), ("meter", "guest"),
        ):
            with self.subTest(charger=charger_id, selection=selection), self.assertRaises(ValueError):
                await self.store.async_assign(charger_id, selection)
        self.assertEqual(self.storage.saves, 0)
        self.assertEqual(self.store.assignment("charger-a"), Assignment("car-one"))

    async def test_disabled_charger_still_reserves_existing_vehicle(self):
        self.entries[0].disabled_by = "user"
        changed = await self.store.async_assign("charger-c", "car-one")
        self.assertEqual(changed, {"charger-a", "charger-c"})
        self.assertEqual(self.store.assignment("charger-a"), Assignment("unassigned", 1))

    async def test_concurrent_assignments_serialize_and_readers_see_only_full_snapshots(self):
        await self.store.async_load()
        before = self.store.snapshot()
        self.storage.continue_save.clear()
        first = asyncio.create_task(self.store.async_assign("charger-c", "car-one"))
        await self.storage.started.wait()
        try:
            second = asyncio.create_task(self.store.async_assign("charger-b", "car-one"))
            # Run the caller and its shielded transaction to the lock.
            await asyncio.sleep(0)
            await asyncio.sleep(0)
            self.assertEqual(self.storage.saves, 1)
            self.assertEqual(self.store.snapshot(), before)
        finally:
            self.storage.continue_save.set()
        self.assertEqual(await first, {"charger-a", "charger-c"})
        self.assertEqual(await second, {"charger-b", "charger-c"})
        self.assertEqual(self.store.snapshot(), {
            "charger-a": Assignment("unassigned", 1),
            "charger-b": Assignment("car-one", 1),
            "charger-c": Assignment("car-two", 2),
        })

    async def test_save_failure_neither_publishes_swap_nor_increments_generations(self):
        await self.store.async_assign("charger-c", "car-three")
        before = self.store.snapshot()
        persisted = deepcopy(self.storage.data)
        self.storage.error = OSError("synthetic write failure")
        with self.assertRaises(OSError):
            await self.store.async_assign("charger-a", "car-two")
        self.assertEqual(self.store.snapshot(), before)
        self.assertEqual(self.storage.data, persisted)
        self.storage.error = None
        await self.store.async_assign("charger-a", "car-two")
        self.assertEqual(self.store.assignment("charger-a"), Assignment("car-two", 1))

    async def test_cancellation_during_save_keeps_swap_complete_and_serialized(self):
        await self.store.async_load()
        self.storage.continue_save.clear()
        first = asyncio.create_task(self.store.async_assign("charger-a", "car-two"))
        await self.storage.started.wait()
        try:
            first.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await first
            second = asyncio.create_task(self.store.async_assign("charger-a", "car-one"))
            await asyncio.sleep(0)
            await asyncio.sleep(0)
            self.assertEqual(self.store.assignment("charger-a"), Assignment("car-one"))
            self.assertEqual(self.storage.saves, 1)
        finally:
            self.storage.continue_save.set()
        self.assertEqual(await second, {"charger-a", "charger-b"})
        self.assertEqual(self.store.assignment("charger-a"), Assignment("car-one", 2))
        self.assertEqual(self.store.assignment("charger-b"), Assignment("car-two", 2))

    async def test_legacy_conflict_cannot_be_saved_unresolved(self):
        self.entries[1].options["assignment"] = "car-one"
        await self.store.async_load()
        with self.assertRaises(ValueError):
            await self.store.async_assign("charger-c", "car-three")
        self.assertEqual(self.storage.saves, 0)
        await self.store.async_assign("charger-b", "unassigned")
        await self.store.async_assign("charger-c", "car-three")
        self.assertEqual(self.store.assignment("charger-a"), Assignment("car-one"))

    async def test_invalid_persisted_map_is_not_replaced_with_legacy_assignments(self):
        self.storage.data = {"assignments": {
            "charger-a": {"vehicle_id": "car-one", "generation": 2},
            "charger-b": {"vehicle_id": "car-one", "generation": 3},
        }}
        with self.assertRaises(ValueError):
            await self.store.async_assign("charger-a", "guest")
        self.assertEqual(self.storage.saves, 0)
        with self.assertRaises(RuntimeError):
            self.store.snapshot()

    async def test_generations_persist_through_assignment_aba_and_restart(self):
        original = Assignment("car-one")
        await self.store.async_assign("charger-a", "car-two")
        restarted = AssignmentStore(self.storage, lambda: self.entries)
        await restarted.async_assign("charger-a", "car-one")
        self.assertEqual(restarted.assignment("charger-a"), Assignment(original.vehicle_id, 2))
        self.assertNotEqual(restarted.assignment("charger-a"), original)
        self.assertEqual(restarted.assignment("charger-b"), Assignment("car-two", 2))


if __name__ == "__main__":
    unittest.main()
