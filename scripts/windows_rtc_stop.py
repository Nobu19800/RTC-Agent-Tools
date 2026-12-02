"""Record native RTC bindings and stop only processes owned by this deployment."""
import json
from pathlib import Path
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
SETTINGS = HERE / "runtime-settings.json"


def invoke(command, timeout=7):
    try:
        return subprocess.run(command, timeout=timeout, capture_output=True, text=True, errors="replace")
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(command, 124, "", "deadline expired")


def binding(config, node, mode, *args):
    return invoke([sys.executable, str(HERE / "check_naming.py"), config["nameserver"], mode,
                   config["context"], node["instance"] + ".rtc", *map(str, args)])


def process(node, mode, *args):
    return invoke(["powershell.exe", "-NoProfile", "-File", str(HERE / "Start-OwnedRtc.ps1"),
                   "-Mode", mode, "-Node", node["id"], *map(str, args)], timeout=22 if mode == "Cleanup" else 15)


def require(result, action):
    if result.returncode:
        raise ValueError(f"{action}: {result.stderr.strip() or result.stdout.strip() or result.returncode}")
    return result.stdout.strip()


def rtc_ior(config, node):
    result = binding(config, node, "--binding-ior")
    return None if result.returncode == 1 else require(result, "resolve binding")


def record(config, node):
    require(process(node, "Check"), "check process ownership")
    saved = Path(config["processDirectory"]) / f'{node["id"]}.ior'
    if saved.exists():
        if saved.read_text(encoding="ascii").strip() != rtc_ior(config, node):
            raise ValueError("RTC registration differs from existing ownership record")
        return
    ior, *ports = require(binding(config, node, "--binding-ior", "--ports"), "resolve binding").splitlines()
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
        if ior is None and not pid_record.exists():
            return
        raise ValueError("no saved IOR; review ownership manually")
    expected = saved.read_text(encoding="ascii").strip()
    if ior is not None:
        if ior != expected:
            raise ValueError("RTC binding IOR no longer matches")
        require(process(node, "Check"), "check process ownership")
        tools = config["rtshell"]
        state = invoke([tools["rtls"], "-l", node["path"]], timeout=3)
        if state.stdout.split()[:1] == ["Active"]:
            invoke([tools["rtdeact"], "-e", str(node["ecIndex"]), node["path"]], timeout=3)
        current = rtc_ior(config, node)
        if current is not None and current != expected:
            raise ValueError("binding changed during deactivation")
        if current is not None:
            invoke([tools["rtexit"], node["path"]], timeout=3)
        deadline = time.monotonic() + 2
        while (ior := rtc_ior(config, node)) == expected and time.monotonic() < deadline:
            time.sleep(0.25)
        if ior is not None and (ior != expected or not node.get("inputBlocking")):
            raise ValueError("registration remains; inspect without forcing termination")
    # Cleanup checks PID, executable and start time again and terminates via its process handle.
    if ior is not None:
        print(f'{node["id"]}: normal CORBA stop did not unregister; using owned-process fallback')
    require(process(node, "Cleanup"), "clean up owned process")
    if ior is not None:
        require(binding(config, node, "--unbind-ior", saved), "remove matching stale binding")
    saved.unlink()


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
