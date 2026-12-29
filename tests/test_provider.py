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
from volkswagen.model import Reading, merge_readings, parse_payload, resolve, timestamp, inspect_field_inventory, observed_capabilities, Snapshot, telemetry_available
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

    def test_capabilities_persist_and_only_valid_values_count(self):
        old = observed_capabilities([], {"soc": Reading(50, None, "unknown")})
        self.assertEqual(old, {"soc"})
        later = observed_capabilities(old, {
            "plugged": Reading(False, None, "unknown"),
            "range_km": Reading(None, None, "unknown"),
            "charging": Reading(None, NOW, "field_timestamp", True),
        })
        self.assertEqual(later, {"soc", "plugged"})
        self.assertEqual(observed_capabilities(later, {}), later)

    def test_multi_report_times_do_not_fabricate_measurement_time(self):
        data = {"Data": [
            {"key": SOC, "value": "52"},
            {"dataFieldName": "car_captured_time", "value": NOW.isoformat()},
            {"dataFieldName": "timestamp", "value": (NOW - timedelta(hours=2)).isoformat()},
            {"key": "0811aa96-26d8-3d5f-8bd7-77be06612d85",
             "value": "CHARGE_STATE_CHARGING_HV_BATTERY", "timestampUtc": NOW.isoformat()},
        ]}
        readings = parse_payload(data, VIN)
        self.assertEqual(readings["soc"].quality(NOW), "unknown_timestamp")
        self.assertIsNone(readings["soc"].measured_at)
        self.assertEqual(readings["charging"].quality(NOW), "fresh")

    def test_charge_transition_and_missing_status(self):
        def read(token):
            return parse_payload({"Data": [
                {"key": "0811aa96-26d8-3d5f-8bd7-77be06612d85", "value": token},
            ]}, VIN)
        old = read("CHARGE_STATE_CHARGING_HV_BATTERY")
        self.assertTrue(old["charging"].value)
        error = merge_readings(old, read("CHARGE_STATE_CHARGING_ERROR"))
        self.assertIs(error["charging"].value, False)
        self.assertNotIn("plugged", error)
        self.assertNotIn("charging", merge_readings(old, read("unrecognized")))
        self.assertNotIn("charging", merge_readings(old, {}))

    def test_missing_soc_retained_but_not_confirmed_fresh(self):
        report_time = NOW - timedelta(minutes=10)
        result = merge_readings({"soc": Reading(41, NOW, "field_timestamp",
                                                reported_at=report_time)}, {})
        self.assertEqual(result["soc"].value, 41)
        self.assertNotEqual(result["soc"].quality(NOW), "fresh")
        self.assertEqual(result["soc"].reported_at, report_time)

    def test_extended_charging_fields(self):
        fields = [
            ("b3b04f31-b10e-38aa-b8ad-c0da7c06caea", "85", "target_soc", 85),
            ("7405c11f-4d20-36d2-8381-18364aa1f444", "1200s", "remaining_charge_minutes", 20),
            ("c8cb205f-01c6-3c81-bda1-059b99ae6515", "7.4", "charge_power_kw", 7.4),
            ("e532aed3-190a-3ff0-bfa4-2e05c61c929e", "12.5", "charge_energy_kwh", 12.5),
            ("a5fa0f82-e717-36ec-a1d7-ed05b47295f8", "CHARGE_TYPE_DC", "charge_type", "dc"),
            ("0387de65-ce87-3750-b9d7-906687095200", "MAX_CHARGE_CURRENT_AC_REDUCED", "max_charge_current_ac", "reduced"),
            ("45410f9e-b068-3dc7-9afb-238a2ef7454e", "CHARGE_MODE_EXTENDED_PROFILE", "charge_mode", "extended_profile"),
            ("a8b48aad-8cd4-3534-b64d-6c8abd600972", "CHARGING_SCENARIO_OFF", "charging_scenario", "off"),
            ("d726c45d-3772-39be-80c1-0e82d448aa95", "5", "charge_error_code", 5),
        ]
        rows = [{"key": uuid, "value": value} for uuid, value, _, _ in fields]
        result = parse_payload({"Data": rows}, VIN)
        self.assertEqual({key: reading.value for key, reading in result.items()},
                         {key: expected for _, _, key, expected in fields})
        self.assertTrue(all(r.quality(NOW) == "unknown_timestamp" for r in result.values()))
        report = json.dumps([x.__dict__ for x in inspect_field_inventory({"Data": rows})[0]])
        self.assertIn("battery_state_report.charge_power", report)
        self.assertNotIn('"7.4"', report)
        self.assertIn("charge_type_dc", report)

    def test_extended_fields_reject_invalid_unknown_ids_and_units(self):
        rows = [
            {"key": "b3b04f31-b10e-38aa-b8ad-c0da7c06caea", "value": "101"},
            {"key": "7405c11f-4d20-36d2-8381-18364aa1f444", "value": "30"},
            {"key": "c8cb205f-01c6-3c81-bda1-059b99ae6515", "value": "nan"},
            {"key": "a5fa0f82-e717-36ec-a1d7-ed05b47295f8", "value": "CHARGE_TYPE_INVALID"},
            {"key": "d726c45d-3772-39be-80c1-0e82d448aa95", "value": "1.5"},
            {"dataFieldName": "settings.target_soc", "value": "90"},
            {"key": "e532aed3-190a-3ff0-bfa4-2e05c61c929e", "dataFieldName": "wrong", "value": "8"},
        ]
        self.assertEqual(parse_payload({"Data": rows}, VIN), {})

    def test_stale_delivery_cannot_keep_volatile_state_available(self):
        readings = {"charging": Reading(True, None, "unknown"), "soc": Reading(50, None, "unknown")}
        current = Snapshot("data_received", readings=readings, dataset_time=NOW)
        old = Snapshot("data_received", readings=readings, dataset_time=NOW-timedelta(minutes=46))
        self.assertTrue(telemetry_available(current, "charging", NOW))
        self.assertFalse(telemetry_available(old, "charging", NOW))
        self.assertTrue(telemetry_available(old, "soc", NOW))
        self.assertFalse(telemetry_available(Snapshot("waiting_for_data", readings=readings), "charging", NOW))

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
        slight_future = NOW + timedelta(minutes=1)
        status = parse_payload({"Data": [{
            "key": "0811aa96-26d8-3d5f-8bd7-77be06612d85",
            "value": "CHARGE_STATE_CHARGING_HV_BATTERY",
            "timestampUtc": slight_future.isoformat(),
        }]}, VIN)["charging"]
        self.assertTrue(status.value)
        self.assertEqual(status.quality(NOW), "fresh")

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
        self.assertEqual(s.readings["soc"].reported_at,NOW)
        self.assertTrue(s.field_inventory)
        self.assertIn("charging_state_report.current_charge_state", {x.mapped_name for x in s.field_inventory})
        c.async_download_dataset_raw.assert_awaited_once_with(VIN,"id-123","latest.zip")
        repeated=await r.refresh()
        self.assertEqual(repeated.readings["soc"].value,61)
        self.assertEqual(repeated.readings["soc"].reported_at,NOW)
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
