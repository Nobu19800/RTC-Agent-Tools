"""Prepare OpenRTP runtime libraries outside this checkout."""

import argparse
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from urllib.request import urlopen


EXTERNAL_JARS = {
    "org/glassfish/corba/idlj/4.2.1": "idlj-4.2.1.jar",
    "jakarta/xml/bind/jakarta.xml.bind-api/2.3.3": "jakarta.xml.bind-api-2.3.3.jar",
    "com/sun/activation/jakarta.activation/1.2.2": "jakarta.activation-1.2.2.jar",
    "com/sun/xml/bind/jaxb-impl/2.3.8": "jaxb-impl-2.3.8.jar",
}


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

    with TemporaryDirectory(prefix="cuirtcbuilder-") as temporary:
        stage = Path(temporary)
        for directory in upstream_libraries:
            for jar in directory.glob("*.jar"):
                # Use one Jackson release and a JAXB implementation compatible with modern JDKs.
                if directory == upstream_libraries[-1] and (
                    jar.name.startswith("jackson-") or jar.name == "jaxb-impl.jar"
                ):
                    continue
                shutil.copy2(jar, stage / jar.name)
        for coordinate, name in EXTERNAL_JARS.items():
            with urlopen(f"https://repo.maven.apache.org/maven2/{coordinate}/{name}", timeout=30) as response:
                with (stage / name).open("wb") as destination:
                    shutil.copyfileobj(response, destination)
        output.mkdir(parents=True, exist_ok=True)
        for jar in stage.glob("*.jar"):
            shutil.copy2(jar, output / jar.name)
    print(f"CUIRTCBUILDER_LIB_DIR={output}")


if __name__ == "__main__":
    main()
