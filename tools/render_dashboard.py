"""Compatibility CLI for the packaged WattNav dashboard generator."""
from __future__ import annotations

import argparse
import importlib.util
from pathlib import Path
import sys
import json

_GENERATOR = Path(__file__).resolve().parents[1] / "custom_components" / "wattnav" / "dashboard_generator.py"
_SPEC = importlib.util.spec_from_file_location("wattnav_dashboard_generator", _GENERATOR)
dashboard_generator = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = dashboard_generator
_SPEC.loader.exec_module(dashboard_generator)
render = dashboard_generator.render


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True, type=Path, help="Private local entity-map JSON")
    parser.add_argument("--output", required=True, type=Path, help="Generated Lovelace YAML/JSON path")
    args = parser.parse_args()
    config = json.loads(args.config.read_text(encoding="utf-8"))
    result = render(config)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
