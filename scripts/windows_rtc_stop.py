"""Record native RTC bindings and stop only processes owned by this deployment."""
import json
from pathlib import Path
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
SETTINGS = HERE / "runtime-settings.json"
UNREGISTER_WAIT_SECONDS = 8


def invoke(command, timeout=7):
    try:
        return subprocess.run(command, timeout=timeout, capture_output=True, text=True, errors="replace")
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(command, 124, "", "deadline expired")


def binding(config, node, mode, *args):
    command = [sys.executable, str(HERE / "check_naming.py"), config["nameserver"], mode,
               config["context"], node["instance"] + ".rtc", *map(str, args)]
    result = invoke(command)
    if mode == "--binding-ior" and (result.returncode == 124 or "CORBA.TIMEOUT(" in result.stderr):
        result = invoke(command, timeout=12)
    return result


def process(node, mode, *args):
    command = ["powershell.exe", "-NoProfile", "-File", str(HERE / "Start-OwnedRtc.ps1"),
               "-Mode", mode, "-Node", node["id"], *map(str, args)]
    result = invoke(command, timeout=22 if mode == "Cleanup" else 15)
    if result.returncode == 124 and mode in ("Check", "OwnsPort"):
        result = invoke(command, timeout=25)
    return result


def require(result, action):
    if result.returncode:
        raise ValueError(f"{action}: {result.stderr.strip() or result.stdout.strip() or result.returncode}")
    return result.stdout.strip()


def rtc_ior(config, node):
    result = binding(config, node, "--binding-ior")
    return None if result.returncode == 1 and not result.stderr else require(result, "resolve binding")


def record(config, node):
    require(process(node, "Check"), "check process ownership")
    saved = Path(config["processDirectory"]) / f'{node["id"]}.ior'
    if saved.exists():
        if saved.read_text(encoding="ascii").strip() != rtc_ior(config, node):
            raise ValueError("RTC registration differs from existing ownership record")
        return
    ior, *ports = require(binding(config, node, "--binding-ior", "--ports"), "resolve binding").splitlines()
    if node.get("rtcPort"):
        expected = str(node["rtcPort"])
        if expected not in ports or "0" in ports:
            raise ValueError(f"Expected registered IIOP port {expected}, found {ports}")
        ports = [expected]
    for port in ports:
        result = process(node, "OwnsPort", "-Port", port)
        if not result.returncode:
            break
    else:
        detail = result.stderr.strip() if ports else "no IIOP endpoint"
        raise ValueError(f"RTC IOR has no owned listener (ports: {ports}): {detail}")
    with saved.open("x", encoding="ascii") as stream:
        print(ior, file=stream)


def stop(config, node):
    saved = Path(config["processDirectory"]) / f'{node["id"]}.ior'
    pid_record = saved.with_name(node["id"] + "-pid.json")
    ior = rtc_ior(config, node)
    if not saved.is_file():
        if ior is None:
            if pid_record.exists():
                # A partial start may have a process but no CORBA registration yet.
                require(process(node, "Cleanup", "-KeepRecord"), "clean up unregistered owned process")
                if rtc_ior(config, node) is not None:
                    raise ValueError("registration appeared during recovery; IOR ownership was not established")
                pid_record.unlink(missing_ok=True)
            return
        record(config, node)
        print(f'{node["id"]}: recovered IOR from the recorded process and its listening port')
    expected = saved.read_text(encoding="ascii").strip()
    if ior is not None:
        if ior != expected:
            raise ValueError("RTC binding IOR no longer matches")
        ownership = process(node, "Check")
        if ownership.returncode != 3:
            require(ownership, "check process ownership")
            tools = config["rtshell"]
            state = invoke([tools["rtls"], "-l", node["path"]], timeout=3)
            if state.stdout.split()[:1] == ["Active"]:
                invoke([tools["rtdeact"], "-e", str(node["ecIndex"]), node["path"]], timeout=3)
            current = rtc_ior(config, node)
            if current is not None and current != expected:
                raise ValueError("binding changed during deactivation")
            if current is not None:
                invoke([tools["rtexit"], node["path"]], timeout=3)
            deadline = time.monotonic() + UNREGISTER_WAIT_SECONDS
            while (ior := rtc_ior(config, node)) == expected and time.monotonic() < deadline:
                time.sleep(0.25)
        if ior is not None and ior != expected:
            raise ValueError("binding changed during shutdown")
    if ior is not None:
        print(f'{node["id"]}: normal CORBA stop did not unregister; checking owned-process cleanup')
    require(process(node, "Cleanup", "-KeepRecord"), "clean up owned process")
    require(binding(config, node, "--unbind-ior", saved), "remove matching stale binding")
    saved.unlink()
    pid_record.unlink(missing_ok=True)


def main():
    config = json.loads(SETTINGS.read_bytes())
    nodes = {node["id"]: node for node in config["nodes"]}
    if sys.argv[1] == "record":
        record(config, nodes[sys.argv[2]])
        return 0
    failed = False
    for identifier in config["deactivationOrder"]:
        started = time.monotonic()
        try:
            stop(config, nodes[identifier])
            print(f"{identifier}: stopped ({time.monotonic()-started:.1f}s)")
        except (OSError, ValueError) as error:
            failed = True
            print(f"{identifier}: {error}", file=sys.stderr)
    return int(failed)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError) as error:
        raise SystemExit(str(error)) from error
