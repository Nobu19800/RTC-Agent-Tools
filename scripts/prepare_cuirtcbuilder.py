"""Prepare OpenRTP runtime libraries outside this checkout."""

import argparse
import hashlib
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory
from urllib.request import urlopen


EXTERNAL_JARS = {
    "org/glassfish/corba/idlj/4.2.1": "idlj-4.2.1.jar",
    "jakarta/xml/bind/jakarta.xml.bind-api/2.3.3": "jakarta.xml.bind-api-2.3.3.jar",
    "com/sun/activation/jakarta.activation/1.2.2": "jakarta.activation-1.2.2.jar",
    "com/sun/xml/bind/jaxb-impl/2.3.8": "jaxb-impl-2.3.8.jar",
}


def cached_libraries(directory, source):
    """Verify the default cache against its manifest and the checkout, if present."""
    try:
        lines = (directory / "MANIFEST.txt").read_text(encoding="utf-8").splitlines()
        revision = lines[0].removeprefix("OpenRTP-aist revision: ")
        if not lines[0].startswith("OpenRTP-aist revision: ") or not re.fullmatch(
            r"(?:[0-9a-f]{40}|[0-9a-f]{64})", revision
        ):
            return False
        if source.is_dir() and subprocess.check_output(
            ["git", "-C", str(source), "rev-parse", "HEAD"], text=True,
            stderr=subprocess.DEVNULL, timeout=10,
        ).strip() != revision:
            return False
        pinned = [f"Maven Central: {coordinate}/{jar}" for coordinate, jar in EXTERNAL_JARS.items()]
        hashes = lines[1 + len(pinned):]
        installed = {jar.name for jar in directory.glob("*.jar")}
        return (lines[1:1 + len(pinned)] == pinned and set(EXTERNAL_JARS.values()) <= installed
                and {line.partition("  ")[2] for line in hashes} == installed
                and all(_matches(directory, line) for line in hashes))
    except (IndexError, OSError, ValueError, subprocess.SubprocessError):
        return False


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("openrtp_source", type=Path)
    parser.add_argument("output", type=Path, help="External CUIRTCBUILDER_LIB_DIR to prepare")
    args = parser.parse_args()
    output = args.output.resolve()
    checkout = Path(__file__).resolve().parents[1]
    if output.is_relative_to(checkout):
        parser.error("Choose an output directory outside RTC-Agent-Tools")
    upstream_libraries = [
        args.openrtp_source / "jp.go.aist.rtm.rtcbuilder/lib",
        args.openrtp_source / "jp.go.aist.rtm.toolscommon.profiles/lib",
    ]
    if not all(path.is_dir() for path in upstream_libraries):
        parser.error("An OpenRTM/OpenRTP-aist source checkout is required")

    try:
        revision = subprocess.check_output(
            ["git", "-C", str(args.openrtp_source), "rev-parse", "HEAD"], text=True,
            stderr=subprocess.DEVNULL, timeout=10,
        ).strip()
    except (OSError, subprocess.SubprocessError) as error:
        parser.error(f"Cannot identify the OpenRTP checkout revision: {error}")
    provenance = [f"OpenRTP-aist revision: {revision}"]
    provenance.extend(f"Maven Central: {coordinate}/{name}" for coordinate, name in EXTERNAL_JARS.items())
    upstream_jars = [
        jar for directory in upstream_libraries for jar in directory.glob("*.jar")
        if directory != upstream_libraries[-1] or not (jar.name.startswith("jackson-") or jar.name == "jaxb-impl.jar")
    ]
    expected = {jar.name for jar in upstream_jars} | set(EXTERNAL_JARS.values())
    installed = {jar.name for jar in output.glob("*.jar")}
    if installed - expected:
        parser.error("Unexpected JARs in output; choose a dedicated empty library directory")
    manifest = output / "MANIFEST.txt"
    if manifest.is_file():
        saved = manifest.read_text(encoding="utf-8").splitlines()
        hashes = saved[len(provenance):]
        if saved[:len(provenance)] == provenance and hashes and all(
            _matches(output, line) for line in hashes
        ) and {line.split("  ", 1)[-1] for line in hashes} == installed == expected:
            print(f"CUIRTCBUILDER_LIB_DIR={output}")
            return

    with TemporaryDirectory(prefix="cuirtcbuilder-") as temporary:
        stage = Path(temporary)
        for jar in upstream_jars:
            shutil.copy2(jar, stage / jar.name)
        for coordinate, name in EXTERNAL_JARS.items():
            with urlopen(f"https://repo.maven.apache.org/maven2/{coordinate}/{name}", timeout=30) as response:
                with (stage / name).open("wb") as destination:
                    shutil.copyfileobj(response, destination)
        output.mkdir(parents=True, exist_ok=True)
        for jar in stage.glob("*.jar"):
            shutil.copy2(jar, output / jar.name)
        provenance.extend(f"{_digest(jar)}  {jar.name}" for jar in sorted(stage.glob("*.jar")))
        manifest.write_text("\n".join(provenance) + "\n", encoding="utf-8")
    print(f"CUIRTCBUILDER_LIB_DIR={output}")


def _digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _matches(output, line):
    digest, sep, name = line.partition("  ")
    if not sep or Path(name).name != name or not name.endswith(".jar"):
        return False
    path = output / name
    return path.is_file() and _digest(path) == digest


if __name__ == "__main__":
    main()
