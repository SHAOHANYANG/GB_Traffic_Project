"""Independently reconcile monthly Parquet totals using SQLite SQL."""

import argparse
import json
import sqlite3
from collections import defaultdict
from pathlib import Path

import pandas as pd
import pyarrow.dataset as ds


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("parquet")
    parser.add_argument("tables", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    dataset = ds.dataset(args.parquet, format="parquet", partitioning="hive")
    actual = defaultdict(lambda: [0, 0, 0, 0])
    with sqlite3.connect(":memory:") as database:
        database.execute("CREATE TABLE batch (year INTEGER, month INTEGER, ksi INTEGER, valid_geo INTEGER)")
        for batch in dataset.to_batches(columns=["year", "month", "ksi", "valid_geo"], batch_size=100_000):
            values = zip(*(array.to_pylist() for array in batch.columns))
            database.executemany("INSERT INTO batch VALUES (?, ?, ?, ?)", values)
            curs = database.execute("""SELECT year, month, COUNT(*), COUNT(ksi), COALESCE(SUM(ksi),0), SUM(valid_geo)
                                       FROM batch GROUP BY year, month""")
            for year, month, *aggregates in curs:
                key = year, month
                actual[key] = [a + b for a, b in zip(actual[key], aggregates)]
            database.execute("DELETE FROM batch")
            database.commit()
    fields = ["year", "month", "collision_count", "severity_known", "recorded_ksi", "valid_geo"]
    expected = pd.read_csv(args.tables / "national_month.csv")[fields].sort_values(fields[:2]).reset_index(drop=True)
    observed = pd.DataFrame([(*key, *values) for key, values in sorted(actual.items())], columns=fields)
    pd.testing.assert_frame_equal(expected, observed)
    result = dict(engine="SQLite over scanned Parquet batches", periods=len(observed),
                  validated_rows=int(observed.collision_count.sum()), mismatched_periods=0, hive_verified=False)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(result)


if __name__ == "__main__":
    main()
