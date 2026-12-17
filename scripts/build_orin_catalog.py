#!/usr/bin/env python3
"""Generate the local ORiN provider catalog from OpenRTP SIM profiles."""
import argparse
import hashlib
import json
from pathlib import Path

from discovered_iso_profiles import ISO_PROFILE_FILENAME, sim_document
from iso_profile import read_profile

ROOT = Path(__file__).resolve().parents[1]
PROFILE_DIR = Path("profiles/iso22166-202/orin")


def build():
    providers = []
    seen = set()
    for path in sorted((ROOT / PROFILE_DIR).glob(f"*/{ISO_PROFILE_FILENAME}")):
        raw = path.read_bytes()
        sim_document(raw)
        provider = read_profile(raw)
        catalog_id = provider["catalogId"]
        if provider["moduleKind"] != "orin" or catalog_id in seen:
            raise ValueError(f"Invalid or duplicate ORiN catalog ID in {path}: {catalog_id}")
        seen.add(catalog_id)
        provider["source"].update(
            path=path.relative_to(ROOT).as_posix(), sha256=hashlib.sha256(raw).hexdigest()
        )
        providers.append(provider)
    if not providers:
        raise ValueError(f"No ORiN profiles found under {PROFILE_DIR}")
    return {
        "schemaVersion": "1.0",
        "catalogKind": "orin-providers",
        "sourceDirectory": PROFILE_DIR.as_posix(),
        "providers": providers,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="verify the saved catalog against the XML")
    args = parser.parse_args()
    target = ROOT / "catalog/orin_catalog.json"
    content = json.dumps(build(), ensure_ascii=False, indent=2) + "\n"
    if args.check:
        if not target.is_file() or target.read_text(encoding="utf-8") != content:
            parser.exit(1, "ORiN catalog differs from source XML. Regenerate it.\n")
        print("PASS: ORiN catalog matches source XML")
    else:
        target.write_bytes(content.encode("utf-8"))
        print("Created:", target)


if __name__ == "__main__":
    main()
