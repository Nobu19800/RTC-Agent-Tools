#!/usr/bin/env python3
"""Generate a local Hakoniwa asset catalog from OpenRTP SIM profiles."""
import argparse
import hashlib
import json
from pathlib import Path

from discovered_iso_profiles import ISO_PROFILE_FILENAME, discovered_records
from iso_profile import read_profile

ROOT = Path(__file__).resolve().parents[1]
PROFILE_DIR = Path("profiles/iso22166-202/drone-three-point")


def asset_from_xml(path, source_root):
    raw = path.read_bytes()
    asset = read_profile(raw)
    asset["source"].update(path=path.relative_to(source_root).as_posix(),
                           sha256=hashlib.sha256(raw).hexdigest())
    return asset


def build(source_root):
    paths = sorted((source_root / PROFILE_DIR).glob(f"*/{ISO_PROFILE_FILENAME}"))
    if not paths:
        raise ValueError("no XML profiles found under " + str(source_root / PROFILE_DIR))
    assets = [asset_from_xml(path, source_root) for path in paths]
    assets.extend(discovered_records(source_root, "hakoniwa"))
    if len({asset["moduleId"] for asset in assets}) != len(assets):
        raise ValueError("duplicate module ID")
    return {
        "schemaVersion": "1.0",
        "catalogKind": "hakoniwa-assets",
        "description": "XML-derived integration profiles for the three-point simulated Drone composition.",
        "sourceRootReference": "${RTC_AGENT_TOOLS_ROOT}",
        "knowledgeRootReference": "${BUSINESS_PACK_ROOT}",
        "sourceDirectory": PROFILE_DIR.as_posix(),
        "scope": "Local implementation profiles and discovered SIM profiles; not an ISO certification.",
        "assets": assets,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, default=ROOT)
    parser.add_argument("--output", type=Path, default=ROOT / "catalog/hakoniwa_catalog.json")
    parser.add_argument("--check", action="store_true", help="fail if the saved catalog differs from current XML")
    args = parser.parse_args()
    content = json.dumps(build(args.source_root.resolve()), ensure_ascii=False, indent=2) + "\n"
    if args.check:
        if not args.output.exists() or args.output.read_text(encoding="utf-8") != content:
            parser.exit(1, "Catalog is missing or differs from source XML; regenerate it.\n")
        print("PASS: catalog matches source XML")
    else:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_bytes(content.encode("utf-8"))
        print("Created:", args.output)


if __name__ == "__main__":
    main()
