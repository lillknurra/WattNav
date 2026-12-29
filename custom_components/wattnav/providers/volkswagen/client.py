"""Read-only Volkswagen provider. Separate from HA and independently testable."""
from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import datetime, timezone
import re

import aiohttp

from .api import ApiError, LoginError, EudaApiClient
from .brands import get_brand
from .const import NO_CONTENT_SUFFIX
from .model import Snapshot, inspect_field_inventory, merge_readings, parse_payload, timestamp


def new_session() -> aiohttp.ClientSession:
    # Private cookie jar, never share with other integrations.
    return aiohttp.ClientSession(
        cookie_jar=aiohttp.CookieJar(), timeout=aiohttp.ClientTimeout(total=25),
        trust_env=False,
    )


def make_client(session, data):
    return EudaApiClient(session, data["email"], data["password"], get_brand("volkswagen"),
                         country=data["country"], language=data["language"])


def created_on(entry: dict):
    dt = timestamp(entry.get("createdOn"))
    if dt is not None:
        return dt
    # Upstream documents filenames containing a 14-digit UTC timestamp.
    name = str(entry.get("name", ""))
    for part in reversed(name.rsplit(".", 1)[0].split("_")):
        if re.fullmatch(r"\d{14}", part):
            try:
                return datetime.strptime(part, "%Y%m%d%H%M%S").replace(tzinfo=timezone.utc)
            except ValueError:
                continue
    return None


def validate_vin(vin: str) -> str:
    if not re.fullmatch(r"[A-HJ-NPR-Z0-9]{17}", vin):
        raise ApiError("Invalid vehicle identifier")
    return vin


async def request_identifier(client, vin: str) -> str | None:
    validate_vin(vin)
    try:
        meta = await client.async_get_metadata(vin)
    except ApiError as err:
        if err.status in (400, 404) and not isinstance(err, LoginError):
            return None
        raise
    if not isinstance(meta, dict):
        raise ApiError("Unexpected metadata format")
    identifier = meta.get("Identifier") or meta.get("identifier")
    if identifier is None or identifier == "":
        return None
    if not isinstance(identifier, str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,200}", identifier):
        raise ApiError("Unexpected request identifier format")
    return identifier


class Reader:
    def __init__(self, client, vin):
        self.client = client
        self.vin = validate_vin(vin)
        self.snapshot = Snapshot("not_checked")
        self.last_file = None
        self.identifier = None
        self.last_data_status = "no_supported_fields"

    async def refresh(self):
        now = datetime.now(timezone.utc)
        identifier = await request_identifier(self.client, self.vin)
        if not identifier:
            self.identifier = self.last_file = None
            self.snapshot = Snapshot("request_not_detected", False, checked_at=now)
            return self.snapshot
        if self.identifier != identifier:
            self.identifier = identifier
            self.last_file = None
            self.snapshot = Snapshot("waiting_for_data", True, checked_at=now)
        entries = await self.client.async_list_datasets(self.vin, identifier)
        if not isinstance(entries, list):
            raise ApiError("Unexpected dataset listing")
        candidates = []
        for e in entries:
            if not isinstance(e, dict):
                continue
            name = e.get("name")
            created = created_on(e)
            if not isinstance(name, str) or not name.lower().endswith(".zip") or name.endswith(NO_CONTENT_SUFFIX):
                continue
            if len(name) > 512 or any(ord(c) < 32 or ord(c) > 126 for c in name) or "/" in name or "\\" in name:
                continue
            if created:
                candidates.append((created, name))
        if not candidates:
            self.snapshot = Snapshot("waiting_for_data", True, self.snapshot.readings, self.snapshot.dataset_time, now, self.snapshot.field_inventory, self.snapshot.field_inventory_truncated)
            return self.snapshot
        created, name = max(candidates)
        if self.snapshot.dataset_time and created < self.snapshot.dataset_time:
            self.snapshot = Snapshot("waiting_for_data", True, self.snapshot.readings, self.snapshot.dataset_time, now, self.snapshot.field_inventory, self.snapshot.field_inventory_truncated)
            return self.snapshot
        if self.last_file != name:
            raw = await self.client.async_download_dataset_raw(self.vin, identifier, name)
            def decode():
                payload = self.client.parse_dataset_zip(raw, name)
                readings = parse_payload(payload, self.vin)
                inventory, truncated = inspect_field_inventory(payload)
                return readings, inventory, truncated
            readings, inventory, truncated = await asyncio.to_thread(decode)
            readings = {key: replace(reading, reported_at=created)
                        for key, reading in readings.items()}
            merged = merge_readings(self.snapshot.readings, readings)
            self.last_file = name
            self.last_data_status = "data_received" if readings else "no_supported_fields"
            self.snapshot = Snapshot(self.last_data_status, True, merged, created, now, inventory, truncated)
        else:
            self.snapshot = Snapshot(self.last_data_status, True, self.snapshot.readings, self.snapshot.dataset_time, now, self.snapshot.field_inventory, self.snapshot.field_inventory_truncated)
        return self.snapshot
