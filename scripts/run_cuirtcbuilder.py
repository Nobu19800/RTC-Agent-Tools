"""Launch the CuiRtcBuilder source bridge with external OpenRTP libraries."""
import argparse
import hashlib
import shutil
import os
import re
import subprocess
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

from configure_generated_idl import configure_generated_idl
from prepare_cuirtcbuilder import cached_libraries


def require_supported_java(parser):
    java_home = os.environ.get('JAVA_HOME')
    java = str(Path(java_home) / 'bin' / ('java.exe' if os.name == 'nt' else 'java')) if java_home else 'java'
    try:
        result = subprocess.run([java, '-version'], capture_output=True, text=True, timeout=10, check=True)
    except (OSError, subprocess.SubprocessError) as exc:
        parser.error(f'Cannot check Java at {java}: {exc}. Set JAVA_HOME to a JDK 11 or later.')
    version = re.search(r'\bversion\s+"(?:1\.)?(\d+)', result.stderr + result.stdout)
    if not version or int(version[1]) < 11:
        parser.error(f'CuiRtcBuilder requires JDK 11 or later. Check {java} or set JAVA_HOME.')
    return java


def main():
    parser = argparse.ArgumentParser(description='Generate RTC skeletons from RTC.xml')
    parser.add_argument('-d', required=True, help='Output directory')
    parser.add_argument('-f', required=True, help='RTC.xml path')
    parser.add_argument('-i', nargs='+', default=[], help='IDL file path(s); include directories also accepted')
    parser.add_argument('--fingerprint', action='store_true', help='Print a digest of the resolved Builder inputs')
    args = parser.parse_args()
    java = require_supported_java(parser)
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
    if not lib_dir and sys.platform.startswith('linux'):
        cache = Path.home() / 'rtc-agent-deps'
        default = cache / 'cuirtcbuilder-lib'
        if cached_libraries(default, cache / 'OpenRTP-aist'):
            lib_dir = str(default)
    if not lib_dir or not Path(lib_dir).is_dir():
        parser.error('Set CUIRTCBUILDER_LIB_DIR to an external directory containing '
                     'the OpenRTP runtime dependency JARs')
    if args.fingerprint:
        digest = hashlib.sha256()
        java_path = Path(shutil.which(java) or java).resolve()
        inputs = [Path(__file__), java_path, java_path.parent.parent / 'release',
                  root / 'cuirtcbuilder.sh', root / 'scripts/configure_generated_idl.py',
                  root / 'tool/cuirtcbuilder/CuiRtcBuilderServiceBridge.java', Path(args.f)]
        for directory in (Path(lib_dir), plugins):
            inputs.extend(sorted(directory.glob('*.jar')))
        for directory in search_paths:
            inputs.extend(sorted(Path(directory).rglob('*.idl')))
        for path in inputs:
            if path.is_file():
                digest.update(path.name.encode("utf-8") + b"\0")
                digest.update(hashlib.sha256(path.read_bytes()).digest())
        print(digest.hexdigest())
        return 0
    classpath = os.pathsep.join([str(Path(lib_dir).resolve() / '*'), str(plugins.resolve() / '*')])
    profile = ET.parse(args.f).getroot()
    if (profile.findall('.//{http://www.openrtp.org/namespaces/rtc}ServiceInterface')
            and not rtm_root):
        parser.error('RTM_ROOT must identify the OpenRTM development prefix for service IDL generation')
    command = [java, '-cp', classpath, str(root / 'tool/cuirtcbuilder/CuiRtcBuilderServiceBridge.java'),
               str(Path(args.d).resolve()), str(Path(args.f).resolve()), *search_paths]
    result = subprocess.run(command)
    if result.returncode == 0:
        configure_generated_idl(Path(args.d))
    return result.returncode


if __name__ == '__main__':
    sys.exit(main())
