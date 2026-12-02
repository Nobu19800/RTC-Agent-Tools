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
    a=p.parse_args(); checks=[]
    full_inventory = None
    def check(name,operation):
        try: checks.append(dict(name=name,passed=True,detail=operation()))
        except Exception as e: checks.append(dict(name=name,passed=False,detail=str(e)))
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
    if a.java:
        def java():
            r=subprocess.run([str(a.java),'-version'],capture_output=True,text=True,timeout=10,check=True)
            return r.stdout+r.stderr
        check('Java executable',java)
    if a.builder_lib:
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
