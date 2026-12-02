"""Refresh the local RTC catalog with a conditional HTTP request."""
from hashlib import sha256
import json
from pathlib import Path
import tempfile
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


URL = "https://raw.githubusercontent.com/Nobu19800/RTC-Agent-Tools/refs/heads/main/catalog/rtc_catalog.json"
CATALOG = Path(__file__).resolve().parents[1] / "catalog" / "rtc_catalog.json"


def replace_file(path, content):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        temporary = Path(stream.name)
    try:
        temporary.write_bytes(content)
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def main():
    # Bind the saved ETag to the file contents, including after checkout or editing.
    marker = CATALOG.with_suffix(".etag")
    headers = {}
    if CATALOG.is_file() and marker.is_file():
        digest, _, etag = marker.read_text(encoding="utf-8").partition("\n")
        if etag and sha256(CATALOG.read_bytes()).hexdigest() == digest:
            headers["If-None-Match"] = etag

    try:
        with urlopen(Request(URL, headers=headers), timeout=12) as response:
            content = response.read()
            etag = response.headers.get("ETag", "")
        catalog = json.loads(content)
        if not isinstance(catalog, dict) or not isinstance(catalog.get("rtcs"), list):
            raise ValueError("Expected an RTC catalog with an rtcs array")
    except HTTPError as error:
        if error.code == 304 and headers:
            print("RTC catalog is current (HTTP 304).")
            return 0
        print(f"RTC catalog freshness unverified: {error}")
        return 1
    except (URLError, OSError, ValueError) as error:
        print(f"RTC catalog freshness unverified: {error}")
        return 1

    CATALOG.parent.mkdir(parents=True, exist_ok=True)
    if not CATALOG.exists() or CATALOG.read_bytes() != content:
        replace_file(CATALOG, content)
    replace_file(marker, f"{sha256(content).hexdigest()}\n{etag}".encode("utf-8"))
    print("RTC catalog checked against upstream.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
