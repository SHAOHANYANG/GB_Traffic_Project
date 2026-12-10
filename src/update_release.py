"""Download complete source snapshots, build a candidate and publish it after validation."""

import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import subprocess
from urllib.request import Request, urlopen
from uuid import uuid4

from pipeline import build
from release_snapshot import activate, compare, digest


def now():
    return datetime.now(timezone.utc).isoformat()


def write_json(path, value):
    temporary = path.with_name(f".{path.name}-{uuid4().hex}.tmp")
    try:
        temporary.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


@contextmanager
def release_lock(path):
    descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    try:
        os.write(descriptor, str(os.getpid()).encode())
        yield
    finally:
        os.close(descriptor)
        path.unlink()


def download(url, destination):
    partial = destination.with_suffix(destination.suffix + ".partial")
    try:
        with urlopen(Request(url, headers={"Accept-Encoding": "identity"}), timeout=60) as response:
            if response.status != 200:
                raise ValueError(f"Full snapshot download returned HTTP {response.status}")
            with partial.open("xb") as target:
                shutil.copyfileobj(response, target, length=1024 * 1024)
            length = response.getheader("Content-Length")
            if length and int(length) != partial.stat().st_size:
                raise ValueError("Downloaded length differs from the full HTTP response length")
        partial.replace(destination)
    finally:
        partial.unlink(missing_ok=True)


def update(project, check_only=False, seed_raw=None):
    releases = project / "data/releases"
    releases.mkdir(parents=True, exist_ok=True)
    state_path = releases / "source_state.json"
    with release_lock(releases / "update.lock"):
        state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.is_file() else {}
        state.pop("error", None)
        state.update(last_checked_at=now(), status="checking")
        write_json(state_path, state)
        try:
            pointer = releases / "active.json"
            active = json.loads(pointer.read_text(encoding="utf-8")) if pointer.is_file() else None
            active_output = (pointer.parent / active["output"]).resolve() if active else project / "outputs"
            quality_path = active_output / "data_quality.json"
            quality = json.loads(quality_path.read_text(encoding="utf-8")) if active or quality_path.is_file() else None
            old_raw = Path(active.get("raw_directory", project / "data/raw")) if active else project / "data/raw"
            manifest_path = active_output / "source_manifest.json" if quality else project / "metadata/source_manifest.json"
            if not manifest_path.is_file():
                manifest_path = project / "metadata/source_manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            collision_name, = (item["name"] for item in manifest if "collision-1979-" in item["name"])
            if quality:
                state.update(active_snapshot_id=quality["snapshot_sha256"], latest_crash_date=quality["max_date"])
            if check_only:
                from check_release import release_headers

                item = next(item for item in manifest if item["name"] == collision_name)
                state.update(remote_headers=release_headers(item["url"]), status="check_succeeded", last_successful_check_at=now())
                return state
            folder = releases / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
            folder.mkdir()
            raw = folder / "raw"
            raw.mkdir()
            fetched = False
            for item in manifest:
                name = item["name"]
                seed = seed_raw / name if seed_raw else None
                if seed and seed.is_file() and digest(seed) == item["sha256"]:
                    shutil.copyfile(seed, raw / name)
                else:
                    download(item["url"], raw / name)
                    fetched = True
            if fetched:
                state["last_successful_fetch_at"] = now()
            hashes = {item["name"]: digest(raw / item["name"]) for item in manifest}
            if quality and hashes == {item["name"]: item["sha256"] for item in manifest}:
                for name in hashes:
                    (raw / name).unlink()
                raw.rmdir()
                folder.rmdir()
                state.update(status="unchanged", last_successful_check_at=now())
                return state
            if quality:
                difference = compare(old_raw / collision_name, raw / collision_name, folder)
                write_json(folder / "snapshot_difference.json", difference)
                if difference["fields_removed"] or difference["ids_missing_from_new"]:
                    raise ValueError("The candidate has removed fields or absent historical IDs and requires review")
            build(raw, folder / "outputs")
            active = activate(pointer, folder / "outputs", raw / collision_name)
            state.update(status="activated", active_snapshot_id=active["snapshot_sha256"],
                         latest_crash_date=active["latest_collision_date"], active_raw_directory=str(raw),
                         last_successful_check_at=now())
        except (OSError, ValueError, TypeError, KeyError, RuntimeError, AssertionError, subprocess.CalledProcessError) as error:
            state.update(status="failed", error=str(error))
            raise
        finally:
            write_json(state_path, state)
    return state


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--check-only", action="store_true", help="Probe headers without downloading or publishing")
    parser.add_argument("--seed-raw", type=Path, help="Reuse local inputs that match the configured manifest hashes")
    args = parser.parse_args()
    print(json.dumps(update(args.project.resolve(), args.check_only, args.seed_raw), indent=2), flush=True)


if __name__ == "__main__":
    main()
