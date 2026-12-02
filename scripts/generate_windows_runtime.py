"""Generate Windows-native batches from an approved RTC-only v2 design."""
import argparse
import graphlib
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sys

from direct_runtime_batches import write_direct_batches
from validate_session_v2 import validate

ROOT = Path(__file__).resolve().parents[1]
NAME = re.compile(r"[A-Za-z0-9_-]+")
REFERENCE = re.compile(r"\$\{([A-Za-z_][A-Za-z_0-9]*)\}")
TOOLS = ("rtls", "rtcat", "rtcon", "rtact", "rtdeact", "rtexit")


def native_tools():
    tools = {name: shutil.which(name) for name in TOOLS}
    server = shutil.which("omniNames")
    if not server or not all(tools.values()):
        raise ValueError("Windows omniNames and all rtshell executables must be on PATH")
    return tools, server


def token(value):
    if not NAME.fullmatch(value):
        raise ValueError(f"Unsafe or unsupported identifier: {value!r}")
    return value


def clean(value):
    if any(character in value for character in '\r\n%!"'):
        raise ValueError(f"Unsupported characters in Windows deployment value: {value!r}")
    return value


def render(args):
    if os.name != "nt":
        raise ValueError("Run the Windows native generator with Windows Python")
    import ctypes
    from ctypes import wintypes

    final = args.session.resolve()
    data = final.read_bytes()
    design = json.loads(data)
    validate(design)
    session_id = token(design["id"])
    host, separator, port = args.nameserver.partition(":")
    if host not in ("localhost", "127.0.0.1") or not separator or not port.isascii() or not port.isdecimal() or not 1 <= int(port) <= 65535:
        raise ValueError("--nameserver must be a localhost or 127.0.0.1 endpoint with a valid port")
    tools, server = native_tools()
    output = args.output.resolve()
    context = "rtcagent_" + session_id + ".cxt"
    bindings = {**os.environ, "WORKSPACE_ROOT": str(ROOT)}
    for entry in args.bind:
        key, separator, value = entry.partition("=")
        if not separator or not value:
            raise ValueError("--bind expects NAME=VALUE")
        bindings[key] = value

    def resolve(value):
        return REFERENCE.sub(lambda match: bindings[match[1]], value)

    split = ctypes.windll.shell32.CommandLineToArgvW
    split.argtypes = (wintypes.LPCWSTR, ctypes.POINTER(ctypes.c_int))
    split.restype = ctypes.POINTER(wintypes.LPWSTR)
    release = ctypes.windll.kernel32.LocalFree
    release.argtypes = (wintypes.HLOCAL,)
    release.restype = wintypes.HLOCAL
    stdin_files = {}
    for value in args.stdin_file:
        identifier, separator, path = value.partition("=")
        source = Path(path).resolve()
        if not separator or not source.is_file() or identifier in stdin_files:
            raise ValueError("--stdin-file requires one existing input file per ID (ID=PATH)")
        stdin_files[identifier] = str(source)
    fixed_ports = {}
    for value in args.rtc_port:
        identifier, separator, number = value.partition("=")
        if not separator or not number.isascii() or not number.isdecimal() or not 1 <= int(number) <= 65535:
            raise ValueError("--rtc-port expects ID=PORT (1-65535)")
        if identifier in fixed_ports or int(number) in fixed_ports.values() or int(number) == int(port):
            raise ValueError("RTC port assignments must be unique and differ from the NameService port")
        fixed_ports[identifier] = int(number)
    nodes = {}
    configurations = {}
    ports = {}
    for component in design["components"]:
        identifier, item = token(component["id"]), component["data"]
        if identifier in nodes or identifier == "nameserver":
            raise ValueError(f"Duplicate or reserved component ID: {identifier}")
        deployment = item["deployment"]
        name, instance = token(item["name"]), token(item["instanceName"])
        if (item["moduleKind"] != "rtc" or deployment["host"] != args.host
                or instance != name + "0" or any(port["portType"] != "data" for port in item["ports"])):
            raise ValueError(f"{identifier}: expected local RTC with default instance name and DataPorts only")
        if any(node["instance"] == instance for node in nodes.values()):
            raise ValueError(f"{identifier}: duplicate instance {instance}")
        ns = resolve(item.get("rtcConf", {}).get("corbaNameServers") or args.nameserver)
        if ns != args.nameserver:
            raise ValueError(f"{identifier}: NameService differs from --nameserver")
        executable = Path(resolve(deployment["executable"]))
        wd = Path(resolve(deployment["workingDirectory"]))
        if not executable.is_absolute() or executable.suffix.lower() != ".exe" or not executable.is_file() or not wd.is_dir() or not wd.is_absolute():
            raise ValueError(f"{identifier}: expected absolute Windows .exe and working directory")
        text = deployment.get("arguments") or ""
        count = ctypes.c_int()
        argv = split("rtc " + text, ctypes.byref(count))
        if not argv:
            raise ValueError(f"{identifier}: invalid command line")
        try:
            arguments = [resolve(argv[i]) for i in range(1, count.value)]
        finally:
            release(argv)
        if any(argument == "-f" or argument.startswith("-o") for argument in arguments):
            raise ValueError(f"{identifier}: manager overrides require the detailed procedure")
        env = dict(line.split("=", 1) for line in (deployment.get("environment") or "").splitlines() if line)
        environment = {key: resolve(value) for key, value in env.items()}
        basic = (item.get("rtcBuilder") or {}).get("basic") or {}
        language = str(basic.get("Language") or item.get("language") or "").strip().lower()
        if language == "lua":
            if identifier not in fixed_ports:
                raise ValueError(f"{identifier}: Windows RTM-Lua requires --rtc-port {identifier}=PORT")
            environment = {key.upper() if key.upper() in ("LUA_PATH", "LUA_CPATH") else key: value
                           for key, value in environment.items()}
            for key in ("LUA_PATH", "LUA_CPATH"):
                if not environment.get(key):
                    raise ValueError(f"{identifier}: set {key} in the approved deployment environment")
                environment[key] = environment[key].replace("/", chr(92))
            arguments = ["-e", "io.stdout:setvbuf('no')", *arguments]
        path = output / "runtime-config" / identifier
        rtc_conf = path / "rtc.conf"
        properties = path / "component.conf"
        preferences = item.get("configuration", [])
        category = token(item.get("category") or item.get("profileMetadata", {}).get("category") or "example")
        configurations[properties] = "".join(f'conf.default.{token(prop["name"])}: {clean(str(prop["value"]))}\n'
                                               for prop in preferences)
        config_file = properties.as_posix()
        if language == "java" and preferences:
            try:
                config_file = Path(os.path.relpath(properties, wd)).as_posix()
            except ValueError as error:
                raise ValueError(f"{identifier}: Java RTC working directory and generated configuration must share a drive") from error
        configurations[rtc_conf] = "\n".join([
            f"corba.nameservers: {ns}", "manager.shutdown_auto: NO", "manager.shutdown_on_nortcs: NO",
            "naming.formats: " + context + "/%n.rtc", f"corba.endpoints: 127.0.0.1:{fixed_ports.get(identifier, 0)}",
            "",
        ])
        if language != "java" or preferences:
            configurations[rtc_conf] += f"{category}.{instance}.config_file: {config_file}\n"
        if language == "lua":
            configurations[rtc_conf] += "manager.corba_servant: NO\n"
        if identifier in stdin_files and (name != "ConsoleIn" or identifier in args.interactive):
            raise ValueError("--stdin-file is for a dedicated, non-interactive ConsoleIn")
        nodes[identifier] = dict(id=identifier, language=language, name=name, instance=instance,
            workingDirectory=str(wd), rtcPort=fixed_ports.get(identifier),
            command=[str(executable), *arguments, "-f", str(rtc_conf)], environment=environment,
            componentConf=str(properties), ecIndex=0, inputBlocking=name == "ConsoleIn",
            interactive=identifier in args.interactive, stdinFile=stdin_files.get(identifier))
        ports[identifier] = {port["id"]: port for port in item["ports"]}
    if (set(args.interactive) | stdin_files.keys() | fixed_ports.keys()) - nodes.keys() or not nodes:
        raise ValueError("Expected RTCs and known input component IDs")
    predecessors = {key: [] for key in nodes}
    edges = []
    for edge in design["edges"]:
        source, target = edge["source"], edge["target"]
        a, b = ports[source][edge["sourceHandle"]], ports[target][edge["targetHandle"]]
        if a["dataType"] != b["dataType"] or edge["data"].get("properties"):
            raise ValueError("Only matching standard CORBA DataPorts are supported")
        predecessors[target].append(source)
        edges.append(dict(id=token(edge["id"]), kind="data", source=source, target=target,
                          sourcePort=token(a["name"]), targetPort=token(b["name"]), dataType=a["dataType"]))
    order = list(graphlib.TopologicalSorter(predecessors).static_order())
    for path in [str(final), str(output), sys.executable, server, *tools.values(), *args.dll_dir]:
        clean(path)
    if output.exists():
        raise ValueError("Use a new output directory to preserve any running system's records")
    scripts = output / "scripts"
    scripts.mkdir(parents=True)
    for path, content in configurations.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="mbcs")
    manifest = dict(runtimeMode="windows-native-v2", sessionId=session_id, finalSession=str(final),
        finalSessionSha256=hashlib.sha256(data).hexdigest(), python=sys.executable,
        nameserver=args.nameserver, omniNames=server, context=context, rtshell=tools,
        dllDirectories=args.dll_dir, nodes=list(nodes.values()), edges=edges, activationOrder=list(reversed(order)),
        deactivationOrder=order, namingDataDirectory=str(output / "runtime-state/nameserver"),
        processDirectory=str(output / "runtime-state"), logDirectory=str(output / "logs"))
    write_direct_batches(ROOT, scripts, manifest)
    (scripts / "runtime-settings.json").write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
    print(f"Generated Windows lifecycle batches for {len(nodes)} RTCs and {len(edges)} connections: {scripts}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--session", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path, help="New directory for batches and ownership records")
    parser.add_argument("--host", required=True, help="Approved local Windows host label")
    parser.add_argument("--nameserver", default="localhost:2809")
    parser.add_argument("--bind", action="append", default=[])
    parser.add_argument("--dll-dir", action="append", default=[])
    parser.add_argument("--rtc-port", action="append", default=[], metavar="ID=PORT",
                        help="Set a dedicated loopback IIOP port; required for Lua RTCs")
    parser.add_argument("--stdin-file", action="append", default=[], metavar="ID=PATH")
    parser.add_argument("--interactive", action="append", default=[], metavar="ID",
                        help="Open a visible input console for this RTC")
    try:
        render(parser.parse_args(argv))
    except (OSError, ValueError, KeyError, graphlib.CycleError) as error:
        parser.exit(1, f"Generation failed: {error}\n")


if __name__ == "__main__":
    main()
