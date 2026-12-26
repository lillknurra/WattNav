import asyncio
import io
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys
import unittest
from unittest.mock import AsyncMock
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "custom_components/wattnav/providers"))
sys.path.insert(0, str(ROOT / "tools"))

from volkswagen.api import ApiError, ConsentRequiredError, EudaApiClient, _assert_vw_url
from volkswagen.client import Reader, request_identifier, created_on
from volkswagen.model import Reading, merge_readings, parse_payload, resolve, timestamp, inspect_field_inventory
from volkswagen.field_report import build_field_report, write_field_report
from vw_request_probe import analyze

VIN = "WVWZZZ1KZAW000001"
SOC = "506cb83e-f99f-3af3-bbeb-0429b69a78d9"
START_SOC = "7bddd5e7-43a4-3878-bd63-9502782f77a5"
NOW = datetime.now(timezone.utc).replace(microsecond=0)
PAYLOAD = {"vin":VIN, "Data":[
    {"key":SOC,"dataFieldName":"battery_state_report.soc","value":"61","timestampUtc":NOW.isoformat()},
    {"key":START_SOC,"dataFieldName":"battery_state_report.soc","value":"20","timestampUtc":NOW.isoformat()},
    {"key":"aa839791-9aaa-3d6f-8a73-f7d32f649e9c","value":"PLUG_CONNECTION_STATE_CONNECTED","timestampUtc":NOW.isoformat()},
    {"key":"0811aa96-26d8-3d5f-8bd7-77be06612d85","value":"CHARGE_STATE_CHARGING_HV_BATTERY","timestampUtc":NOW.isoformat()},
    {"key":"sensitive","dataFieldName":"latitude","value":"55.11111"},
]}


def make_zip(payload):
    output=io.BytesIO()
    with zipfile.ZipFile(output,"w",compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr("data.json",json.dumps(payload))
    return output.getvalue()


class ReleaseMetadataTests(unittest.TestCase):
    def test_manifest_diagnostics_and_changelog_versions_match(self):
        manifest = json.loads((ROOT / "custom_components/wattnav/manifest.json").read_text())
        diagnostics = (ROOT / "custom_components/wattnav/diagnostics.py").read_text()
        changelog = (ROOT / "CHANGELOG.md").read_text()
        version = manifest["version"]
        self.assertIn(f'"version": "{version}"', diagnostics)
        self.assertTrue(changelog.splitlines()[2].startswith(f"## {version} - "))


class ModelTests(unittest.TestCase):
    def test_field_report_is_specific_and_redacted(self):
        inventory, truncated = inspect_field_inventory(PAYLOAD)
        snapshot = type("Snapshot", (), {
            "status": "data_received",
            "field_inventory": inventory,
            "field_inventory_truncated": truncated,
        })()
        report = build_field_report(snapshot)
        result = json.dumps(report)
        self.assertIn(SOC, result)
        self.assertIn("battery_state_report.soc", result)
        self.assertIn("charge_state_charging_hv_battery", result)
        self.assertIn("plug_connection_state_connected", result)
        self.assertNotIn(VIN, result)
        self.assertNotIn("55.11111", result)
        self.assertNotIn(NOW.isoformat(), result)
        self.assertNotIn("latitude", result)
        self.assertNotIn("sensitive", result)
        self.assertNotIn('"61"', result)
        self.assertFalse(truncated)

    def test_field_report_writer_creates_local_file(self):
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as directory:
            inventory, truncated = inspect_field_inventory(PAYLOAD)
            snapshot = type("Snapshot", (), {
                "status": "data_received",
                "field_inventory": inventory,
                "field_inventory_truncated": truncated,
            })()
            path = write_field_report(directory, snapshot)
            content = Path(path).read_text(encoding="utf-8")
            self.assertTrue(path.endswith("/wattnav/field_report.json"))
            self.assertIn("charge_state_charging_hv_battery", content)
            self.assertNotIn(VIN, content)
            self.assertNotIn("55.11111", content)

    def test_field_report_normalizes_ranges_and_keeps_only_unit_token(self):
        data = {"Data": [
            {"key": "0a14579b-cf62-39b6-9bba-e333abcde58b",
             "dataFieldName": "battery_state_report.cruising_ranges.[0].range",
             "value": "200", "timestampUtc": NOW.isoformat()},
            {"key": "59f4681b-6df3-30b1-99e0-2d959d60fdfd",
             "dataFieldName": "battery_state_report.cruising_ranges.[0].unit",
             "value": "RANGE_UNIT_KM", "timestampUtc": NOW.isoformat()},
        ]}
        inventory, _ = inspect_field_inventory(data)
        snapshot = type("Snapshot", (), {
            "status": "data_received",
            "field_inventory": inventory,
            "field_inventory_truncated": False,
        })()
        result = json.dumps(build_field_report(snapshot))
        self.assertIn("battery_state_report.cruising_ranges.[*].range", result)
        self.assertIn("battery_state_report.cruising_ranges.[*].unit", result)
        self.assertIn("RANGE_UNIT_KM", result)
        self.assertNotIn('"200"', result)
        self.assertNotIn(NOW.isoformat(), result)

    def test_soc_not_charge_start(self):
        result=parse_payload(PAYLOAD,VIN)
        self.assertEqual(result["soc"].value,61)
        self.assertEqual(result["soc"].quality(NOW),"fresh")
        self.assertEqual(set(result),{"soc","plugged","charging"})
        self.assertTrue(result["plugged"].value)
        self.assertTrue(result["charging"].value)

    def test_charging_error_is_not_active_charging(self):
        data = {"Data": [
            {"key": "3581f1e0-580b-3f18-aa73-6fbf037b841e",
             "dataFieldName": "charging_state_report.current_charge_state",
             "value": "CHARGE_STATE_CHARGING_ERROR",
             "timestampUtc": NOW.isoformat()},
        ]}
        result = parse_payload(data, VIN)
        self.assertIn("charging", result)
        self.assertFalse(result["charging"].value)

    def test_unsupported_telemetry_entities_are_not_exposed(self):
        component_root = ROOT / "custom_components" / "wattnav"
        sensor_source = (component_root / "sensor.py").read_text(encoding="utf-8")
        binary_source = (component_root / "binary_sensor.py").read_text(encoding="utf-8")
        self.assertNotIn('TelemetrySensor(c, "range_km"', sensor_source)
        self.assertNotIn('Signal(c, "plugged"', binary_source)

    def test_soc_invalid_values(self):
        for value in ("255","255.0","-1","nan","inf","foo",True):
            self.assertNotIn("soc",parse_payload({"Data":[{"key":SOC,"value":value}]},VIN))

    def test_unmapped_dotted_soc_is_not_accepted(self):
        self.assertNotIn("soc",parse_payload({"Data":[{"key":"new","dataFieldName":"battery_state_report.soc","value":"80"}]},VIN))

    def test_report_stamp_is_not_exact(self):
        result=parse_payload({"Data":[{"key":SOC,"value":"80"},{"dataFieldName":"car_captured_time","value":NOW.isoformat()}]},VIN)
        self.assertEqual(result["soc"].quality(NOW),"estimated_timestamp")

    def test_age(self):
        self.assertEqual(Reading(61,NOW-timedelta(minutes=46),"field_timestamp").quality(NOW),"stale")
        self.assertEqual(Reading(61,None,"unknown").quality(NOW),"unknown_timestamp")
        self.assertEqual(Reading(61,NOW+timedelta(minutes=10),"field_timestamp").quality(NOW),"invalid_timestamp")

    def test_conflict(self):
        r=resolve([Reading(61,NOW,"field_timestamp"),Reading(31,NOW,"field_timestamp")])
        self.assertTrue(r.ambiguous)
        self.assertIsNone(r.value)

    def test_merge_no_regression(self):
        a=Reading(65,NOW,"field_timestamp")
        b=Reading(30,NOW-timedelta(hours=1),"field_timestamp")
        self.assertEqual(merge_readings({"soc":a},{"soc":b})["soc"],a)

    def test_merge_conflicting_same_time(self):
        r=merge_readings({"soc":Reading(65,NOW,"field_timestamp")},{"soc":Reading(45,NOW,"field_timestamp")})
        self.assertTrue(r["soc"].ambiguous)

    def test_vin_mismatch(self):
        with self.assertRaises(ValueError):
            parse_payload(PAYLOAD,"WVWZZZ1KZAW000002")

    def test_timestamp(self):
        self.assertEqual(timestamp(str(int(NOW.timestamp()))),NOW)
        self.assertEqual(timestamp(str(int(NOW.timestamp()*1000))),NOW)
        self.assertIsNone(timestamp("bad"))

    def test_filename_timestamp_fallback(self):
        self.assertEqual(created_on({"name":"file_20261225120000.zip"}),datetime(2026,12,25,12,tzinfo=timezone.utc))

    def test_range_requires_explicit_unit_pair(self):
        data={"Data":[
            {"key":"0a14579b-cf62-39b6-9bba-e333abcde58b","dataFieldName":"battery_state_report.cruising_ranges.[0].range","value":"200","timestampUtc":NOW.isoformat()},
            {"key":"59f4681b-6df3-30b1-99e0-2d959d60fdfd","dataFieldName":"battery_state_report.cruising_ranges.[0].unit","value":"RANGE_UNIT_KM","timestampUtc":NOW.isoformat()}
        ]}
        self.assertEqual(parse_payload(data,VIN)["range_km"].value,200)
        data["Data"].pop()
        self.assertNotIn("range_km",parse_payload(data,VIN))


class TransportTests(unittest.TestCase):
    def test_zip(self):
        self.assertEqual(EudaApiClient.parse_dataset_zip(make_zip(PAYLOAD),"file"),PAYLOAD)

    def test_zip_bad_shape(self):
        with self.assertRaises(ApiError):
            EudaApiClient.parse_dataset_zip(make_zip([1,2]),"file")
        with self.assertRaises(ApiError):
            EudaApiClient.parse_dataset_zip(b"nozip","file")

    def test_zip_over_limit(self):
        with self.assertRaises(ApiError):
            EudaApiClient.parse_dataset_zip(make_zip({"extra":"x"*(16*1024*1024)}),"file")

    def test_hosts(self):
        _assert_vw_url("https://identity.vwgroup.io/login",identity_only=True)
        for url in ("http://identity.vwgroup.io", "https://example.com", "https://identity.vwgroup.io.evil.com", "https://identity.vwgroup.io:8000", "https://a@identity.vwgroup.io"):
            with self.assertRaises(ApiError):
                _assert_vw_url(url)
        with self.assertRaises(ApiError):
            _assert_vw_url("https://eu-data-act.vwgroup-datahub.com/",identity_only=True)


class MockClient:
    def __init__(self):
        self.async_get_metadata=AsyncMock(return_value={"Identifier":"id-123"})
        self.async_list_datasets=AsyncMock(return_value=[
            {"name":"older.zip","createdOn":(NOW-timedelta(minutes=15)).isoformat()},
            {"name":"latest.zip","createdOn":NOW.isoformat()},
            {"name":"temp_no_content_found.zip","createdOn":(NOW+timedelta(minutes=15)).isoformat()},
        ])
        self.async_download_dataset_raw=AsyncMock(return_value=make_zip(PAYLOAD))
    parse_dataset_zip=staticmethod(EudaApiClient.parse_dataset_zip)


class ReaderTests(unittest.IsolatedAsyncioTestCase):
    async def test_consent_does_not_post(self):
        from volkswagen.brands import get_brand
        session=type("Session",(),{"post":AsyncMock()})()
        c=EudaApiClient(session,"test@example.com","dummy",get_brand("volkswagen"))
        response=type("Response",(),{"url":"https://identity.vwgroup.io/terms-and-conditions","text":AsyncMock(return_value="<html></html>"),"status":200})()
        with self.assertRaises(ConsentRequiredError):
            await c._finish_login(response)
        session.post.assert_not_awaited()

    async def test_missing_request(self):
        c=MockClient()
        c.async_get_metadata.return_value={}
        r=Reader(c,VIN)
        s=await r.refresh()
        self.assertEqual(s.status,"request_not_detected")
        c.async_list_datasets.assert_not_awaited()

    async def test_reuses_zip(self):
        c=MockClient(); r=Reader(c,VIN)
        s=await r.refresh()
        self.assertEqual(s.readings["soc"].value,61)
        self.assertTrue(s.field_inventory)
        self.assertIn("charging_state_report.current_charge_state", {x.mapped_name for x in s.field_inventory})
        c.async_download_dataset_raw.assert_awaited_once_with(VIN,"id-123","latest.zip")
        self.assertEqual((await r.refresh()).readings["soc"].value,61)
        self.assertEqual(c.async_download_dataset_raw.await_count,1)

    async def test_no_content(self):
        c=MockClient()
        c.async_list_datasets.return_value=[{"name":"new_no_content_found.zip","createdOn":NOW.isoformat()}]
        self.assertEqual((await Reader(c,VIN).refresh()).status,"waiting_for_data")
        c.async_download_dataset_raw.assert_not_awaited()

    async def test_recreated_request(self):
        c=MockClient(); r=Reader(c,VIN)
        await r.refresh()
        c.async_get_metadata.return_value={"Identifier":"new-id"}
        c.async_list_datasets.return_value=[]
        self.assertEqual((await r.refresh()).readings,{})
        self.assertEqual(r.snapshot.status,"waiting_for_data")

    async def test_outage_is_not_no_subscription(self):
        c=MockClient()
        c.async_get_metadata.side_effect=ApiError("unavailable",status=503)
        with self.assertRaises(ApiError):
            await request_identifier(c,VIN)


class ProbeTests(unittest.TestCase):
    def test_privacy(self):
        secret="SECRET_DO_NOT_SHARE"
        har={"log":{"entries":[
            {"request":{"url":"https://eu-data-act.vwgroup-datahub.com/proxy_api/euda-apim/datarequest/vehicles/"+VIN+"/partial?token="+secret,"method":"POST","headers":[{"name":"Authorization","value":secret}],"cookies":[{"name":"cookie","value":secret}],"postData":{"text":json.dumps({"vin":VIN,"frequency":15,"password":secret,"name":"Example Person",secret:secret})}},"response":{"status":201,"content":{"text":secret}}},
            {"request":{"url":"https://identity.vwgroup.io/login","method":"POST","postData":{"text":secret}},"response":{"status":200}}
        ]}}
        obj=analyze(har)
        result=json.dumps(obj)
        self.assertEqual(obj["matched_calls"],1)
        self.assertNotIn(secret,result)
        self.assertNotIn(VIN,result)
        self.assertNotIn("Example Person",result)
        self.assertIn('"frequency": 15',result)


if __name__=="__main__":
    unittest.main()
