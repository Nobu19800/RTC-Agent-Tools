"""Render Windows lifecycle batches for a confirmed RTC-only WSL2 deployment."""
import hashlib
import heapq
import ipaddress
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys

from scripts.direct_runtime_batches import COMMON


TEMPLATES = Path(__file__).parent / "templates" / "wsl-runtime"
TOKEN = r"[A-Za-z0-9_-]+"
PORT = r"[A-Za-z0-9_.-]+"
VAR = re.compile(r"\$\{([A-Za-z_][A-Za-z_0-9]*)\}")


def require(pattern, value, label):
    if not isinstance(value, str) or not re.fullmatch(pattern, value):
        raise ValueError(f"Invalid {label}: {value!r}")
    return value


def binding(value):
    key, separator, result = value.partition("=")
    require(r"[A-Za-z_][A-Za-z_0-9]*", key, "binding name")
    if not separator:
        raise ValueError(f"Expected NAME=VALUE: {value!r}")
    return key, result


def render(args):
    final = args.session.resolve()
    content = final.read_bytes()
    design = json.loads(content)
    if design.get("version") != 2 or not design.get("components"):
        raise ValueError("Expected a confirmed v2 session with components")
    context = (require(TOKEN, args.context_prefix, "naming context prefix") + "_"
               + require(TOKEN, design["id"], "session ID") + ".cxt")
    distro = require(TOKEN, args.distro, "WSL distribution")
    host = require(PORT, args.host, "deployment host")
    windows_ns = require(r"[A-Za-z0-9_.-]+:[0-9]+", args.windows_ns, "Windows client NameService")
    wsl_ns = require(r"[A-Za-z0-9_.-]+:[0-9]+", args.wsl_ns, "WSL client NameService")
    wsl_ip = args.wsl_ip
    if wsl_ip == "auto":
        server_ip = str(ipaddress.IPv4Address(wsl_ns.rsplit(":", 1)[0]))
        try:
            routes = json.loads(subprocess.check_output(
                ["wsl.exe", "-d", distro, "-e", "ip", "-j", "-4", "route", "get", server_ip],
                timeout=10,
            ))
        except subprocess.SubprocessError as error:
            raise ValueError(f"Cannot resolve the WSL source IP: {error}") from error
        sources = {route.get("prefsrc") for route in routes if route.get("prefsrc")}
        if len(sources) != 1:
            raise ValueError("The WSL route has no unique source address; specify --wsl-ip explicitly")
        wsl_ip = sources.pop()
    wsl_ip = require(r"[0-9.]+", wsl_ip, "WSL IOR address")
    ipaddress.IPv4Address(wsl_ip)
    bindings = dict(binding(value) for value in args.bind)
    extra_env = {}
    preloads = {}
    for options, destination in ((args.env, extra_env), (args.preload, preloads)):
        for option in options:
            node, sep, value = option.partition(":")
            if not sep or not value:
                raise ValueError(f"Expected COMPONENT:VALUE: {option}")
            destination.setdefault(node, []).append(value)
    known_input = set(args.fifo_input)
    error_stop = set(args.fifo_error_stop)
    term_stop = set(args.fifo_term_stop)
    if error_stop - known_input:
        raise ValueError("--fifo-error-stop requires --fifo-input for the same component")
    if term_stop - known_input or term_stop & error_stop:
        raise ValueError("--fifo-term-stop requires --fifo-input and excludes --fifo-error-stop")
    components = {}
    instances = set()
    files = {}
    addresses = {}
    ior_ports = {}
    term_ports = {}

    def resolve(value):
        return VAR.sub(lambda match: bindings[match[1]], value)

    for component in design["components"]:
        node = require(TOKEN, component["id"], "component ID")
        data = component["data"]
        deployment = data["deployment"]
        if data["moduleKind"] != "rtc" or deployment["host"] != host:
            raise ValueError(f"{node} is outside the selected RTC-only WSL2 deployment")
        name = require(TOKEN, data["name"], "module name")
        if name == "ConsoleIn" and (node not in known_input or node not in error_stop | term_stop):
            print(f"Warning: {node} is ConsoleIn. Check --fifo-input and the language-specific "
                  "stop mode in docs/agents/openrtm-samples.md.", file=sys.stderr)
        if node in error_stop and name != "ConsoleIn":
            raise ValueError(f"{node}: --fifo-error-stop is for ConsoleIn")
        if node in term_stop and (name != "ConsoleIn" or str(data.get("language", "")).lower() not in ("java", "lua")):
            raise ValueError(f"{node}: --fifo-term-stop is for dedicated Java or Lua ConsoleIn")
        instance = require(TOKEN, data["instanceName"], "instance name")
        if node in components or instance in instances:
            raise ValueError(f"Duplicate ID or instance: {node}/{instance}")
        components[node] = data
        instances.add(instance)

        executable = resolve(deployment["executable"])
        workdir = resolve(deployment["workingDirectory"])
        if not executable or not workdir.startswith("/"):
            raise ValueError(f"{node}: specify an executable and absolute WSL working directory")
        command = [executable, *(resolve(arg) for arg in shlex.split(deployment.get("arguments", "")))]
        base_config = ""
        if "-f" in command[1:]:
            index = command.index("-f", 1)
            if command.count("-f") != 1 or index + 1 == len(command) or command[index + 1].startswith("-"):
                raise ValueError(f"{node}: expected one -f FILE")
            base_config = command[index + 1]
            del command[index:index + 2]
        if any(arg.startswith(("-f", "-o")) for arg in command[1:]):
            raise ValueError(f"{node}: use -f FILE and put Manager overrides in that file")
        env = dict(binding(line) for line in deployment.get("environment", "").splitlines() if line.strip())
        env.update(binding(line) for line in extra_env.get(node, []))
        env.setdefault("ORBnativeCharCodeSet", "UTF-8")
        if str(data.get("language", "")).lower() == "python" or re.fullmatch(
                r"python(?:\d+(?:\.\d+)*)?", Path(executable).name):
            env.setdefault("PYTHONUNBUFFERED", "1")
        config = data.get("rtcConf", {})
        configured_ns = config.get("corbaNameServers")
        if configured_ns is not None and resolve(configured_ns) not in ("", "localhost", wsl_ns):
            raise ValueError(f"{node}: NameService conflicts with the selected WSL endpoint")
        endpoint = config.get("corbaEndpoints") or f"{wsl_ip}:0"
        require(r"[A-Za-z0-9_.-]+:[0-9]+", endpoint, "RTC IOR endpoint")
        if endpoint.rsplit(":", 1)[1] in ("2809", "2810"):
            raise ValueError(f"{node}: RTC endpoint uses a reserved port")
        addresses[node] = endpoint.rsplit(":", 1)[0]
        endpoint_port = int(endpoint.rsplit(":", 1)[1])
        language = str(data.get("language") or ((data.get("rtcBuilder") or {}).get("basic") or {}).get("Language") or "").strip().lower()
        if not 0 <= endpoint_port < 65536:
            raise ValueError(f"{node}: invalid RTC IOR port")
        if language == "java" or (language == "lua" and endpoint_port > 0):
            ior_ports[node] = endpoint_port
        if node in term_stop:
            port = int(endpoint.rsplit(":", 1)[1])
            if not 0 < port < 65536 or port in (2809, 2810) or port in term_ports.values():
                raise ValueError(f"{node}: --fifo-term-stop requires a unique fixed corbaEndpoints port")
            term_ports[node] = port
        auto = require(r"YES|NO", config.get("managerShutdownAuto") or "YES", "manager shutdown")
        lines = [
            f"corba.nameservers: {wsl_ns}",
            f"corba.endpoints: {endpoint}",
            f"naming.formats: {context}/%n.rtc",
            f"manager.shutdown_auto: {auto}",
            "manager.shutdown_on_nortcs: YES",
            "logger.enable: NO",
        ]
        modules = [require(r"[^,\r\n]+", resolve(module), "preload module")
                   for module in preloads.get(node, [])]
        component_config_key = ""
        if data.get("configuration"):
            category = require(PORT, data.get("category") or data.get("profileMetadata", {}).get("category"),
                               f"{node} configuration category (use the category from the RTC profile)")
            component_config_key = f"{category}.{instance}.config_file"
            values = []
            for option in data["configuration"]:
                key = require(PORT, option["name"], "configuration key")
                value = require(r"[^\r\n]*", resolve(option.get("value", option.get("defaultValue", ""))),
                                "configuration value")
                values.append(f"conf.default.{key}: {value}")
            files[f"config/{node}.component.conf"] = "\n".join(values) + "\n"
        files[f"config/{node}.conf"] = "\n".join(lines) + "\n"
        files[f"config/{node}.sh"] = "\n".join([
            f"context={shlex.quote(context)}",
            f"workdir={shlex.quote(workdir)}",
            f"base_config={shlex.quote(base_config)}",
            f"preloads=({shlex.join(modules)})",
            f"stdin_mode={'fifo' if node in known_input else 'null'}",
            f"component_config_relative={1 if language == 'java' else 0}",
            f"component_config_key={shlex.quote(component_config_key)}",
            f"command=({shlex.join(command)})",
            f"environment=({shlex.join(f'{key}={resolve(value)}' for key, value in env.items())})",
        ]) + "\n"
    if (known_input | extra_env.keys() | preloads.keys()) - components.keys():
        raise ValueError("A deployment option refers to an unknown component")

    def endpoint_for(node):
        return f"%RTC_NS_ROOT%/%RTC_CONTEXT%/{components[node]['instanceName']}.rtc"

    links = []
    predecessors = {node: set() for node in components}
    edge_ids = set()
    for edge in design["edges"]:
        edge_id = require(TOKEN, edge["id"], "edge ID")
        if edge_id in edge_ids:
            raise ValueError(f"Duplicate edge: {edge_id}")
        edge_ids.add(edge_id)
        source, target = edge["source"], edge["target"]
        ports = []
        for side, node in (("source", source), ("target", target)):
            candidates = [p for p in components[node]["ports"] if p["id"] == edge[f"{side}Handle"]]
            if len(candidates) != 1:
                raise ValueError(f"{edge_id}: resolve the {side} port unambiguously")
            ports.append(candidates[0])
        a, b = ports
        if (edge["data"]["connectionType"] != "data" or a["direction"] != "out"
                or b["direction"] != "in" or not a.get("dataType")
                or any(p.get("portType") != "data" for p in ports)
                or edge["data"].get("transport") not in (None, "corba", "corba_cdr")):
            raise ValueError(f"{edge_id}: requires a dedicated service or transport/serializer procedure")
        types = [require(r"[A-Za-z0-9_:/.-]+", port.get("dataType"), "data type") for port in ports]
        properties = edge["data"].get("properties", {})
        if not isinstance(properties, dict):
            raise ValueError(f"{edge_id}: properties must be an object")
        if types[0] != types[1] and properties.get("dataport.marshaling_type", "cdr") in ("", "cdr"):
            raise ValueError(f"{edge_id}: different types require an explicit custom dataport.marshaling_type")
        if properties:
            fields = []
            for key, value in properties.items():
                key = require(r"dataport\.[A-Za-z0-9_.-]+", key, "connector property")
                value = require(r"[^\r\n\t]+", value, "connector property value")
                fields.append(f"{key}\t{value}\n")
            files[f"config/{edge_id}.connector.tsv"] = "".join(fields)
        ports = [f"{endpoint_for(node)}:{require(PORT, port['name'], 'port name')}"
                 for node, port in zip((source, target), ports)]
        links.append((edge_id, *ports, *types, bool(properties)))
        predecessors[target].add(source)
    remaining = {n: len(p) for n, p in predecessors.items()}
    ready = [n for n in remaining if remaining[n] == 0]
    heapq.heapify(ready)
    order = []
    while ready:
        node = heapq.heappop(ready)
        order.append(node)
        for target, sources in predecessors.items():
            if node in sources:
                remaining[target] -= 1
                if remaining[target] == 0:
                    heapq.heappush(ready, target)
    if len(order) != len(components):
        raise ValueError("A cyclic graph needs an explicitly reviewed lifecycle order")

    output = args.output.resolve()
    session_path = os.path.relpath(final, output).replace("%", "%%")
    if not session_path.isascii():
        raise ValueError("Use ASCII path segments between the session and output directory")
    settings = (TEMPLATES / "settings.bat").read_text(encoding="utf-8")
    for key, value in {
        "DISTRO": distro, "WINDOWS_NS": windows_ns, "CONTEXT": context,
        "SESSION": "%~dp0" + session_path,
        "DIGEST": hashlib.sha256(content).hexdigest(),
    }.items():
        settings = settings.replace(f"@{key}@", value)
    files["settings.bat"] = settings
    files["wsl_rtc_process.sh"] = (TEMPLATES / "wsl_rtc_process.sh").read_text(encoding="utf-8")
    if known_input:
        for name in ("console_input.sh", "console_output.sh"):
            files[name] = (TEMPLATES / name).read_text(encoding="utf-8")
    files["check_naming.py"] = (TEMPLATES / "check_naming.py").read_text(encoding="utf-8")
    files["Start-WslRtc.ps1"] = (TEMPLATES / "Start-WslRtc.ps1").read_text(encoding="utf-8")
    files["runtime_checks.bat"] = COMMON.replace(
        'powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0Start-OwnedRtc.ps1" -Mode Check -Node "%~5" >>"%RTC_LOG%" 2>&1',
        'wsl.exe -d %RTC_WSL_DISTRO% -e bash ./wsl_rtc_process.sh check %~5',
    ).replace('%RTC_SESSION%_%~5', '%RTC_CONTEXT%_%~5').replace(
        'call "%RTLS%" "%RTC_NS_ROOT%/"', 'python "%~dp0check_naming.py" "%RTC_NS_ROOT:~1%"',
    )

    check = 'call "%~dp0runtime_checks.bat"'
    wsl = 'wsl.exe -d %RTC_WSL_DISTRO% -e bash ./wsl_rtc_process.sh'
    lookup = {n: f'python "%~dp0check_naming.py" "%RTC_NS_ROOT:~1%" "%RTC_CONTEXT%" '
                 f'"{components[n]["instanceName"]}.rtc"' for n in components}
    owned = {n: [
        f'python "%~dp0check_naming.py" "%RTC_NS_ROOT:~1%" --owned "%RTC_CONTEXT%" '
        f'"{components[n]["instanceName"]}.rtc" "{components[n]["name"]}" "{addresses[n]}" >"%RTC_QUERY%" || goto failed',
        'set "RTC_PORT="',
        'set /p RTC_PORT=<"%RTC_QUERY%"',
        'if not defined RTC_PORT goto failed',
        f'{wsl} check {n} %RTC_PORT% || goto failed',
    ] for n in components}
    for node, port in ior_ports.items():
        instance = components[node]["instanceName"]
        owned[node] = [
            f'python "%~dp0check_naming.py" "%RTC_NS_ROOT:~1%" --owned-ior-endpoint "%RTC_CONTEXT%" '
            f'"{instance}.rtc" "{addresses[node]}" {port} >"%RTC_QUERY%" || goto failed',
            'set "RTC_PORT="',
            'set /p RTC_PORT=<"%RTC_QUERY%"',
            'if not defined RTC_PORT goto failed',
            f'{wsl} check {node} %RTC_PORT% || goto failed',
        ]
    ior_commands = {}
    for node, port in term_ports.items():
        instance = components[node]["instanceName"]
        ior_file = f'"%~dp0logs\\{node}.ior"'
        probe = f'python "%~dp0check_naming.py" "%RTC_NS_ROOT:~1%"'
        options = f'"%RTC_CONTEXT%" "{instance}.rtc" {ior_file}'
        same = f"{probe} --same-ior {options}"
        verify_pid = f'{wsl} check {node} {port} || goto failed'
        owned[node] = [f"{same} || goto failed", verify_pid]
        ior_commands[node] = (
            [verify_pid, f'{probe} --record-ior {options} "{addresses[node]}" {port} || goto failed'],
            [f"{same} || goto failed", f'{wsl} term {node} || goto failed',
             f'{probe} --unbind-ior {options} "%~dp0logs/stop-timing.tsv" "{node}" || goto failed',
             f'if exist {ior_file} del {ior_file}'],
        )
    edge_designs = {item["id"]: item for item in design["edges"]}
    attached = []
    stop_disconnect = []
    for edge, a, b, source_type, target_type, custom in links:
        source, target = (path.rsplit("/", 1)[1].split(":") for path in (a, b))
        assertion = (f'python "%~dp0check_naming.py" "%RTC_NS_ROOT:~1%" --connected "%RTC_CONTEXT%" '
                     f'"{source[0]}" "{source[1]}" "{target[0]}" "{target[1]}" "{source_type}" "{target_type}"')
        connect = f'call "%RTCON%" -d -n "{edge}" "{a}" "{b}"'
        if custom:
            assertion += f' "%~dp0config\\{edge}.connector.tsv"'
            connect = assertion.replace(" --connected ", " --connect ", 1)
        attached.append((assertion, edge, connect))
        edge_design = edge_designs[edge]
        source_id, target_id = edge_design["source"], edge_design["target"]
        if custom and any(str(components[node].get("language", "")).lower() == "lua"
                          for node in (source_id, target_id)):
            for node in (source_id, target_id):
                stop_disconnect += [lookup[node], "if errorlevel 2 goto failed",
                                    f"if errorlevel 1 goto disconnected_{edge}", *owned[node]]
            disconnect = assertion.replace(" --connected ", " --disconnect ", 1)
            stop_disconnect += [f"{disconnect} || goto failed", f":disconnected_{edge}"]
    stages = {name: [] for name in ("start_rtcs", "connect_ports", "activate_rtcs", "deactivate_rtcs", "stop_rtcs")}
    for node in order:
        path = endpoint_for(node)
        stages["start_rtcs"] += [
            lookup[node],
            "if errorlevel 2 goto failed",
            f"if errorlevel 1 goto launch_{node}",
            *owned[node],
            f"goto started_{node}",
            f":launch_{node}",
            f'powershell.exe -NoProfile -File "%~dp0Start-WslRtc.ps1" '
            f'-Distribution %RTC_WSL_DISTRO% -Component {node} || goto failed',
            f'{check} wait_state "{path}" Inactive || goto failed',
            *(ior_commands[node][0] if node in ior_commands else owned[node]),
            f':started_{node}',
        ]
    for stage in ("connect_ports", "activate_rtcs"):
        for node in order:
            stages[stage] += owned[node]
    for assertion, edge, connect in attached:
        stages["connect_ports"] += [
            assertion,
            "if errorlevel 2 goto failed",
            f"if not errorlevel 1 goto connected_{edge}",
            f'{connect} || goto failed',
            f"{assertion} || goto failed",
            f":connected_{edge}",
        ]
        stages["activate_rtcs"].append(f"{assertion} || goto failed")
    for node in reversed(order):
        path = endpoint_for(node)
        # In RTM-Lua, the first blocking read can prevent further CORBA state queries.
        wait_active = [] if node in term_ports and components[node]["language"].lower() == "lua" else [
            f'{check} wait_state "{path}" Active || goto failed',
        ]
        stages["activate_rtcs"] += [
            f'{check} state "{path}" || goto failed',
            f'if "%RTC_STATE%"=="Active" goto active_{node}',
            f'call "%RTACT%" "{path}" || goto failed',
            *wait_active,
            f':active_{node}',
        ]
    stages["stop_rtcs"] += stop_disconnect
    for node in order:
        path = endpoint_for(node)
        deactivate = [
            *owned[node],
            f'{check} state "{path}" || goto failed',
            f'if "%RTC_STATE%"=="Inactive" goto inactive_{node}',
            f'call "%RTDEACT%" "{path}" || goto failed',
            f'{check} wait_state "{path}" Inactive || goto failed',
            f':inactive_{node}',
        ]
        stages["deactivate_rtcs"] += deactivate
        if node in ior_commands:
            stages["stop_rtcs"] += ior_commands[node][1]
            continue
        stop_transition = deactivate
        if node in error_stop:
            stop_transition = [
                *owned[node],
                f'{check} state "{path}" || goto failed',
                f'if "%RTC_STATE%"=="Inactive" goto exit_rtc_{node}',
                f'if "%RTC_STATE%"=="Error" goto exit_rtc_{node}',
                'if not "%RTC_STATE%"=="Active" goto failed',
                f'{wsl} input "{node}" __rtc_stop__ || goto failed',
                f'{check} wait_state "{path}" Error || goto failed',
                f'echo ConsoleIn {node}: Error state confirmed.',
                f':exit_rtc_{node}',
            ]
        stages["stop_rtcs"] += [
            lookup[node],
            "if errorlevel 2 goto failed",
            f"if errorlevel 1 goto exited_{node}",
            *stop_transition,
            f'call "%RTEXIT%" "{path}" || goto failed',
            f':exited_{node}',
            lookup[node].replace(' "%RTC_CONTEXT%"', ' --wait-absent "%RTC_CONTEXT%"', 1)
            + f' "%~dp0logs/stop-timing.tsv" "{node}" || goto failed',
            f'{wsl} terminate-after-unregister "{node}" || goto failed',
        ]
    stages["start_rtcs"].append(f"echo Registered and verified: {len(components)}/{len(components)} RTCs")
    stages["connect_ports"].append(f"echo Verified connections: {len(links)}/{len(links)}")
    activation_requests = sum(
        node in term_ports and components[node]["language"].lower() == "lua" for node in order
    )
    active_count = len(components) - activation_requests
    summary = f"Active confirmed: {active_count}/{len(components)}, connections: {len(links)}/{len(links)}"
    if activation_requests:
        summary += f", activation accepted without state readback: {activation_requests}"
    stages["activate_rtcs"].append("echo " + summary)
    stages["run_rtcs"] = [
        command
        for stage in ("start_rtcs", "connect_ports", "activate_rtcs")
        for command in [f"set RTC_STAGE={stage}", *stages[stage]]
    ]
    for name, commands in stages.items():
        files[f"{name}.bat"] = "\n".join([
            "@echo off",
            "setlocal DisableDelayedExpansion", 'pushd "%~dp0" || exit /b 1',
            'if /i "%~1"=="--plan" goto plan',
            'call "%~dp0settings.bat"',
            'set "RTC_STARTED=%TIME%"', 'set "RTC_STAGE=preflight"',
            f'{check} check_design || goto failed', f'{check} wait_ns || goto failed',
            *([f'set RTC_STAGE={name}'] if name != 'run_rtcs' else []),
            *commands, 'set "RTC_ENDED=%TIME%"',
            *[f'for /f "tokens=1-4 delims=:., " %%a in ("%RTC_{key}: =0%") do '
              f'set /a "RTC_{key}_CS=(((1%%a-100)*60+1%%b-100)*60+1%%c-100)*100+1%%d-100"'
              for key in ("STARTED", "ENDED")],
            'set /a "RTC_DURATION=(RTC_ENDED_CS-RTC_STARTED_CS+8640000) %% 8640000"',
            'set /a "RTC_SECONDS=RTC_DURATION/100,RTC_FRACTION=100+RTC_DURATION %% 100"',
            f'echo {name}: %RTC_SECONDS%.%RTC_FRACTION:~-2%s, logs: "%~dp0logs"',
            'del "%RTC_QUERY%" 2>nul', "popd", "exit /b 0", ":failed",
            'if exist "%RTC_QUERY%" type "%RTC_QUERY%"',
            f"echo {name} failed at %RTC_STAGE%. See logs/. 1>&2", "popd", "exit /b 1",
            ":plan", "if not exist logs mkdir logs",
            f'copy /y "%~f0" "logs\\{name}.plan.txt" >nul || (popd & exit /b 1)',
            f'echo Plan saved to "%~dp0logs\\{name}.plan.txt"', "popd", "exit /b 0", "",
        ])
    for name, mode, arguments in (("status_rtcs", "--status", ""), ("set_config", "--set-config", " %*")):
        files[f"{name}.bat"] = "\n".join([
            "@echo off", "setlocal DisableDelayedExpansion",
            'call "%~dp0settings.bat"',
            f'{check} check_design || exit /b 1',
            'del "%RTC_QUERY%" 2>nul',
            f'python "%~dp0check_naming.py" "%RTC_NS_ROOT:~1%" {mode}{arguments}',
            "exit /b %errorlevel%", "",
        ])
    files["README-runtime.txt"] = "\n".join([
        "WSL2 RTC lifecycle batches", f"Distribution: {distro}", f"Naming context: {context}",
        f"Shared NameService: Windows {windows_ns}; WSL2 {wsl_ns}",
        "From PowerShell in this directory, run the following as authorized:",
        r"  .\run_rtcs.bat (start, connect, activate)",
        r"  .\start_rtcs.bat", r"  .\connect_ports.bat", r"  .\activate_rtcs.bat",
        r"  .\deactivate_rtcs.bat", r"  .\stop_rtcs.bat",
        r"  .\status_rtcs.bat",
        r"  .\set_config.bat <component-ID> <parameter> <value>",
        "Use --plan to save the batch plan in logs/. Logs are in logs/.",
        "Per-RTC registration and process wait timings: logs/stop-timing.tsv.",
        "The Windows shared NameService must already be available; rtshell, Python and WSL2 are required.",
        "ConsoleIn with a configured FIFO stop mode: run stop_rtcs.bat directly while input is blocked.",
        "FIFO-enabled components: " + (", ".join(sorted(known_input)) or "none"),
        "Error-based stop: " + (", ".join(sorted(error_stop)) or "none"),
        "TERM and matching-IOR cleanup: " + (", ".join(sorted(term_stop)) or "none"),
        "",
    ])
    for name, content in files.items():
        path = output / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content.replace("\n", "\r\n").encode("utf-8") if name.endswith(".bat")
                         else content.encode("utf-8"))
    print(f"Generated five WSL2 lifecycle batches and run_rtcs.bat in {output}")
