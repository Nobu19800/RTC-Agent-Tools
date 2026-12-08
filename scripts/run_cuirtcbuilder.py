"""Launch the CuiRtcBuilder source bridge with external OpenRTP libraries."""
import argparse
import hashlib
import json
import tempfile
import shutil
import os
import re
import subprocess
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

from configure_generated_idl import configure_generated_idl
from prepare_cuirtcbuilder import EXTERNAL_JARS, cached_libraries


def require_supported_java(parser, java8):
    java_home = os.environ.get('JAVA_HOME')
    java = str(Path(java_home) / 'bin' / ('java.exe' if os.name == 'nt' else 'java')) if java_home else 'java'
    try:
        result = subprocess.run([java, '-version'], capture_output=True, text=True, timeout=10, check=True)
    except (OSError, subprocess.SubprocessError) as exc:
        parser.error(f'Cannot check Java at {java}: {exc}. Check JAVA_HOME.')
    version = re.search(r'\bversion\s+"(?:1\.)?(\d+)', result.stderr + result.stdout)
    if java8 and (not version or int(version[1]) != 8):
        parser.error('--java8 requires a JDK 8. Set JAVA_HOME to that JDK.')
    if not java8 and (not version or int(version[1]) < 11):
        parser.error(f'CuiRtcBuilder requires JDK 11 or later. Check {java} or set JAVA_HOME.')
    return java


def fingerprint_files(inputs, cache_path):
    try:
        cached = json.loads(cache_path.read_text(encoding="utf-8")) if cache_path else {}
    except (OSError, ValueError):
        cached = {}
    if not isinstance(cached, dict):
        cached = {}
    updated = {}
    digest = hashlib.sha256()
    for path in inputs:
        if not path.is_file():
            continue
        key = str(path.resolve())
        before = path.stat()
        identity = [before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns]
        # Reuse only installed JAR hashes. XML, source files and IDL always use their contents.
        entry = cached.get(key) if cache_path and path.suffix.lower() == ".jar" else None
        if not isinstance(entry, list) or len(entry) != 2 or entry[0] != identity or not re.fullmatch(
                r"[0-9a-f]{64}", str(entry[1])):
            with path.open("rb") as stream:
                value = hashlib.sha256()
                for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                    value.update(chunk)
                checksum = value.hexdigest()
            after = path.stat()
            if identity != [after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns]:
                raise ValueError(f"Builder input changed during hashing: {path}")
        else:
            checksum = entry[1]
        if cache_path and path.suffix.lower() == ".jar":
            updated[key] = [identity, checksum]
        digest.update(path.name.encode("utf-8") + b"\0")
        digest.update(bytes.fromhex(checksum))
    if cache_path and updated != cached:
        try:
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=cache_path.parent,
                                             delete=False) as stream:
                temporary = Path(stream.name)
                json.dump(updated, stream)
            try:
                temporary.replace(cache_path)
            finally:
                temporary.unlink(missing_ok=True)
        except OSError:
            pass  # Cache is an optional optimization.
    return digest.hexdigest()


def main():
    parser = argparse.ArgumentParser(description='Generate RTC skeletons from RTC.xml')
    parser.add_argument('-d', required=True, help='Output directory')
    parser.add_argument('-f', required=True, help='RTC.xml path')
    parser.add_argument('-i', nargs='+', default=[], help='IDL file path(s); include directories also accepted')
    parser.add_argument('--fingerprint', action='store_true', help='Print a digest of the resolved Builder inputs')
    parser.add_argument('--check-dependencies', action='store_true', help='Check dependency locations without hashing')
    parser.add_argument('--rehash', action='store_true', help='Read all Builder inputs for this fingerprint')
    parser.add_argument('--java8', action='store_true', help='Compile and run the bridge with JDK 8')
    args = parser.parse_args()
    java = require_supported_java(parser, args.java8)
    if args.java8:
        java_home = os.environ.get('JAVA_HOME')
        javac = (str(Path(java_home) / 'bin' / ('javac.exe' if os.name == 'nt' else 'javac'))
                 if java_home else 'javac')
        try:
            compiler = subprocess.run([javac, '-version'], capture_output=True,
                                      text=True, timeout=10, check=True)
        except (OSError, subprocess.SubprocessError) as exc:
            parser.error(f'Cannot check javac: {exc}. Set JAVA_HOME to a JDK 8.')
        if not re.search(r'\bjavac 1\.8\.', compiler.stdout + compiler.stderr):
            parser.error('--java8 requires javac from a JDK 8.')
    root = Path(__file__).resolve().parents[1]
    rtm_root = os.environ.get('RTM_ROOT')
    rtm_idl = os.environ.get('RTM_IDL_DIR')
    standard_paths = [Path(rtm_idl)] if rtm_idl else []
    if rtm_root:
        standard_paths.append(Path(rtm_root) / 'rtm/idl')
        if sys.platform.startswith('linux'):
            standard_paths.extend(Path(rtm_root).glob('include/openrtm-*/rtm/idl'))
    search_paths = list(dict.fromkeys(str(path.resolve()) for path in standard_paths if path.is_dir()))
    for value in args.i:
        path = Path(value).resolve()
        if not path.exists():
            parser.error('IDL path does not exist: ' + str(path))
        directory = path.parent if path.is_file() else path
        if str(directory) not in search_paths:
            search_paths.append(str(directory))
    plugins_override = os.environ.get('OPENRTP_PLUGIN_DIR')
    if plugins_override:
        plugins = Path(plugins_override)
    elif sys.platform.startswith('linux'):
        candidates = [
            path for path in Path('/usr/lib').glob('*/openrtm-*/openrtp/plugins')
            if path.is_dir()
        ]
        if len(candidates) != 1:
            parser.error('Install the Linux openrtp2 package or set OPENRTP_PLUGIN_DIR '
                         'to the Linux OpenRTP plugins directory')
        plugins = candidates[0]
    else:
        java_root = os.environ.get('RTM_JAVA_ROOT')
        if not java_root:
            parser.error('RTM_JAVA_ROOT must identify the installed OpenRTM Java/OpenRTP folder')
        plugins = Path(java_root) / 'utils/OpenRTP/plugins'
    if not plugins.is_dir():
        parser.error('OpenRTP plugin directory not found: ' + str(plugins))
    lib_dir = os.environ.get('CUIRTCBUILDER_LIB_DIR')
    if not lib_dir:
        cache = Path.home() / 'rtc-agent-deps'
        default = cache / 'cuirtcbuilder-lib'
        if cached_libraries(default, cache / 'OpenRTP-aist'):
            lib_dir = str(default)
    if not lib_dir or not Path(lib_dir).is_dir():
        parser.error('Set CUIRTCBUILDER_LIB_DIR to an external directory containing '
                     'the OpenRTP runtime dependency JARs')
    if args.fingerprint or args.check_dependencies:
        libraries = {jar.name for jar in Path(lib_dir).glob("*.jar")}
        missing = sorted(set(EXTERNAL_JARS.values()) - libraries)
        if missing:
            parser.error("Missing pinned Builder JARs: " + ", ".join(missing))
        if not any(plugins.glob("*.jar")):
            parser.error("OpenRTP plugin directory has no JAR files")
        if args.check_dependencies:
            print(f"Builder dependency directory: {lib_dir}")
            return 0
        java_path = Path(shutil.which(java) or java).resolve()
        inputs = [Path(__file__), java_path, java_path.parent.parent / 'release',
                  root / 'cuirtcbuilder.sh', root / 'scripts/configure_generated_idl.py',
                  root / 'tool/cuirtcbuilder/CuiRtcBuilderServiceBridge.java', Path(args.f)]
        if args.java8:
            inputs.append(Path(shutil.which(javac) or javac))
        for directory in (Path(lib_dir), plugins):
            inputs.extend(sorted(directory.glob('*.jar')))
        for directory in search_paths:
            inputs.extend(sorted(Path(directory).rglob('*.idl')))
        local = os.environ.get("LOCALAPPDATA")
        cache = (Path(local) / "RTC-Agent-Tools" / "builder-jar-hashes.json"
                 if os.name == "nt" and local and not args.rehash else None)
        try:
            print(fingerprint_files(inputs, cache))
        except (OSError, ValueError) as error:
            parser.error(str(error))
        return 0
    classpath = os.pathsep.join([str(Path(lib_dir).resolve() / '*'), str(plugins.resolve() / '*')])
    profile = ET.parse(args.f).getroot()
    if (profile.findall('.//{http://www.openrtp.org/namespaces/rtc}ServiceInterface')
            and not rtm_root):
        parser.error('RTM_ROOT must identify the OpenRTM development prefix for service IDL generation')
    bridge = root / 'tool/cuirtcbuilder/CuiRtcBuilderServiceBridge.java'
    operands = [str(Path(args.d).resolve()), str(Path(args.f).resolve()), *search_paths]
    if args.java8:
        # Java 8 cannot launch Java source files. The installed Builder plug-ins
        # provide the generator; the standalone CuiRtcBuilder.jar is not used.
        with tempfile.TemporaryDirectory(prefix='cuirtcbuilder-java8-') as classes:
            compilation = subprocess.run([javac, '-proc:none', '-encoding', 'UTF-8', '-cp',
                                          classpath, '-d', classes, str(bridge)])
            if compilation.returncode:
                return compilation.returncode
            result = subprocess.run([java, '-cp', classes + os.pathsep + classpath,
                                     bridge.stem, *operands])
    else:
        result = subprocess.run([java, '-cp', classpath, str(bridge), *operands])
    if result.returncode == 0:
        configure_generated_idl(Path(args.d))
    return result.returncode


if __name__ == '__main__':
    sys.exit(main())
