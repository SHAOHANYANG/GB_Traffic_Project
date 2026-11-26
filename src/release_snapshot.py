"""Compare finalized collision snapshots and activate a validated dashboard bundle."""

import argparse
from contextlib import closing
import csv
import hashlib
import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def source_fields(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        fields = next(csv.reader(stream))
    if len(fields) != len(set(fields)) or "collision_index" not in fields:
        raise ValueError(f"Invalid collision record header in {path.name}")
    return set(fields)


def records(path, columns):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream, strict=True):
            if not row["collision_index"] or None in row or None in row.values():
                raise ValueError(f"Missing ID or malformed row in {path.name}")
            values = json.dumps([row[name] for name in columns], ensure_ascii=False, separators=(",", ":"))
            yield row["collision_index"], hashlib.sha256(values.encode("utf-8")).digest()


def compare(old, new, scratch):
    old_hash, new_hash = digest(old), digest(new)
    report = {"old_sha256": old_hash, "new_sha256": new_hash}
    if old_hash == new_hash:
        return report | dict(status="unchanged", new_ids=0, changed_ids=0, ids_missing_from_new=0,
                             fields_added=[], fields_removed=[])
    old_fields, new_fields = source_fields(old), source_fields(new)
    columns = sorted((old_fields & new_fields) - {"collision_index"})
    with TemporaryDirectory(dir=scratch) as folder:
        with closing(sqlite3.connect(Path(folder) / "comparison.sqlite")) as database:
            database.execute("CREATE TABLE before (id TEXT PRIMARY KEY, signature BLOB) WITHOUT ROWID")
            database.execute("CREATE TABLE after (id TEXT PRIMARY KEY, signature BLOB) WITHOUT ROWID")
            database.executemany("INSERT INTO before VALUES (?, ?)", records(old, columns))
            database.executemany("INSERT INTO after VALUES (?, ?)", records(new, columns))
            new_ids, changed, missing = database.execute("""
                SELECT (SELECT COUNT(*) FROM after LEFT JOIN before USING (id) WHERE before.id IS NULL),
                       (SELECT COUNT(*) FROM after JOIN before USING (id) WHERE after.signature <> before.signature),
                       (SELECT COUNT(*) FROM before LEFT JOIN after USING (id) WHERE after.id IS NULL)
            """).fetchone()
    return report | dict(status="different", new_ids=new_ids, changed_ids=changed, ids_missing_from_new=missing,
                         fields_added=sorted(new_fields - old_fields), fields_removed=sorted(old_fields - new_fields))


def verify_csv(path, sha):
    with path.open(encoding="utf-8", newline="") as stream:
        rows = csv.DictReader(stream)
        found = False
        total = 0
        for row in rows:
            if row["snapshot_sha256"] != sha:
                raise ValueError(f"Snapshot mismatch in {path.name}")
            total += int(row.get("collision_count", "0"))
            found = True
    if not found:
        raise ValueError(f"Empty release table: {path.name}")
    return total


def activate(pointer, output, source):
    output = output.resolve(strict=True)
    quality = json.loads((output / "data_quality.json").read_text(encoding="utf-8"))
    sha = quality["snapshot_sha256"]
    if digest(source) != sha:
        raise ValueError("The source file hash differs from the staged bundle")
    from validate_bundle import validate

    validate(output)
    local = json.loads((output / "local_validation.json").read_text(encoding="utf-8"))
    if local["mismatched_periods"] != 0 or local["validated_rows"] != quality["clean_rows"]:
        raise ValueError("The independent local validation did not reconcile the staged bundle")
    tables = output / "tables"
    full_total = verify_csv(tables / "national_month.csv", sha)
    daily_total = verify_csv(tables / "authority_day.csv", sha)
    timed_total = verify_csv(tables / "authority_day_hour.csv", sha)
    grid_total = verify_csv(tables / "grid_day.csv", sha)
    if full_total != quality["clean_rows"] or not 0 < grid_total <= daily_total == timed_total <= full_total:
        raise ValueError("Dashboard totals do not reconcile")
    for relative in ("tables/regional_month.csv", "tables/regional_yoy.csv", "tables/authority_ksi.csv",
                     "tables/hotspot_changes.csv", "models/monthly_scores.csv", "models/error_breakdown.csv"):
        verify_csv(output / relative, sha)
    projections = list((output / "models").glob("projection_*.csv"))
    if len(projections) != 1 or not (output / "models" / "model_comparison.csv").is_file():
        raise ValueError("The staged bundle lacks its model comparison or has ambiguous projections")
    for projection in projections:
        verify_csv(projection, sha)

    pointer.parent.mkdir(parents=True, exist_ok=True)
    location = os.path.relpath(output, pointer.parent.resolve()) if output.drive == pointer.resolve().drive else str(output)
    state = dict(output=location, snapshot_sha256=sha, latest_collision_date=quality["max_date"],
                 raw_directory=str(source.resolve().parent))
    if pointer.is_file():
        current = json.loads(pointer.read_text(encoding="utf-8"))
        if all(value == current.get(key) for key, value in state.items()):
            return current
    state["activated_at"] = datetime.now(timezone.utc).isoformat()
    temp = pointer.with_name(f".{pointer.name}-{uuid4().hex}.tmp")
    try:
        with temp.open("x", encoding="utf-8") as stream:
            json.dump(state, stream, indent=2)
            stream.write("\n")
        temp.replace(pointer)
    finally:
        temp.unlink(missing_ok=True)
    return state


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    diff = actions.add_parser("compare")
    diff.add_argument("old", type=Path)
    diff.add_argument("new", type=Path)
    diff.add_argument("--scratch", type=Path, default=Path.cwd())
    switch = actions.add_parser("activate")
    switch.add_argument("pointer", type=Path)
    switch.add_argument("output", type=Path)
    switch.add_argument("source", type=Path)
    args = parser.parse_args()
    result = compare(args.old, args.new, args.scratch) if args.action == "compare" else activate(
        args.pointer, args.output, args.source)
    print(json.dumps(result, indent=2), flush=True)


if __name__ == "__main__":
    main()
