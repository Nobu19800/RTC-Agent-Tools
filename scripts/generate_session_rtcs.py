"""Export and generate new Python or C++ DataPort-only RTCs from an approved v2 design."""
import argparse
from datetime import datetime, timezone
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time

from validate_session_v2 import validate

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from json_to_rtc_xml import generate as rtc_xml


def profile_for(data):
    name = data["name"]
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", name):
        raise ValueError(f"Invalid generated RTC name: {name}")
    language = {"python": "Python", "c++": "C++"}.get(str(data.get("language", "")).lower())
    if language is None or any(
        port["portType"] != "data" for port in data["ports"]
    ):
        raise ValueError(f"{name}: only new Python or C++ RTCs with DataPorts are supported")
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
        "profileVersion": profile_version, "language": {"kind": language}, "basicInfo": basics,
        "actions": actions, "servicePorts": [],
        "configuration": [{"name": item["name"], "type": item["type"],
                           "defaultValue": item["value"], "widget": item.get("widget", "text")}
                          for item in data.get("configuration", [])],
        "dataPorts": [{"name": port["name"], "type": port["dataType"], "variableName": port["name"],
                       "portType": "DataInPort" if port["direction"] == "in" else "DataOutPort",
                       "position": "LEFT" if port["direction"] == "in" else "RIGHT"}
                      for port in data["ports"]],
    }


def cpp_executable(folder, data, bindings):
    name = data["name"]
    deployment = data["deployment"]

    def expand(value):
        return re.sub(r"\$\{([A-Za-z_][A-Za-z_0-9]*)\}", lambda match: bindings[match[1]], value)

    executable = Path(expand(deployment["executable"]))
    if not executable.is_absolute():
        executable = Path(expand(deployment.get("workingDirectory", ""))) / executable
    if not executable.is_absolute():
        raise ValueError(f"{name}: resolve deployment executable to an absolute path")
    expected = folder / "build" / "src"
    expected = expected / "Release" / f"{name}Comp.exe" if os.name == "nt" else expected / f"{name}Comp"
    if executable.resolve() != expected.resolve():
        raise ValueError(f"{name}: deployment executable {executable} differs from expected CMake output {expected}")
    return expected


def timed_command(command, phase, log, timings):
    started = time.perf_counter()
    with log.open("wb") as stream:
        result = subprocess.run(command, stdout=stream, stderr=subprocess.STDOUT)
    timings[phase] = round(time.perf_counter() - started, 3)
    warnings = sum("warning" in line.lower() for line in log.read_text(errors="replace").splitlines())
    print(f"{phase}: {timings[phase]:.3f}s, exit {result.returncode}, warnings {warnings}, log: {log}", flush=True)
    if result.returncode:
        raise ValueError(f"{phase} failed; see {log}")


def generate(folder, name, profile, executable, args, logs):
    started = time.perf_counter()
    profile_file = folder / f"{name}.json"
    xml_path = folder / "RTC.xml"
    data = json.dumps(profile, ensure_ascii=False, indent=2) + "\n"
    manifest = folder / ".rtc-agent-generation.json"
    record = json.loads(manifest.read_text(encoding="utf-8")) if manifest.is_file() else None
    created = record["created"] if record else datetime.now(timezone.utc).isoformat(timespec="seconds")
    basics = {**profile["basicInfo"]}
    if not basics.get("creationDate"):
        basics["creationDate"] = created
    xml = io.BytesIO()
    rtc_xml({**profile, "basicInfo": basics}).write(xml, encoding="utf-8", xml_declaration=True)
    timings = {}
    launcher = ([sys.executable, str(ROOT / "scripts/run_cuirtcbuilder.py")] if os.name == "nt"
                else ["bash", str(ROOT / "cuirtcbuilder.sh")])
    if args.profiles_only or executable is None:
        if folder.exists():
            raise ValueError(f"{folder}: choose a fresh output directory")
        folder.mkdir(parents=True)
        profile_file.write_bytes(data.encode("utf-8"))
        xml_path.write_bytes(xml.getvalue())
        if not args.profiles_only:
            timed_command([*launcher, "-d", str(folder), "-f", str(xml_path)], "builder",
                          logs / "builder.log", timings)
        return

    fingerprint_started = time.perf_counter()
    with tempfile.TemporaryDirectory() as temporary:
        candidate = Path(temporary) / "RTC.xml"
        candidate.write_bytes(xml.getvalue())
        command = [*launcher, "-d", str(folder), "-f", str(candidate), "--fingerprint"]
        if args.rehash_builder_inputs:
            command.append("--rehash")
        with (logs / "builder-fingerprint.log").open("wb") as errors:
            result = subprocess.run(command, stdout=subprocess.PIPE, stderr=errors)
        if result.returncode:
            raise ValueError(f"Cannot resolve Builder inputs; see {errors.name}")
    timings["builder_input_check"] = round(time.perf_counter() - fingerprint_started, 3)
    fingerprint = result.stdout.decode().strip()
    if not re.fullmatch(r"[0-9a-f]{64}", fingerprint):
        raise ValueError("Builder did not return a valid input digest")
    key = hashlib.sha256(data.encode("utf-8") + fingerprint.encode()).hexdigest()
    if folder.exists():
        if record is None:
            raise ValueError(f"{folder}: no generation record; choose a fresh output directory")
        if (record["input"] != key or profile_file.read_bytes() != data.encode("utf-8")
                or xml_path.read_bytes() != xml.getvalue()
                or any(not (folder / path).is_file() for path in record["files"])):
            raise ValueError(f"{folder}: Builder inputs or generated files differ; use a fresh directory")
        timings["builder"] = 0
        print("builder: reused existing project")
    else:
        folder.mkdir(parents=True)
        profile_file.write_bytes(data.encode("utf-8"))
        xml_path.write_bytes(xml.getvalue())
        timed_command([*launcher, "-d", str(folder), "-f", str(xml_path)], "builder",
                      logs / "builder.log", timings)
        record = {"input": key, "created": created, "files": sorted(path.relative_to(folder).as_posix()
                                                for path in folder.rglob("*") if path.is_file())}
        manifest.write_text(json.dumps(record), encoding="utf-8")

    build = folder / "build"
    cmake = shutil.which("cmake")
    if not cmake:
        raise ValueError("CMake is required to build a C++ RTC")
    instrumentation = ROOT / "scripts/templates/cmake-timings.cmake"
    trace = logs / "compiler-timings.tsv"
    trace.write_text("", encoding="utf-8")
    configure = [cmake, "-S", str(folder), "-B", str(build), "-DCMAKE_BUILD_TYPE=Release",
                 f"-DCMAKE_PROJECT_INCLUDE={instrumentation}", f"-DRTC_AGENT_PYTHON={sys.executable}",
                 f"-DRTC_AGENT_TIMINGS={trace}"]
    if args.cmake_prefix_path:
        configure.append(f"-DCMAKE_PREFIX_PATH={args.cmake_prefix_path}")
    variables = ("PATH", "CC", "CXX", "CFLAGS", "CXXFLAGS", "LDFLAGS", "CMAKE_PREFIX_PATH",
                 "CMAKE_GENERATOR", "CMAKE_TOOLCHAIN_FILE", "OpenRTM_DIR", "PKG_CONFIG_PATH")
    toolchain = [configure, [(key, os.environ.get(key)) for key in variables]]
    # Look at the installed package metadata as well as the selected compiler identities.
    tool_inputs = [Path(cmake), instrumentation, instrumentation.with_name("cmake_timed_command.py")]
    for compiler in (os.environ.get("CC", "cc"), os.environ.get("CXX", "c++")):
        if path := shutil.which(compiler):
            tool_inputs.append(Path(path))
    if args.cmake_prefix_path:
        for prefix in args.cmake_prefix_path.split(";"):
            tool_inputs.extend(sorted(Path(prefix).glob("**/*OpenRTM*cmake")))
    toolchain.append([hashlib.sha256(path.read_bytes()).hexdigest() for path in tool_inputs])
    build_key = hashlib.sha256(json.dumps(toolchain).encode()).hexdigest()
    key_file = build / ".rtc-agent-cmake-key"
    if (build / "CMakeCache.txt").is_file() and key_file.is_file() and key_file.read_text() == build_key:
        timings["configure"] = 0
        print("configure: reused CMake cache")
    else:
        if (build / "CMakeCache.txt").exists():
            configure = [configure[0], "--fresh", *configure[1:]]
        timed_command(configure, "configure", logs / "configure.log", timings)
        key_file.write_text(build_key)
    try:
        timed_command([cmake, "--build", str(build), "--config", "Release"], "build",
                      logs / "build.log", timings)
    finally:
        totals = {"compile": 0.0, "link": 0.0}
        counts = {"compile": 0, "link": 0}
        for line in trace.read_text().splitlines():
            phase, seconds = line.split("\t")
            totals[phase] += float(seconds)
            counts[phase] += 1
        cache_path = build / "CMakeCache.txt"
        cache = cache_path.read_text(encoding="utf-8", errors="replace") if cache_path.is_file() else ""
        supported = re.search(r"(?m)^CMAKE_GENERATOR:INTERNAL=(?:.*Makefiles|Ninja.*)$", cache)
        for phase in totals:
            timings[phase] = round(totals[phase], 3) if supported else None
            if supported:
                print(f"{phase}: {totals[phase]:.3f}s ({counts[phase]} commands)")
        timings["total"] = round(time.perf_counter() - started, 3)
        print(f'Total: {timings["total"]:.3f}s; timings: {logs / "timings.json"}')
        (logs / "timings.json").write_text(json.dumps(timings, indent=2) + "\n", encoding="utf-8")
    if not executable.is_file() or not os.access(executable, os.X_OK):
        raise ValueError(f"CMake did not produce the approved executable: {executable}")
    print(f"Verified C++ deployment executable: {executable}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("session", type=Path)
    parser.add_argument("--output", type=Path, default=ROOT / "build/generated")
    parser.add_argument("--profiles-only", action="store_true", help="Export profile and XML without running Builder")
    parser.add_argument("--language", choices=("Python", "C++"), help="Generate only the selected language")
    parser.add_argument("--bind", action="append", default=[], metavar="NAME=VALUE",
                        help="Resolve approved C++ deployment paths")
    parser.add_argument("--cmake-prefix-path", help="CMake search prefix for OpenRTM-aist")
    parser.add_argument("--rehash-builder-inputs", action="store_true", help="Bypass the Windows JAR checksum cache")
    args = parser.parse_args()
    try:
        session = json.loads(args.session.read_text(encoding="utf-8-sig"))
        validate(session)
        bindings = {"WORKSPACE_ROOT": str(ROOT), **os.environ}
        for binding in args.bind:
            key, separator, value = binding.partition("=")
            if not separator or not key or not value:
                raise ValueError("--bind requires NAME=VALUE")
            bindings[key] = value
        profiles = {}
        executables = {}
        for node in session["components"]:
            data = node["data"]
            if data.get("implementationStatus") != "generated":
                continue
            if args.language and str(data.get("language", "")).lower() != args.language.lower():
                continue
            profile = profile_for(data)
            name = profile["basicInfo"]["name"]
            if name in profiles and profiles[name] != profile:
                raise ValueError(f"{name}: instances have conflicting generated profiles")
            profiles[name] = profile
            if profile["language"]["kind"] == "C++" and not args.profiles_only:
                executables[name] = cpp_executable((args.output / name).resolve(), data, bindings)
        log_directory = ".rtc-agent-logs" if any(name.casefold() == "logs" for name in profiles) else "logs"
        for name, profile in profiles.items():
            folder = (args.output / name).resolve()
            logs = folder.parent / log_directory / name
            if args.profiles_only:
                generate(folder, name, profile, None, args, logs)
                continue
            logs.mkdir(parents=True, exist_ok=True)
            lock = logs / ".running"
            try:
                lock.mkdir()
            except FileExistsError as error:
                raise ValueError(f"{name}: generation is already in progress ({lock})") from error
            try:
                generate(folder, name, profile, executables.get(name), args, logs)
            finally:
                lock.rmdir()
    except (OSError, KeyError, TypeError, ValueError, subprocess.SubprocessError) as error:
        parser.exit(1, f"Generation failed: {error}\n")
    print(f"Prepared {len(profiles)} new RTC profile(s) in {args.output}")


if __name__ == "__main__":
    main()
