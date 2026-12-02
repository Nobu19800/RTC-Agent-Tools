"""Validate Designer v2 JSON and optionally compare it with a session readback."""
import argparse
import json
import math
from pathlib import Path
from urllib.parse import quote
from urllib.request import urlopen


def require(condition, path, message):
    if not condition:
        raise ValueError(f"{path}: {message}")


def entries(value, location):
    require(isinstance(value, list), location, "expected an array")
    seen = set()
    for index, item in enumerate(value):
        path = f"{location}[{index}]"
        require(isinstance(item, dict), path, "expected an object")
        identifier = item.get("id")
        require(isinstance(identifier, str) and identifier.strip(), path + ".id", "expected nonempty text")
        require(identifier not in seen, path + ".id", f"duplicate ID {identifier!r}")
        seen.add(identifier)
        yield path, item


def validate(session):
    require(isinstance(session, dict), "$", "expected an object")
    require(type(session.get("version")) is int and session["version"] == 2, "$.version", "expected 2")
    require(not {"nodes", "rtcTemplates"}.intersection(session), "$", "legacy design fields are unsupported")
    for key in ("id", "name", "description"):
        value = session.get(key)
        require(isinstance(value, str) and (key == "description" or value.strip()), "$." + key, "invalid text")
    components = {}
    for path, node in entries(session.get("components"), "$.components"):
        require(node.get("type") == "rtc", path + ".type", "expected rtc diagram node")
        position = node.get("position")
        require(isinstance(position, dict), path + ".position", "expected an object")
        for axis in ("x", "y"):
            value = position.get(axis)
            require(type(value) in (int, float) and math.isfinite(value), path + ".position." + axis,
                    "expected a finite JSON number")
        data = node.get("data")
        require(isinstance(data, dict), path + ".data", "expected an object")
        require(data.get("moduleKind") in ("rtc", "ros2", "hakoniwa"), path + ".data.moduleKind", "unknown kind")
        for key in ("name", "instanceName"):
            value = data.get(key)
            require(isinstance(value, str) and value.strip(), path + ".data." + key, "expected nonempty text")
        ports = {}
        for port_path, port in entries(data.get("ports"), path + ".data.ports"):
            kind = port.get("portType")
            require(kind in ("data", "service"), port_path + ".portType", "unknown port kind")
            require(isinstance(port.get("name"), str) and port["name"].strip(), port_path + ".name",
                    "expected nonempty text")
            if kind == "data":
                require(port.get("direction") in ("in", "out"), port_path + ".direction", "expected in or out")
                require(isinstance(port.get("dataType"), str) and port["dataType"].strip(),
                        port_path + ".dataType", "expected nonempty text")
            ports[port["id"]] = port
        for key in ("deployment", "rtcConf"):
            if key in data:
                require(isinstance(data[key], dict), path + ".data." + key, "expected an object")
        require(isinstance(data.get("implementation"), dict), path + ".data.implementation", "expected an object")
        for key in ("summary", "requirements", "constraints", "notes"):
            if key in data["implementation"]:
                require(isinstance(data["implementation"][key], str), path + ".data.implementation." + key,
                        "expected text")
        require(isinstance(data.get("configuration", []), list), path + ".data.configuration", "expected an array")
        components[node["id"]] = ports
    for path, edge in entries(session.get("edges"), "$.edges"):
        endpoints = []
        for side in ("source", "target"):
            node, handle = edge.get(side), edge.get(side + "Handle")
            require(isinstance(node, str) and node in components, path + "." + side, "unknown component")
            require(isinstance(handle, str) and handle in components[node], path + "." + side + "Handle",
                    "unknown port")
            endpoints.append(components[node][handle])
        data = edge.get("data")
        require(isinstance(data, dict), path + ".data", "expected an object")
        kind = data.get("connectionType")
        require(kind in ("data", "service") and all(port["portType"] == kind for port in endpoints),
                path + ".data.connectionType", "inconsistent port kinds")
        if kind == "data":
            require([p["direction"] for p in endpoints] == ["out", "in"], path, "expected out-to-in connection")


def design_payload(document):
    return {key: value for key, value in document.items() if key not in ("createdAt", "updatedAt")}


def difference(left, right, path="$"):
    if isinstance(left, dict) and isinstance(right, dict):
        if left.keys() != right.keys():
            return f"{path}: different fields {sorted(left.keys() ^ right.keys())}"
        for key in left:
            result = difference(left[key], right[key], f"{path}.{key}")
            if result:
                return result
    elif isinstance(left, list) and isinstance(right, list):
        if len(left) != len(right):
            return f"{path}: different array lengths"
        for index, (a, b) in enumerate(zip(left, right)):
            result = difference(a, b, f"{path}[{index}]")
            if result:
                return result
    elif left != right or isinstance(left, bool) != isinstance(right, bool):
        return f"{path}: values differ"
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("session", type=Path)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--readback", type=Path)
    group.add_argument("--api-base", help="Session API collection URL, ending in /api/sessions")
    args = parser.parse_args()
    try:
        session = json.loads(args.session.read_text(encoding="utf-8-sig"))
        validate(session)
        if args.readback or args.api_base:
            if args.readback:
                readback = json.loads(args.readback.read_text(encoding="utf-8-sig"))
            else:
                with urlopen(args.api_base.rstrip("/") + "/" + quote(session["id"], safe=""), timeout=10) as response:
                    readback = json.load(response)
            validate(readback)
            mismatch = difference(design_payload(session), design_payload(readback))
            if mismatch:
                raise ValueError(mismatch)
            print("Valid v2 design; readback matches.")
        else:
            print("Valid v2 design.")
    except (OSError, ValueError, OverflowError) as error:
        parser.exit(1, f"Session validation failed: {error}\n")


if __name__ == "__main__":
    main()
