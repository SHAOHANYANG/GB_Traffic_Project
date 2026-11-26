"""Build and validate a new release in an isolated directory."""

import argparse
import json
import subprocess
import sys
from pathlib import Path


def build(raw, output):
    output.mkdir(parents=True, exist_ok=False)
    source = Path(__file__).resolve().parent
    collision = raw / "dft-road-casualty-statistics-collision-1979-latest-published-year.csv"
    prepared = output / "prepared"
    tables = output / "tables"
    stages = [
        ("snapshot.py", raw, output / "source_manifest.json"),
        ("local_prepare.py", collision, prepared, output / "data_quality.json", "--manifest", output / "source_manifest.json"),
        ("summarize.py", prepared, output / "data_quality.json", tables),
        ("validate_local.py", prepared, tables, output / "local_validation.json"),
        ("analysis.py", prepared, raw, tables, output / "figures"),
        ("regional_trends.py", tables),
        ("trend_statistics.py", tables),
        ("forecast.py", tables, output / "models"),
        ("validate_bundle.py", output),
    ]
    with (output / "pipeline.log").open("w", encoding="utf-8") as log:
        for script, *arguments in stages:
            print(f"Running {script}", flush=True)
            log.write(f"\nRunning {script}\n")
            log.flush()
            subprocess.run([sys.executable, str(source / script), *map(str, arguments)],
                           stdout=log, stderr=subprocess.STDOUT, check=True)
    return json.loads((output / "bundle_validation.json").read_text(encoding="utf-8"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    print(json.dumps(build(args.raw.resolve(), args.output.resolve())), flush=True)


if __name__ == "__main__":
    main()
