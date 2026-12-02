"""Export and generate new Python DataPort-only RTCs from an approved v2 design."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys

from validate_session_v2 import validate

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from json_to_rtc_xml import generate as rtc_xml


def profile_for(data):
    name = data["name"]
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", name):
        raise ValueError(f"Invalid generated RTC name: {name}")
    if str(data.get("language", "")).lower() != "python" or any(
        port["portType"] != "data" for port in data["ports"]
    ):
        raise ValueError(f"{name}: only new Python RTCs with DataPorts are supported")
    metadata = dict(data.get("profileMetadata", {}))
    actions = metadata.pop("actions", data.get("actions", {"OnInitialize": True}))
    profile_version = metadata.pop("profileVersion", "0.3")
    metadata.pop("language", None)
    basics = {"category": "example", "version": "1.0.0", "componentType": "STATIC",
              "activityType": "PERIODIC", "componentKind": "DataFlowComponent",
              "maxInstances": 1, "executionType": "PeriodicExecutionContext", "executionRate": 1000.0,
              **metadata, "name": name, "description": data["implementation"].get("summary", "")}
    if data.get("category"):
        basics["category"] = data["category"]
    return {
        "profileVersion": profile_version, "language": {"kind": "Python"}, "basicInfo": basics,
        "actions": actions, "servicePorts": [],
        "configuration": [{"name": item["name"], "type": item["type"],
                           "defaultValue": item["value"], "widget": item.get("widget", "text")}
                          for item in data.get("configuration", [])],
        "dataPorts": [{"name": port["name"], "type": port["dataType"], "variableName": port["name"],
                       "portType": "DataInPort" if port["direction"] == "in" else "DataOutPort",
                       "position": "LEFT" if port["direction"] == "in" else "RIGHT"}
                      for port in data["ports"]],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("session", type=Path)
    parser.add_argument("--output", type=Path, default=ROOT / "build/generated")
    parser.add_argument("--profiles-only", action="store_true", help="Export profile and XML without running Builder")
    args = parser.parse_args()
    try:
        session = json.loads(args.session.read_text(encoding="utf-8-sig"))
        validate(session)
        profiles = {}
        for node in session["components"]:
            data = node["data"]
            if data.get("implementationStatus") != "generated":
                continue
            profile = profile_for(data)
            name = profile["basicInfo"]["name"]
            if name in profiles and profiles[name] != profile:
                raise ValueError(f"{name}: instances have conflicting generated profiles")
            profiles[name] = profile
        if any((args.output / name).exists() for name in profiles):
            raise ValueError("A generated RTC directory already exists; choose a new output directory")
        for name, profile in profiles.items():
            tree = rtc_xml(profile)
            folder = (args.output / name).resolve()
            folder.mkdir(parents=True)
            xml_path = folder / "RTC.xml"
            (folder / f"{name}.json").write_text(json.dumps(profile, ensure_ascii=False, indent=2) + "\n",
                                                 encoding="utf-8")
            tree.write(xml_path, encoding="utf-8", xml_declaration=True)
            if not args.profiles_only:
                launcher = ([sys.executable, str(ROOT / "scripts/run_cuirtcbuilder.py")] if os.name == "nt"
                            else ["bash", str(ROOT / "cuirtcbuilder.sh")])
                subprocess.run([*launcher, "-d", str(folder), "-f", str(xml_path)], check=True)
    except (OSError, KeyError, TypeError, ValueError, subprocess.SubprocessError) as error:
        parser.exit(1, f"Generation failed: {error}\n")
    print(f"Prepared {len(profiles)} new RTC profile(s) in {args.output}")


if __name__ == "__main__":
    main()
