"""Collect exact-name SIM and ROSBuilder profiles from GitHub into the local SIM catalogs."""

import argparse
import base64
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import sys
from urllib.error import HTTPError
from urllib.parse import urlsplit
from xml.etree.ElementTree import ParseError

from build_rtc_catalog import GITHUB_API, GitHubRateLimit, github_api, search_rtc_xml
from discovered_iso_profiles import (DISCOVERY_DIR, DISCOVERY_FILENAMES, MAX_PROFILE_BYTES,
                                     discovered_record, discovery_paths)


ROOT = Path(__file__).resolve().parents[1]


def candidate(item):
    repo = item.get("repository", {})
    repository, path, blob = repo.get("full_name", ""), item.get("path", ""), item.get("sha", "")
    url = item.get("html_url", "")
    link = urlsplit(url)
    if (repo.get("private") is not False
            or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository)
            or PurePosixPath(path).name not in DISCOVERY_FILENAMES
            or ".." in PurePosixPath(path).parts
            or not re.fullmatch(r"[a-f0-9]{40}", blob)
            or link.scheme != "https" or link.netloc != "github.com"
            or not link.path.casefold().startswith(f"/{repository}/blob/".casefold())):
        return None
    return dict(repository=repository, path=path, blobSha=blob, url=url)


def fetch_blob(source):
    repo, sha = source["repository"], source["blobSha"]
    data = github_api(f"{GITHUB_API}/repos/{repo}/git/blobs/{sha}")
    size = data.get("size")
    if type(size) is not int or not 0 < size <= MAX_PROFILE_BYTES or data.get("encoding") != "base64":
        raise ValueError("Unsupported SIM blob size or encoding")
    raw = base64.b64decode("".join(data["content"].split()), validate=True)
    actual = hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()
    if size != len(raw) or actual != sha:
        raise ValueError("Git blob checksum mismatch")
    return raw


def collect(root, items, current_repository):
    directory = root / DISCOVERY_DIR
    pending = {}
    rejected = unchanged = conflicts = 0
    existing = {}
    for path in discovery_paths(directory):
        source = json.loads(path.with_name("source.json").read_bytes())
        existing[path.parent] = (source, discovered_record(path.read_bytes(), source)["catalogId"])
    curated = {
        f"{node['moduleKind']}:{node['package']}/{node['executable']}"
        for node in json.loads((root / "catalog/ros2_catalog.json").read_bytes())["nodes"]
        if "github" not in node["source"]
    }
    owners = {identifier: folder for folder, (_, identifier) in existing.items()}
    for item in sorted(items, key=lambda x: (x.get("repository", {}).get("full_name", ""), x.get("path", ""))):
        source = candidate(item)
        if source is None or source["repository"].casefold() == current_repository.casefold():
            continue
        key = source["repository"].casefold() + "/" + source["path"]
        folder = directory / hashlib.sha256(key.encode()).hexdigest()
        old = existing.get(folder)
        if old and old[0]["blobSha"] == source["blobSha"]:
            unchanged += 1
            continue
        try:
            raw = fetch_blob(source)
            record = discovered_record(raw, source)
        except HTTPError as exc:
            if exc.code != 404:
                raise
            rejected += 1
            continue
        except (ValueError, KeyError, TypeError, RecursionError, ParseError):
            # Remote inputs may contain arbitrary text; avoid printing it to CI logs.
            rejected += 1
            continue
        identifier = record["catalogId"]
        if identifier in curated or (identifier in owners and owners[identifier] != folder):
            conflicts += 1
            continue
        if old and old[1] != identifier:
            conflicts += 1
            continue
        owners[identifier] = folder
        pending[folder] = (raw, source)
    for folder, (raw, source) in pending.items():
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "source.json").write_bytes((json.dumps(source, indent=2) + "\n").encode())
        (folder / PurePosixPath(source["path"]).name).write_bytes(raw)
    print(f"Discovered profiles: {len(pending)} imported or updated, {unchanged} unchanged, "
          f"{conflicts} conflicts, {rejected} invalid or unclassified")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", default=os.environ.get("GITHUB_REPOSITORY", "Nobu19800/RTC-Agent-Tools"),
                        help="Catalog repository to exclude from the collection")
    args = parser.parse_args()
    if not os.environ.get("GITHUB_TOKEN"):
        parser.error("GitHub code search requires GITHUB_TOKEN")
    try:
        items = [item for name in DISCOVERY_FILENAMES
                 for item in search_rtc_xml(f"filename:{name}", filename=name)]
        collect(ROOT, items, args.repository)
    except GitHubRateLimit as error:
        message = f"Profile discovery deferred; keeping existing profiles. {error}"
        prefix = "::warning::" if os.environ.get("GITHUB_ACTIONS") == "true" else "Warning: "
        print(prefix + message, file=sys.stderr)


if __name__ == "__main__":
    main()
