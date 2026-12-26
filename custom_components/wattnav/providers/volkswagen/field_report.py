"""Build and write a shareable, value-free VW field inventory."""
from __future__ import annotations

from dataclasses import asdict
import json
import os
from pathlib import Path
import tempfile

REPORT_RELATIVE_PATH = Path("wattnav") / "field_report.json"


def build_field_report(snapshot) -> dict:
    """Return only mapping metadata and safe charge/plug/unit enum tokens."""
    return {
        "schema_version": 1,
        "integration": "wattnav",
        "provider": "volkswagen",
        "dataset_status": snapshot.status,
        "field_count": len(snapshot.field_inventory),
        "field_inventory_truncated": snapshot.field_inventory_truncated,
        "fields": [asdict(item) for item in snapshot.field_inventory],
    }


def write_field_report(config_dir: str, snapshot) -> str:
    """Atomically save a report under the HA config directory; never raw data."""
    destination = Path(config_dir) / REPORT_RELATIVE_PATH
    destination.parent.mkdir(parents=True, exist_ok=True)
    content = json.dumps(build_field_report(snapshot), indent=2, ensure_ascii=True) + "\n"
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=destination.parent,
            prefix=".field-report-", suffix=".tmp", delete=False,
        ) as temporary:
            temporary.write(content)
            temporary_path = Path(temporary.name)
        os.chmod(temporary_path, 0o600)
        os.replace(temporary_path, destination)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)
    return str(destination)
