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
        vw, peugeot, charger, meter, planner, resource = (Mock(), Mock(), Mock(), Mock(), Mock(), Mock())
        for coordinator in (vw, peugeot, charger, meter, planner, resource):
            coordinator.async_config_entry_first_refresh = AsyncMock()
            coordinator.close = AsyncMock()
        package = types.ModuleType("offline_wattnav_lifecycle")
        package.__path__ = [str(ROOT)]
        package.__file__ = str(ROOT / "__init__.py")
        websocket_api = types.SimpleNamespace(
            websocket_command=lambda schema: (lambda fn: fn),
            async_response=lambda fn: fn,
            async_register_command=Mock(),
        )
        frontend = types.SimpleNamespace(add_extra_js_url=Mock(), remove_extra_js_url=Mock())
        http = types.SimpleNamespace(StaticPathConfig=lambda *args: args)
        components = types.ModuleType("homeassistant.components")
        components.websocket_api = websocket_api
        helpers = types.ModuleType("homeassistant.helpers")
        helpers.entity_registry = types.SimpleNamespace(async_get=Mock())
        modules = {
            "homeassistant": types.ModuleType("homeassistant"),
            "homeassistant.auth": types.ModuleType("homeassistant.auth"),
            "homeassistant.auth.permissions": types.ModuleType("homeassistant.auth.permissions"),
            "homeassistant.auth.permissions.const": types.SimpleNamespace(POLICY_READ="read"),
            "homeassistant.components": components,
            "homeassistant.components.frontend": frontend,
            "homeassistant.components.http": http,
            "homeassistant.components.websocket_api": websocket_api,
            "homeassistant.helpers": helpers,
            "homeassistant.helpers.entity_registry": types.SimpleNamespace(async_get=Mock()),
            "probatio": types.SimpleNamespace(Required=lambda *a, **k: a[0],
                                               Optional=lambda *a, **k: a[0],
                                               In=lambda x: x),
            "homeassistant.config_entries": types.SimpleNamespace(ConfigEntry=object,
                                                                   ConfigEntryState=types.SimpleNamespace(LOADED="loaded")),
            "homeassistant.exceptions": types.SimpleNamespace(Unauthorized=Exception),
            "homeassistant.core": types.SimpleNamespace(HomeAssistant=object),
            package.__name__: package,
            package.__name__ + ".coordinator": types.SimpleNamespace(
                EnergyCoordinator=Mock(return_value=vw),
                StellantisCoordinator=Mock(return_value=peugeot),
                EaseeCoordinator=Mock(return_value=charger),
                EqualizerCoordinator=Mock(return_value=meter),
                EnergyResourceCoordinator=Mock(return_value=resource),
                EVAdvisoryCoordinator=Mock(return_value=planner),
            ),
        }
        spec = importlib.util.spec_from_file_location(package.__name__, ROOT / "__init__.py",
                                                       submodule_search_locations=[str(ROOT)])
        with patch.dict(sys.modules, modules):
            spec.loader.exec_module(package)
        assignment_store = types.SimpleNamespace(async_load=AsyncMock())
        static_paths = AsyncMock()
        config_entries = types.SimpleNamespace(async_forward_entry_setups=AsyncMock(),
                                                async_unload_platforms=AsyncMock(return_value=True))
        service_registry = types.SimpleNamespace(has_service=Mock(return_value=False),
                                                 async_register=Mock())
        hass = types.SimpleNamespace(config_entries=config_entries,
                                     data={"wattnav.vehicle_assignments": assignment_store},
                                     http=types.SimpleNamespace(async_register_static_paths=static_paths),
                                     services=service_registry)
        self.assertTrue(await package.async_setup(hass, {}))
        static_paths.assert_awaited_once()
        websocket_api.async_register_command.assert_called_once()
        service_registry.async_register.assert_called_once()
        entries = [types.SimpleNamespace(data={}, entry_id="vw"),
                   types.SimpleNamespace(data={"provider": "stellantis"}, entry_id="peugeot"),
                   types.SimpleNamespace(data={"provider": "easee"}, entry_id="charger"),
                   types.SimpleNamespace(data={"provider": "equalizer"}, entry_id="meter"),
                   types.SimpleNamespace(data={"provider": "ev_advisory"}, entry_id="planner"),
                   types.SimpleNamespace(data={"provider": "solar"}, entry_id="solar")]
        for entry, coordinator in zip(entries, (vw, peugeot, charger, meter, planner, resource)):
            self.assertTrue(await package.async_setup_entry(hass, entry))
            self.assertIs(entry.runtime_data, coordinator)
            coordinator.async_config_entry_first_refresh.assert_awaited_once()
        frontend.add_extra_js_url.assert_called_once()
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
        self.assertTrue(await package.async_unload_entry(hass, entries[5]))
        resource.close.assert_awaited_once()
        frontend.remove_extra_js_url.assert_called_once()
