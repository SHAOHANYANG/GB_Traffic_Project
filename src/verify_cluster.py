"""Check Dataproc Spark and Hive numbers against the independent local results."""

import argparse
import csv
import json
from itertools import zip_longest
from pathlib import Path


MONTH_FIELDS = ("year", "month", "collision_count", "severity_known", "recorded_ksi", "valid_geo")
AUTHORITY_FIELDS = ("year", "month", "authority", "collision_count", "severity_known", "recorded_ksi",
                    "casualty_count_known", "casualties", "fatal_count", "valid_geo")
QUALITY_FIELDS = ("snapshot_sha256", "raw_rows", "clean_rows", "removed_duplicate_ids", "min_date",
                  "max_date", "invalid_geo", "unknown_authority", "legacy_authority", "missing_hour",
                  "missing_severity")


def verify_authority(reference, hive, digest, total):
    def parse(values):
        year, month, authority, *counts = values
        return int(year), int(month), authority, *map(int, counts)

    with reference.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    expected = [parse(row[field] for field in AUTHORITY_FIELDS) for row in rows]
    if {row["snapshot_sha256"] for row in rows} != {digest} or sum(row[3] for row in expected) != total:
        raise ValueError("Authority reference has a different snapshot or collision total")
    with hive.open(encoding="utf-8", newline="") as stream:
        observed = [parse(row) for row in csv.reader(stream, delimiter="\t") if row]
    if observed != expected:
        expected_row, actual_row = next((a, b) for a, b in zip_longest(expected, observed) if a != b)
        raise ValueError(f"Hive authority-month mismatch: expected {expected_row}, received {actual_row}")
    return dict(hive_authority_month_values_match=True, verified_authority_months=len(observed),
                verified_authority_metrics=len(AUTHORITY_FIELDS) - 3)


def verify_spark(results, hive_monthly, authority):
    def rows(path):
        with path.open(encoding="utf-8", newline="") as stream:
            return [row for row in csv.reader(stream, delimiter="\t") if row]

    if rows(results / "spark_month.tsv") != hive_monthly:
        raise ValueError("Spark SQL and Hive national-month results differ")
    checks = dict(spark_hive_monthly_values_match=True)
    if authority:
        if rows(results / "spark_authority.tsv") != rows(results / "hive_authority.tsv"):
            raise ValueError("Spark SQL and Hive authority-month results differ")
        checks["spark_hive_authority_month_values_match"] = True
    return checks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("results", type=Path)
    parser.add_argument("--authority", action="store_true", help="Also verify the authority-month Hive output")
    parser.add_argument("--spark-aggregates", action="store_true", help="Require direct Spark SQL and Hive equivalence")
    args = parser.parse_args()
    local = json.loads((args.reference / "data_quality.json").read_text(encoding="utf-8"))
    spark = json.loads((args.results / "spark_quality.json").read_text(encoding="utf-8"))
    diff = {field: (local[field], spark[field]) for field in QUALITY_FIELDS if local[field] != spark[field]}
    issues = spark["input_issue_counts"]
    diff.update({field: (local[field], issues.get(field, 0)) for field in ("missing_id", "bad_date", "year_mismatch")
                 if local[field] != issues.get(field, 0)})
    if diff:
        raise ValueError(f"Independent local and Spark quality counts differ: {diff}")
    with (args.reference / "national_month.csv").open(encoding="utf-8", newline="") as stream:
        expected = [tuple(int(row[field]) for field in MONTH_FIELDS) for row in csv.DictReader(stream)]
    hive = [line.split("\t") for line in (args.results / "hive.tsv").read_text(encoding="utf-8").splitlines() if line.strip()]
    total = local["clean_rows"]
    if not hive or hive[0] != [local["snapshot_sha256"], str(total), str(total)]:
        raise ValueError("Hive recorded a different SHA-256, row count, or unique ID count")
    if [tuple(map(int, row)) for row in hive[1:]] != expected:
        raise ValueError("Hive key-month results differ from the verified local table")
    checks = dict(spark_version=spark["spark_version"], spark_master=spark["spark_master"],
                  snapshot_sha256=local["snapshot_sha256"], verified_rows=total,
                  verified_months=len(expected), verified_quality_fields=len(QUALITY_FIELDS) + 3,
                  hive_rows_match=True, hive_monthly_values_match=True)
    if args.authority:
        checks.update(verify_authority(args.reference / "authority_month.csv", args.results / "hive_authority.tsv",
                                       local["snapshot_sha256"], total))
    if args.spark_aggregates:
        checks.update(verify_spark(args.results, hive[1:], args.authority))
    (args.results / "cluster_validation.json").write_text(json.dumps(checks, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(checks), flush=True)


if __name__ == "__main__":
    main()
