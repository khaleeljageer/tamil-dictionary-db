"""Find and download completed Wikimedia snapshots."""

import hashlib
import json
import os
import re
import time
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass
from http.client import HTTPException
from pathlib import Path
from typing import Any

BASE = "https://dumps.wikimedia.org"
WIKI = "tawiktionary"
JOB = "articlesdump"


class AcquireError(Exception):
    pass


@dataclass(frozen=True)
class Snapshot:
    date: str
    filename: str
    url: str
    size: int
    sha1: str


def _open(url: str, attempts: int = 4) -> Any:
    agent = os.environ.get("TDDB_USER_AGENT") or "dump-fetcher/0.1"
    request = urllib.request.Request(url, headers={"User-Agent": agent})
    for attempt in range(attempts):
        try:
            return urllib.request.urlopen(request, timeout=60)
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504) or attempt == attempts - 1:
                raise AcquireError(f"{url}: HTTP {e.code}") from e
        except OSError as e:
            if attempt == attempts - 1:
                raise AcquireError(f"{url}: {e}") from e
        time.sleep(2 ** (attempt + 1))
    raise AssertionError("unreachable")


def _get(url: str) -> bytes:
    try:
        with _open(url) as response:
            data: bytes = response.read()
            return data
    except (OSError, HTTPException) as e:
        raise AcquireError(f"{url}: {e}") from e


def parse_status(date: str, status: dict[str, Any]) -> Snapshot | None:
    """Return the snapshot, or None if its articles job has not completed."""
    job = status.get("jobs", {}).get(JOB, {})
    if job.get("status") != "done":
        return None
    files = job.get("files", {})
    if len(files) != 1:
        raise AcquireError(f"{date}: expected one {JOB} file, found {len(files)}")
    name, info = next(iter(files.items()))
    if not re.fullmatch(rf"{WIKI}-{date}-[\w.-]+\.xml\.bz2", name):
        raise AcquireError(f"{date}: unexpected filename {name!r}")
    try:
        return Snapshot(date, name, f"{BASE}/{WIKI}/{date}/{name}", info["size"], info["sha1"])
    except KeyError as e:
        raise AcquireError(f"{date}: run metadata lacks {e}") from e


def get_snapshot(date: str) -> Snapshot | None:
    if not re.fullmatch(r"\d{8}", date):
        raise AcquireError(f"invalid date {date!r}, expected YYYYMMDD")
    try:
        status = json.loads(_get(f"{BASE}/{WIKI}/{date}/dumpstatus.json"))
    except ValueError as e:
        raise AcquireError(f"{date}: unreadable run metadata") from e
    return parse_status(date, status)


def discover() -> Snapshot:
    listing = _get(f"{BASE}/{WIKI}/").decode("utf-8", "replace")
    for date in sorted(set(re.findall(r'href="(\d{8})/"', listing)), reverse=True):
        if snapshot := get_snapshot(date):
            return snapshot
    raise AcquireError("no completed snapshot found")


def _digests(path: Path) -> tuple[str, str]:
    sha1, sha256 = hashlib.sha1(), hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(1 << 20):
            sha1.update(chunk)
            sha256.update(chunk)
    return sha1.hexdigest(), sha256.hexdigest()


def fetch(snapshot: Snapshot, cache: Path) -> Path:
    """Download if needed, verify, and write snapshot.json. Returns the dump path."""
    folder = cache / snapshot.date
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / snapshot.filename
    if not target.exists():
        part = target.with_name(target.name + ".part")
        try:
            with _open(snapshot.url) as response, part.open("wb") as f:
                while chunk := response.read(1 << 20):
                    f.write(chunk)
            _verify(part, snapshot)
            part.replace(target)
        except (OSError, HTTPException) as e:
            raise AcquireError(f"download failed: {e}") from e
        finally:
            part.unlink(missing_ok=True)
    sha256 = _verify(target, snapshot)
    descriptor = {**asdict(snapshot), "sha256": sha256}
    (folder / "snapshot.json").write_text(json.dumps(descriptor, indent=2) + "\n", "utf-8")
    return target


def _verify(path: Path, snapshot: Snapshot) -> str:
    sha1, sha256 = _digests(path)
    if path.stat().st_size != snapshot.size or sha1 != snapshot.sha1:
        raise AcquireError(f"{path}: size or SHA-1 does not match the published values")
    return sha256
