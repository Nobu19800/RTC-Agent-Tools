"""Read-only prerequisite inspection; does not start RTCs, native assets or installers."""
import argparse
import hashlib
import importlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import zipfile


def rtc_system_preflight(distribution):
    if sys.platform != "win32":
        raise ValueError("Run --wsl2-rtc-system from Windows PowerShell")
    root = Path(__file__).resolve().parents[1]
    def command(args, **options):
        return subprocess.check_output(args, cwd=root, timeout=20, **options)
    distros = command(["wsl.exe", "--list", "--verbose"]).decode("utf-16-le").lstrip("\ufeff")
    rows = [line.replace("*", " ").split() for line in distros.splitlines()]
    if not any(len(row) >= 3 and row[0] == distribution and row[-1] == "2" for row in rows):
        raise ValueError(f"{distribution!r} is not listed as a WSL2 distribution")
    prefix = ["wsl.exe", "-d", distribution, "-e"]
    linux = json.loads(command([*prefix, "python3", "scripts/preflight_environment.py", "--wsl-openrtm"]))
    routes = json.loads(command([*prefix, "ip", "-j", "-4", "route", "show", "default"]))
    addresses = json.loads(command([*prefix, "ip", "-j", "-4", "addr", "show", "scope", "global"]))
    report = json.loads(command([
        "powershell.exe", "-NoProfile", "-Command",
        "[Console]::OutputEncoding=[Text.Encoding]::UTF8;"
        "$a=@(Get-NetIPAddress -AddressFamily IPv4 | Select-Object IPAddress,InterfaceAlias);"
        "$l=@(Get-NetTCPConnection -LocalPort 2809 -State Listen -ErrorAction SilentlyContinue | "
        "Select-Object LocalAddress,OwningProcess);"
        "$r=@(Get-Command rtls,rtcon,rtact,rtdeact,rtexit,rtconf -ErrorAction SilentlyContinue | "
        "Select-Object Name,Source);"
        "@{addresses=$a;listeners=$l;rtshell=$r} | ConvertTo-Json -Depth 4 -Compress",
    ]))
    windows_ips = {item["IPAddress"] for item in report["addresses"]}
    recommendations = {}
    gateways = {route.get("gateway") for route in routes} & windows_ips
    if len(gateways) == 1 and report["listeners"]:
        gateway = next(iter(gateways))
        if any(row["LocalAddress"] in (gateway, "0.0.0.0", "::") for row in report["listeners"]):
            recommendations["--wsl-ns"] = gateway + ":2809"
    devices = {route.get("dev") for route in routes if route.get("gateway") in gateways}
    candidates = {item["local"] for link in addresses if link["ifname"] in devices for item in link["addr_info"]}
    if len(candidates) == 1:
        recommendations["--wsl-ip"] = candidates.pop()
    detail = linux["checks"][0]["detail"]
    recommendations["--bind"] = {"PYTHON_EXECUTABLE": linux["interpreter"],
                                 "WORKSPACE_ROOT": command([*prefix, "pwd"]).decode().strip(),
                                 **detail["sampleDirectories"]}
    reachability_errors = []
    endpoint = recommendations.get("--wsl-ns")
    if not endpoint:
        reachability_errors.append("No unambiguous Windows NameService address for WSL was found")
    else:
        recommendations["--windows-ns"] = endpoint
        probe = "scripts/templates/wsl-runtime/check_naming.py"
        identities = []
        for label, args in (
            ("Windows", [sys.executable, probe, recommendations["--windows-ns"], "--probe-root"]),
            ("WSL2", [*prefix, "python3", probe, endpoint, "--probe-root"]),
        ):
            result = subprocess.run(args, cwd=root, timeout=12, capture_output=True)
            ior = result.stdout.strip()
            if result.returncode or not ior.startswith(b"IOR:"):
                reason = result.stderr.decode(errors="replace").splitlines()
                reachability_errors.append(f"{label} NameService: " + (reason[-1] if reason else "CORBA probe failed"))
            else:
                identities.append(ior)
        if len(identities) == 2 and identities[0] != identities[1]:
            reachability_errors.append("Windows and WSL2 reached different NameService root references")
    if "--wsl-ip" not in recommendations:
        reachability_errors.append("No unambiguous WSL publication address was found")
    installed = re.search(r"(?m)^openrtm2:\n\s+Installed: (\S+)", "\n".join(detail["aptPolicy"]))
    summary = {"distribution": distribution, "ubuntu": detail["osVersion"], "python": linux["python"],
               "openrtm": installed.group(1) if installed else None,
               "recommended": recommendations, "nameServiceReachable": not reachability_errors,
               "errors": reachability_errors}
    return {"distribution": distribution, "windows": report, "wsl": linux,
            "defaultRoutes": routes, "wslAddresses": addresses, "recommended": recommendations,
            "reachabilityVerified": not reachability_errors, "summary": summary}

def windows_jdk_candidates():
    roots = []
    for variable in ("ProgramFiles", "ProgramW6432", "LOCALAPPDATA"):
        if path := os.environ.get(variable):
            roots.append(Path(path))
    candidates = set()
    if path := os.environ.get("JAVA_HOME"):
        candidates.add(Path(path))
    if path := shutil.which("javac"):
        candidates.add(Path(path).resolve().parent.parent)
    for base in roots:
        for vendor in ("Java", "Eclipse Adoptium", "Microsoft", "Amazon Corretto", "BellSoft",
                       "Programs/Eclipse Adoptium", "Programs/Microsoft"):
            candidates.update((base / vendor).glob("*"))
    result = {}
    for home in sorted(candidates):
        if not (home / "bin/java.exe").is_file() or not (home / "bin/javac.exe").is_file():
            continue
        metadata = home / "release"
        if metadata.is_file():
            match = re.search(r'(?m)^JAVA_VERSION="(?:1\.)?(\d+)', metadata.read_text(errors="replace"))
            if match and int(match[1]) >= 11:
                result[str(home.resolve())] = int(match[1])
    return dict(sorted(result.items(), key=lambda item: (-item[1], item[0])))


def inspect_windows_command(command, env=None):
    try:
        result = subprocess.run(command, capture_output=True, text=True, errors="replace", timeout=15, env=env)
        return {"passed": result.returncode == 0, "output": (result.stdout + result.stderr).strip()}
    except (OSError, subprocess.TimeoutExpired) as error:
        return {"passed": False, "output": str(error)}


def windows_rtc_preflight(sample_paths, builder_lib, nameserver, builder_java=None, runtime_java=None):
    if os.name != "nt":
        raise ValueError("Run the Windows native preflight with Windows Python")
    from generate_windows_runtime import TOOLS
    from prepare_cuirtcbuilder import EXTERNAL_JARS, cached_libraries

    sdk = Path(os.environ.get("RTM_ROOT", ""))
    java_home = os.environ.get("JAVA_HOME")
    java = str(Path(java_home) / "bin/java.exe") if java_home else shutil.which("java")
    if builder_java:
        selected = builder_java.resolve()
        if selected.name.lower() != "java.exe" or selected.parent.name.lower() != "bin":
            raise ValueError("--java must point to bin/java.exe inside the Builder JDK")
        java = str(selected)
    required_tools = (*TOOLS, "omniNames") if runtime_java else (*TOOLS, "omniNames", "cmake", "cl")
    tools = {name: shutil.which(name) for name in required_tools}
    sdk_ok = bool(os.environ.get("RTM_ROOT")) and sdk.is_dir() and any(sdk.rglob("OpenRTMConfig.cmake"))
    vswhere = Path(os.environ.get("ProgramFiles(x86)", "")) / "Microsoft Visual Studio/Installer/vswhere.exe"
    visual_studio = inspect_windows_command([str(vswhere), "-latest", "-products", "*", "-requires",
                             "Microsoft.VisualStudio.Component.VC.Tools.x86.x64",
                             "-property", "installationPath"]) if vswhere.is_file() else None
    root = Path(__file__).resolve().parents[1]
    candidates = windows_jdk_candidates()
    builder_environment = dict(os.environ)
    if builder_java:
        builder_environment["JAVA_HOME"] = str(selected.parent.parent)
    cache = Path.home() / "rtc-agent-deps"
    default_library = cache / "cuirtcbuilder-lib"
    using_default_cache = not builder_lib and not builder_environment.get("CUIRTCBUILDER_LIB_DIR")
    if builder_lib:
        builder_environment["CUIRTCBUILDER_LIB_DIR"] = str(builder_lib.resolve())
    elif not builder_environment.get("CUIRTCBUILDER_LIB_DIR") and default_library.is_dir():
        builder_environment["CUIRTCBUILDER_LIB_DIR"] = str(default_library)
    library = Path(builder_environment["CUIRTCBUILDER_LIB_DIR"]) if builder_environment.get("CUIRTCBUILDER_LIB_DIR") else None
    jar_names = {path.name for path in library.glob("*.jar")} if library else set()
    manifest_verified = (cached_libraries(library, library.parent / "OpenRTP-aist")
                         if library and (library / "MANIFEST.txt").is_file() else None)
    if using_default_cache and library and manifest_verified is None:
        manifest_verified = False
    missing_jars = sorted(set(EXTERNAL_JARS.values()) - jar_names)
    builder = inspect_windows_command([sys.executable, str(root / "scripts/run_cuirtcbuilder.py"), "-d", ".", "-f",
                       str(root / "scripts"), "--check-dependencies"], builder_environment)
    checks = {"tools": tools, "visualStudio": visual_studio, "rtmRoot": str(sdk), "sdk": sdk_ok, "java": java,
              "supportedJdkHomes": candidates, "recommendedJavaHome": next(iter(candidates), None),
              "javaVersion": inspect_windows_command([java, "-version"]) if java else None, "builder": builder,
              "builderLibrary": {"directory": str(library) if library else None,
                                 "defaultCache": str(default_library), "defaultCacheExists": default_library.is_dir(),
                                 "missingPinnedJars": missing_jars, "manifestVerified": manifest_verified},
              "samples": {str(path): path.is_file() for path in sample_paths},
              "nameService": inspect_windows_command([tools["rtls"], f"/{nameserver}/"]) if tools["rtls"] else None}
    if runtime_java:
        java8 = inspect_windows_command([str(runtime_java.resolve()), "-version"])
        checks["runtimeJava"] = java8
    checks["passed"] = ((java8["passed"] if runtime_java else sdk_ok) and all(tools.values()) and builder["passed"] and not missing_jars
                        and manifest_verified is not False
                        and all(checks["samples"].values()) and checks["nameService"]["passed"])
    return checks


def windows_lua_preflight(directory, sample_paths, nameserver):
    if os.name != "nt":
        raise ValueError("Run Lua preflight with Windows Python")
    from generate_windows_runtime import TOOLS

    directory = directory.resolve()
    lua = directory / "bin/lua.exe"
    manager = directory / "lua/openrtm/Manager.lua"
    legacy_get_port = manager.is_file() and bool(re.search(
        r"uriobj\s*\.\s*getPort\s*\(\s*\)", manager.read_text(encoding="utf-8", errors="replace")))
    env = {**os.environ, "LUA_PATH": str(directory / "lua/?.lua") + ";;",
           "LUA_CPATH": str(directory / "clibs/?.dll") + ";;"}
    env = {key: value.replace("/", chr(92)) if key in ("LUA_PATH", "LUA_CPATH") else value
           for key, value in env.items()}
    runtime = inspect_windows_command([str(lua), "-e", 'assert(require("openrtm")); print(_VERSION)'], env)
    tools = {name: shutil.which(name) for name in (*TOOLS, "omniNames")}
    naming = inspect_windows_command([tools["rtls"], f"/{nameserver}/"]) if tools["rtls"] else {"passed": False}
    samples = {str(path): path.is_file() for path in sample_paths}
    return {"lua": str(lua), "runtime": runtime, "manager": str(manager),
            "managerPatchRequired": legacy_get_port, "samples": samples, "tools": tools,
            "nameService": naming, "passed": runtime["passed"] and manager.is_file() and not legacy_get_port
            and all(tools.values()) and all(samples.values()) and naming["passed"]}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--java',type=Path); p.add_argument('--builder-lib',type=Path)
    p.add_argument('--teleop',action='store_true',help='Check imports in this selected Foundation interpreter')
    p.add_argument('--viewer-root',type=Path); p.add_argument('--output',type=Path)
    p.add_argument('--wsl-openrtm',action='store_true',
                   help='Inspect just the OpenRTM packages and tools in this WSL distribution')
    p.add_argument('--wsl2-rtc-system',action='store_true',help='Collect Windows and WSL2 RTC setup in one report')
    p.add_argument('--distro',default='Ubuntu',help='Target for --wsl2-rtc-system')
    detail = p.add_mutually_exclusive_group()
    detail.add_argument('--summary','--brief',action='store_true',help='Show compact output (default for WSL2 RTC systems)')
    detail.add_argument('--detail',action='store_true',help='Include full WSL2 inventory')
    p.add_argument("--windows-rtc-system", action="store_true")
    p.add_argument("--rtm-lua-dir", type=Path, help="Check an extracted Windows RTM-Lua distribution")
    p.add_argument("--runtime-java", type=Path, help="Check Windows Java RTC prerequisites, using this runtime java.exe")
    p.add_argument("--build-cpp", action="store_true", help="Also check C++ build tools in a Lua deployment")
    p.add_argument("--windows-nameserver", default="localhost:2809")
    p.add_argument("--sample-exe", type=Path, action="append", default=[])
    a=p.parse_args(); checks=[]
    full_inventory = None
    def check(name,operation):
        try: checks.append(dict(name=name,passed=True,detail=operation()))
        except Exception as e: checks.append(dict(name=name,passed=False,detail=str(e)))
    if a.rtm_lua_dir:
        check("Windows native Lua RTC", lambda: windows_lua_preflight(a.rtm_lua_dir, a.sample_exe, a.windows_nameserver))
        if checks[-1]["passed"]:
            checks[-1]["passed"] = checks[-1]["detail"]["passed"]
    if a.windows_rtc_system and (not a.rtm_lua_dir or a.build_cpp):
        check("Windows native RTC", lambda: windows_rtc_preflight(a.sample_exe, a.builder_lib, a.windows_nameserver, a.java, a.runtime_java))
        if checks[-1]["passed"]:
            checks[-1]["passed"] = checks[-1]["detail"]["passed"]
    if a.wsl2_rtc_system:
        check("Windows and WSL2 RTC inventory", lambda: rtc_system_preflight(a.distro))
        current = checks[-1]
        if current["passed"]:
            current["passed"] = current["detail"]["reachabilityVerified"]
            full_inventory = current["detail"]
            if not a.detail:
                current["detail"] = current["detail"]["summary"]
    if a.wsl_openrtm:
        def wsl_openrtm():
            if "microsoft" not in platform.release().lower():
                raise ValueError("Run --wsl-openrtm inside the target WSL distribution")
            packages = ("openrtm2", "openrtm2-dev", "openrtm2-python3", "omniorb-nameserver")
            apt = subprocess.run(["apt-cache", "policy", *packages], capture_output=True,
                                 text=True, timeout=10, check=True)
            listeners = subprocess.run(["ss", "-ltnp", "sport = :2809"], capture_output=True,
                                       text=True, timeout=5, check=True)
            samples = {}
            for language, pattern in (("PYTHON", "*/components/python3"), ("CPP", "*/components/c++/examples")):
                matches = sorted(Path("/usr/share").glob("openrtm-" + pattern))
                if len(matches) == 1:
                    samples[f"OPENRTM_{language}_EXAMPLES_DIR"] = str(matches[0])
            jdk = {str(path.parent): path.read_text(encoding="utf-8").splitlines()[0]
                   for path in Path("/usr/lib/jvm").glob("*/release")
                   if (path.parent / "bin" / "javac").is_file()}
            builder = Path(os.environ.get("CUIRTCBUILDER_LIB_DIR") or Path.home() / "rtc-agent-deps/cuirtcbuilder-lib")
            return {
                "distribution": os.environ.get("WSL_DISTRO_NAME", ""),
                "osVersion": platform.freedesktop_os_release().get("PRETTY_NAME", ""),
                "aptPolicy": apt.stdout.splitlines(),
                "tools": {name: shutil.which(name) for name in ("rtm2-config", "rtm-config", "rtls", "rtcon", "omniNames")},
                "openrtmPython": importlib.util.find_spec("OpenRTM_aist") is not None,
                "display": os.environ.get("DISPLAY", ""),
                "port2809": listeners.stdout.splitlines(),
                "sampleDirectories": samples,
                "jdk": jdk,
                "javaHome": os.environ.get("JAVA_HOME", ""),
                "openrtpPlugins": [str(p) for p in Path("/usr/lib").glob("*/openrtm-*/openrtp/plugins")],
                "builderLibraries": {"directory": str(builder), "manifest": (builder / "MANIFEST.txt").is_file(),
                                     "jars": len(list(builder.glob("*.jar")))},
            }
        check("WSL OpenRTM inventory", wsl_openrtm)
    if a.java and not (a.windows_rtc_system and (not a.rtm_lua_dir or a.build_cpp)):
        def java():
            r=subprocess.run([str(a.java),'-version'],capture_output=True,text=True,timeout=10,check=True)
            return r.stdout+r.stderr
        check('Java executable',java)
    if a.builder_lib and not a.windows_rtc_system:
        def jars():
            paths=list(a.builder_lib.glob('*.jar'))
            if not paths: raise ValueError('No JARs in '+str(a.builder_lib))
            if not any('jp/go/aist/rtm/cuirtcbuilder/CuiRtcBuilder.class' in zipfile.ZipFile(x).namelist() for x in paths):
                raise ValueError('CuiRtcBuilder main class missing')
            return {str(x):hashlib.sha256(x.read_bytes()).hexdigest() for x in paths}
        check('Builder libraries',jars)
    if a.teleop:
        for name in ('CORBA','OpenRTM_aist','rtshell','hakopy','hakoniwa_pdu','DroneTeleop'):
            check(name,lambda n=name:str(getattr(importlib.import_module(n),'__file__',None)))
    if a.viewer_root:
        for name in ('index.html','src/public/drone_viewer.js','thirdparty/hakoniwa-pdu-javascript/src/PduManager.js',
                     'thirdparty/hakoniwa-pdu-javascript/src/pdu_msgs/std_msgs/pdu_conv_UInt32.js','assets/models/base-drone-frame.glb','assets/models/base-floor.glb'):
            def asset(n=name):
                f=a.viewer_root/n
                if not f.is_file(): raise FileNotFoundError(f)
                return hashlib.sha256(f.read_bytes()).hexdigest()
            check(name,asset)
    report=dict(interpreter=sys.executable,python=platform.python_version(),abi=sys.implementation.cache_tag,
                passed=bool(checks) and all(c['passed'] for c in checks),checks=checks)
    raw=json.dumps(report,indent=2)+'\n'
    if a.output:
        a.output.parent.mkdir(parents=True, exist_ok=True)
        if full_inventory is not None:
            report["checks"][0]["detail"] = full_inventory
        a.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(f"Inventory: {a.output}", file=sys.stderr)
    print(raw); return 0 if report['passed'] else 1

if __name__=='__main__': raise SystemExit(main())
