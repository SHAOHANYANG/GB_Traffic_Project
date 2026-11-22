"""Measure full-snapshot CSV and Parquet queries under a single Spark session."""

import argparse
import csv
import json
import random
from pathlib import Path
from time import perf_counter

from pyspark.sql import SparkSession, functions as F


QUERIES = {
    "national_month": "SELECT year, month, COUNT(*), COUNT(ksi), SUM(ksi) FROM records GROUP BY year, month ORDER BY year, month",
    "authority_recent": "SELECT authority, COUNT(*), COUNT(ksi), SUM(ksi) FROM records WHERE year BETWEEN 2024 AND 2025 GROUP BY authority ORDER BY authority",
    "hotspots": """SELECT FLOOR(latitude / 0.01) AS grid_lat, FLOOR(longitude / 0.015) AS grid_lon,
                      COUNT(*) AS collisions FROM records WHERE valid_geo AND year BETWEEN 2024 AND 2025
                      GROUP BY FLOOR(latitude / 0.01), FLOOR(longitude / 0.015)
                      ORDER BY collisions DESC, grid_lat, grid_lon LIMIT 10""",
}


def file_statistics(spark, uri):
    path = spark._jvm.org.apache.hadoop.fs.Path(uri)
    fs = path.getFileSystem(spark.sparkContext._jsc.hadoopConfiguration())
    files = fs.getContentSummary(path)
    return dict(logical_bytes=files.getLength(), files=files.getFileCount())


def layout_matrix(table, root, writers):
    """Write each cell of the experiment from the same rows and input shuffle."""
    cases = {}
    source = table.repartition(writers, "year", "month")
    for kind in ("csv", "parquet"):
        for layout in ("unpartitioned", "year_month"):
            name = f"{kind}_{layout}"
            path = f"{root.rstrip('/')}/{name}"
            writer = source.write.mode("errorifexists")
            if layout == "year_month":
                writer = writer.partitionBy("year", "month")
            start = perf_counter()
            if kind == "csv":
                writer.option("header", True).option("nullValue", "\\N").option("compression", "none").csv(path)
            else:
                writer.option("compression", "snappy").parquet(path)
            cases[name] = dict(path=path, kind=kind, write_seconds=perf_counter() - start)
            print(f"WROTE {name}: {cases[name]['write_seconds']:.3f}s", flush=True)
    return cases


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("parquet")
    parser.add_argument("benchmark_csv", help="New path for the cleaned CSV, or root for four new layout variants")
    parser.add_argument("output", type=Path)
    parser.add_argument("--repeats", type=int, default=5)
    parser.add_argument("--layout-matrix", action="store_true", help="Measure format and partition layout separately")
    parser.add_argument("--writers", type=int, default=12, help="Input shuffle partitions for all four writes")
    args = parser.parse_args()
    if args.repeats < 1 or args.writers < 1:
        parser.error("repeats and writers must be positive")
    spark = SparkSession.builder.appName("GB STATS19 format benchmark").getOrCreate()
    try:
        table = spark.read.parquet(args.parquet)
        schema = table.schema
        if args.layout_matrix:
            cases = layout_matrix(table, args.benchmark_csv, args.writers)
        else:
            start = perf_counter()
            table.write.mode("errorifexists").option("header", True).option("nullValue", "\\N").csv(args.benchmark_csv)
            cases = {"csv": dict(path=args.benchmark_csv, kind="csv", write_seconds=perf_counter() - start),
                     "parquet": dict(path=args.parquet, kind="parquet", write_seconds=None)}
        datasets = {}
        for name, case in cases.items():
            if case["kind"] == "csv":
                datasets[name] = (spark.read.schema(schema).option("header", True).option("mode", "FAILFAST")
                                  .option("nullValue", "\\N").csv(case["path"]))
            else:
                datasets[name] = spark.read.parquet(case["path"])
            case.update(file_statistics(spark, case["path"]))
        expected_rows = table.agg(F.count("*"), F.countDistinct("collision_id")).first()
        digest, = [row.snapshot_sha256 for row in table.select("snapshot_sha256").distinct().collect()]
        measurements, reference = [], {}
        rng = random.Random(42)
        for repetition in range(args.repeats + 1):
            for name, query in QUERIES.items():
                formats = list(datasets)
                rng.shuffle(formats)
                for kind in formats:
                    spark.catalog.clearCache()
                    datasets[kind].createOrReplaceTempView("records")
                    start = perf_counter()
                    rows = spark.sql(query).collect()
                    seconds = perf_counter() - start
                    if rows != reference.setdefault(name, rows):
                        raise ValueError(f"Different CSV/Parquet values in {name}, repetition {repetition}")
                    measurements.append(dict(query=name, format=kind, repetition=repetition,
                                             warmup=repetition == 0, seconds=seconds))
                    print(f"BENCH {repetition} {name} {kind} {seconds:.3f}s", flush=True)
        args.output.mkdir(parents=True, exist_ok=True)
        with (args.output / "runs.csv").open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=measurements[0])
            writer.writeheader()
            writer.writerows(measurements)
        metadata = dict(snapshot_sha256=digest, rows=expected_rows[0], unique_ids=expected_rows[1],
                        spark_version=spark.version, master=spark.sparkContext.master,
                        logical_bytes={name: case["logical_bytes"] for name, case in cases.items()},
                        variants=cases, shuffle_partitions=spark.conf.get("spark.sql.shuffle.partitions"),
                        comparison="OS cache is not controlled. CSV is uncompressed and Parquet uses Snappy in the matrix.")
        if not args.layout_matrix:
            metadata.update(cleaned_csv_conversion_seconds=cases["csv"]["write_seconds"],
                            comparison="Unpartitioned CSV and year/month partitioned Parquet. OS cache is not controlled.")
        (args.output / "environment.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    finally:
        spark.stop()


if __name__ == "__main__":
    main()
