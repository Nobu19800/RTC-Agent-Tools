"""Assemble a v2 RTC-only proposal from a small JSON composition."""
import argparse
import json
from pathlib import Path

from validate_session_v2 import validate


ROOT = Path(__file__).resolve().parents[1]


def assemble(spec, samples, default_language="Python", platform="wsl2"):
    session = {key: spec[key] for key in ("id", "name", "description")}
    session.update(version=2, components=[], edges=[])
    for index, module in enumerate(spec["modules"]):
        identifier = module["id"]
        language = module.get("language", default_language)
        if language not in ("Python", "C++", "Lua", "Java"):
            raise ValueError(f"{identifier}: language must be Python, C++, Lua, or Java")
        if ("sample" in module) == ("new" in module):
            raise ValueError(f"{identifier}: choose exactly one of sample or new")
        if "sample" in module:
            if language == "Lua":
                raise ValueError(f"{identifier}: Lua is supported for new RTCs only")
            sample = module["sample"]
            candidates = [entry for entry in samples if entry.get("componentName") == sample
                          and str(entry.get("language", "")).lower() == language.lower()]
            if len(candidates) != 1:
                raise ValueError(f"{identifier}: expected one {language} sample for {sample}")
            entry = candidates[0]
            if entry.get("servicePorts"):
                raise ValueError(f"{identifier}: service ports require the detailed workflow")
            launch = entry.get("launch") or {}
            deployment = (launch.get("platforms", {}).get("windows" if platform == "windows" else "linux") if language == "C++"
                          else launch.get("deployment"))
            if launch.get("kind") != "installed" or not deployment:
                raise ValueError(f"{identifier}: no installed sample deployment")
            data = {key: entry[key] for key in ("repositoryUrl", "source", "rtcXmlUrl") if key in entry}
            data.update(name=sample, implementationStatus="existing", deployment=dict(deployment))
            data["ports"] = [{
                "id": port["name"], "name": port["name"], "portType": "data",
                "direction": {"DataInPort": "in", "DataOutPort": "out"}[port["portType"]],
                "dataType": port["dataType"],
            } for port in entry.get("dataPorts", [])]
            if language == "Java" and platform == "windows" and data["deployment"]["executable"] == "${JAVA_EXECUTABLE}":
                data["deployment"]["executable"] = "${RUNTIME_JAVA_EXE}"
            data["configuration"] = []
        else:
            data = dict(module["new"])
            data["implementationStatus"] = "generated"
            data["configuration"] = data.get("configuration", [])
            if not data.get("deployment", {}).get("executable"):
                raise ValueError(f"{identifier}: set new RTC deployment executable and arguments")
            if any(port.get("portType") != "data" for port in data["ports"]):
                raise ValueError(f"{identifier}: only DataPorts are supported")
        if data["implementationStatus"] == "generated":
            builder = data.get("rtcBuilder") or {}
            data["rtcBuilder"] = {
                **builder, "basic": {**(builder.get("basic") or {}), "Language": language},
            }
        data.update(moduleKind="rtc", language=language, state="INACTIVE",
                    instanceName=module.get("instanceName", data["name"] + "0"))
        data["deployment"]["host"] = spec["host"]
        data.setdefault("rtcConf", {"corbaNameServers": "localhost:2809" if platform == "windows" else "${WSL_NAMESERVICE}", "managerShutdownAuto": "YES"})
        metadata = data.setdefault("implementation", {})
        for key in ("summary", "requirements", "constraints", "notes"):
            metadata.setdefault(key, "")
        if data["implementationStatus"] == "generated" and not metadata["requirements"].strip():
            raise ValueError(f"{identifier}: specify implementation.requirements for the new RTC")
        session["components"].append({"id": identifier, "type": "rtc",
                                      "position": module.get("position", {"x": 60 + index * 360, "y": 120}),
                                      "data": data})
    for index, link in enumerate(spec["connect"]):
        endpoints = [endpoint.split(":", 1) for endpoint in link]
        if len(endpoints) != 2 or any(len(endpoint) != 2 for endpoint in endpoints):
            raise ValueError("Each connection requires source ID:portID and target ID:portID")
        (source, source_port), (target, target_port) = endpoints
        session["edges"].append({"id": f"edge-{index + 1}", "source": source, "sourceHandle": source_port,
                                 "target": target, "targetHandle": target_port, "data": {"connectionType": "data"}})
    validate(session)
    ports = {(node["id"], port["id"]): port["dataType"]
             for node in session["components"] for port in node["data"]["ports"]}
    for edge in session["edges"]:
        if ports[edge["source"], edge["sourceHandle"]] != ports[edge["target"], edge["targetHandle"]]:
            raise ValueError(f"{edge['id']}: this workflow requires identical DataPort types")
    return session


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("spec", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--catalog", type=Path, default=ROOT / "catalog/openrtm_samples_catalog.json")
    parser.add_argument("--language", choices=("Python", "C++", "Lua", "Java"), default="Python")
    parser.add_argument("--platform", choices=("windows", "wsl2"), default="wsl2")
    args = parser.parse_args()
    try:
        spec = json.loads(args.spec.read_text(encoding="utf-8-sig"))
        catalog = json.loads(args.catalog.read_text(encoding="utf-8-sig"))
        session = assemble(spec, catalog["rtcs"], args.language, args.platform)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf-8") as stream:
            json.dump(session, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
    except (OSError, KeyError, TypeError, ValueError) as error:
        parser.exit(1, f"Cannot assemble session: {error}\n")
    print(f"Validated proposal with {len(session['components'])} RTCs and {len(session['edges'])} connections: {args.output}")


if __name__ == "__main__":
    main()
