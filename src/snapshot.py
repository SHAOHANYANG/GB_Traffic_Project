"""Record provenance for completed DfT downloads."""

import argparse
import csv
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    sources = {
        "dft-road-casualty-statistics-road-safety-open-dataset-data-guide-2025.xlsx":
        "https://assets.publishing.service.gov.uk/media/6ab2a71d997a4b2950cced58/",
        "dft-road-casualty-statistics-severity-adjustment-figure-guidance.docx":
        "https://assets.publishing.service.gov.uk/media/691c644021ef5aaa6543eef0/",
    }
    manifest = []
    for path in sorted(args.folder.iterdir()):
        if not path.name.startswith("dft-road-casualty-statistics-"):
            continue
        if path.suffix == ".csv":
            with path.open(encoding="utf-8-sig", newline="") as stream:
                reader = csv.reader(stream, strict=True)
                columns = next(reader)
                if not {"collision_index", "collision_year"} <= set(columns):
                    raise ValueError(f"Unexpected header in {path.name}")
                n = 0
                for n, row in enumerate(reader, 1):
                    if len(row) != len(columns):
                        raise ValueError(f"Wrong field count on row {n} in {path.name}")
            if not n:
                raise ValueError(f"No records in {path.name}")
            base = "https://data.dft.gov.uk/road-accidents-safety-data/"
        else:
            base = sources[path.name]
            columns, n = None, None
        with path.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        manifest.append(dict(
            name=path.name, url=base + path.name, bytes=path.stat().st_size,
            sha256=digest, rows=n, columns=columns,
            local_file_mtime=datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat(),
        ))
        print(path.name, n, digest, flush=True)
    if not manifest:
        raise ValueError("No DfT files found")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temporary = args.output.with_suffix(".tmp")
    temporary.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    temporary.replace(args.output)


if __name__ == "__main__":
    main()
