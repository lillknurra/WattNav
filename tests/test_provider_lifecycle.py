"""Provider selection and lifecycle regression using HA test doubles."""
import importlib.util
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import AsyncMock, Mock, patch

ROOT = Path(__file__).resolve().parents[1] / "custom_components/wattnav"


class ProviderLifecycleTests(unittest.IsolatedAsyncioTestCase):
    async def test_vw_legacy_and_peugeot_entries_are_independent(self):
        vw, peugeot, charger, meter, planner = Mock(), Mock(), Mock(), Mock(), Mock()
        for coordinator in (vw, peugeot, charger, meter, planner):
            coordinator.async_config_entry_first_refresh = AsyncMock()
            coordinator.close = AsyncMock()
        package = types.ModuleType("offline_wattnav_lifecycle")
        package.__path__ = [str(ROOT)]
        modules = {
            "homeassistant": types.ModuleType("homeassistant"),
            "homeassistant.config_entries": types.SimpleNamespace(ConfigEntry=object),
            "homeassistant.core": types.SimpleNamespace(HomeAssistant=object),
            package.__name__: package,
            package.__name__ + ".coordinator": types.SimpleNamespace(
                EnergyCoordinator=Mock(return_value=vw),
                StellantisCoordinator=Mock(return_value=peugeot),
                EaseeCoordinator=Mock(return_value=charger),
                EqualizerCoordinator=Mock(return_value=meter),
                EVAdvisoryCoordinator=Mock(return_value=planner),
            ),
        }
        spec = importlib.util.spec_from_file_location(package.__name__, ROOT / "__init__.py",
                                                       submodule_search_locations=[str(ROOT)])
        with patch.dict(sys.modules, modules):
            spec.loader.exec_module(package)
        assignment_store = types.SimpleNamespace(async_load=AsyncMock())
        config_entries = types.SimpleNamespace(async_forward_entry_setups=AsyncMock(),
                                                async_unload_platforms=AsyncMock(return_value=True))
        hass = types.SimpleNamespace(config_entries=config_entries,
                                     data={"wattnav.vehicle_assignments": assignment_store})
        entries = [types.SimpleNamespace(data={}), types.SimpleNamespace(data={"provider": "stellantis"}),
                   types.SimpleNamespace(data={"provider": "easee"}),
                   types.SimpleNamespace(data={"provider": "equalizer"}),
                   types.SimpleNamespace(data={"provider": "ev_advisory"})]
        for entry, coordinator in zip(entries, (vw, peugeot, charger, meter, planner)):
            self.assertTrue(await package.async_setup_entry(hass, entry))
            self.assertIs(entry.runtime_data, coordinator)
            coordinator.async_config_entry_first_refresh.assert_awaited_once()
        self.assertTrue(await package.async_unload_entry(hass, entries[1]))
        peugeot.close.assert_awaited_once()
        vw.close.assert_not_awaited()
        self.assertTrue(await package.async_unload_entry(hass, entries[0]))
        vw.close.assert_awaited_once()
        charger.close.assert_not_awaited()
        self.assertTrue(await package.async_unload_entry(hass, entries[2]))
        charger.close.assert_awaited_once()
        meter.close.assert_not_awaited()
        self.assertTrue(await package.async_unload_entry(hass, entries[3]))
        meter.close.assert_awaited_once()
        planner.close.assert_not_awaited()
        self.assertTrue(await package.async_unload_entry(hass, entries[4]))
        planner.close.assert_awaited_once()
