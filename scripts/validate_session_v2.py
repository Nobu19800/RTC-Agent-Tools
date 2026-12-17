"""Validate Designer v2 JSON and optionally compare it with a session readback."""
import argparse
import json
import math
import os
from pathlib import Path
import subprocess
from urllib.parse import parse_qsl, quote, urlencode, urlsplit
from urllib.request import Request, urlopen
from uuid import uuid4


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
        require(data.get("moduleKind") in ("rtc", "ros1", "ros2", "hakoniwa", "orin"), path + ".data.moduleKind", "unknown kind")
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
    result = {key: value for key, value in document.items() if key not in ("createdAt", "updatedAt")}
    for collection in ("components", "edges"):
        result[collection] = [
            {key: value for key, value in item.items() if key not in ("measured", "selected")}
            for item in result[collection]
        ]
    return result


def request_json(url, proposal=None):
    if os.name == "nt":
        env = {**os.environ, "RTCA_SESSION_URL": url, "RTCA_SESSION_FILE": str(proposal or "")}
        command = (
            "$ErrorActionPreference='Stop'; [Console]::OutputEncoding=[Text.Encoding]::UTF8; "
            "$p=@{Uri=$env:RTCA_SESSION_URL; TimeoutSec=15; UseBasicParsing=$true; UserAgent='RTC-Agent-Tools/2'}; "
            "if ($env:RTCA_SESSION_FILE) { $p.Method='Post'; $p.ContentType='application/json'; "
            "$p.InFile=$env:RTCA_SESSION_FILE }; "
            "$result=Invoke-WebRequest @p; $bytes=$result.RawContentStream.ToArray(); "
            "[Console]::OpenStandardOutput().Write($bytes,0,$bytes.Length)"
        )
        result = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command],
                                env=env, capture_output=True, timeout=25)
        if result.returncode:
            raise ValueError(result.stderr.decode("utf-8", errors="replace").strip() or "Designer HTTP request failed")
        return json.loads(result.stdout)
    body = proposal.read_bytes() if proposal else None
    headers = {"User-Agent": "RTC-Agent-Tools/2"}
    if body is not None:
        headers["Content-Type"] = "application/json"
    request = Request(url, data=body, headers=headers)
    with urlopen(request, timeout=15) as response:
        return json.load(response)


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
    parser.add_argument("session", type=Path, nargs="?")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--readback", type=Path)
    group.add_argument("--api-base", help="Session API collection URL, ending in /api/sessions")
    group.add_argument("--register", metavar="API_BASE", help="Register then verify API readback")
    parser.add_argument("--fetch", nargs="?", const="", metavar="ID", help="Fetch the approved design")
    parser.add_argument("--output", type=Path, help="Save the validated fetched design")
    parser.add_argument("--compare", type=Path, help="Compare a fetched design with a local registered proposal")
    parser.add_argument("--session-id-file", type=Path, default=Path("work/current_session_id.txt"))
    parser.add_argument("--lang", choices=("ja", "en"), help="Language of a returned Designer URL")
    parser.add_argument("--unique-id", type=Path, metavar="COPY", help="Register a new suffixed ID using this saved copy")
    args = parser.parse_args()
    if args.unique_id and not args.register:
        parser.error("--unique-id requires --register")
    if args.fetch is not None:
        if not args.api_base or not args.output or args.session:
            parser.error("--fetch requires --api-base and --output instead of a positional session")
    elif not args.session or args.output or args.compare:
        parser.error("provide a session; --output and --compare are only for --fetch")
    registered = None
    proposal = args.session
    try:
        if args.fetch is not None:
            identifier = args.fetch or args.session_id_file.read_text(encoding="utf-8").strip()
            require(bool(identifier), "$.id", "expected a session ID")
            if args.compare and args.compare.resolve() == args.output.resolve():
                raise ValueError("Use a separate output path from the registered proposal")
            saved = request_json(args.api_base.rstrip("/") + "/" + quote(identifier, safe=""))
            validate(saved)
            require(saved["id"] == identifier, "$.id", "API returned a different session")
            if args.compare:
                expected = json.loads(args.compare.read_text(encoding="utf-8-sig"))
                validate(expected)
                mismatch = difference(design_payload(expected), design_payload(saved))
                if mismatch:
                    raise ValueError(mismatch)
            args.output.parent.mkdir(parents=True, exist_ok=True)
            with args.output.open("x", encoding="utf-8") as stream:
                json.dump(saved, stream, ensure_ascii=False, indent=2)
                stream.write("\n")
            result = " and compared" if args.compare else ""
            print(f"Fetched and validated{result}: {args.output}")
            return
        session = json.loads(args.session.read_text(encoding="utf-8-sig"))
        validate(session)
        if args.unique_id:
            session["id"] += "-" + uuid4().hex[:12]
            proposal = args.unique_id
            proposal.parent.mkdir(parents=True, exist_ok=True)
            with proposal.open("x", encoding="utf-8") as stream:
                json.dump(session, stream, ensure_ascii=False, indent=2)
                stream.write("\n")
        if args.register:
            registered = request_json(args.register, proposal.resolve())
            require(isinstance(registered, dict) and registered.get("sessionId") == session["id"],
                    "$.sessionId", "registration returned a different or missing ID")
            args.session_id_file.parent.mkdir(parents=True, exist_ok=True)
            args.session_id_file.write_text(session["id"] + "\n", encoding="utf-8")
        if args.readback or args.api_base or args.register:
            if args.readback:
                readback = json.loads(args.readback.read_text(encoding="utf-8-sig"))
            else:
                api_base = args.api_base or args.register
                readback = request_json(api_base.rstrip("/") + "/" + quote(session["id"], safe=""))
            validate(readback)
            mismatch = difference(design_payload(session), design_payload(readback))
            if mismatch:
                raise ValueError(mismatch)
            if registered is None:
                print("Valid v2 design; readback matches.")
            else:
                result = {"sessionId": session["id"], "readbackMatches": True}
                if args.unique_id:
                    result["proposal"] = str(proposal)
                if registered.get("designerUrl"):
                    url = urlsplit(registered["designerUrl"])
                    if args.lang:
                        query = [(k, v) for k, v in parse_qsl(url.query, keep_blank_values=True) if k != "lang"]
                        query.append(("lang", args.lang))
                        url = url._replace(query=urlencode(query))
                    result["designerUrl"] = url.geturl()
                print(json.dumps(result, ensure_ascii=False))
        else:
            print("Valid v2 design.")
    except (OSError, ValueError, OverflowError, subprocess.SubprocessError) as error:
        if registered is not None:
            parser.exit(1, f"Registration succeeded for {session['id']!r}; readback verification failed: "
                           f"{error}. Retry with {proposal} --api-base, without registering again.\n")
        parser.exit(1, f"Session validation failed: {error}\n")


if __name__ == "__main__":
    main()
