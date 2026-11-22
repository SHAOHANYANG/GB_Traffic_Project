"""Clean STATS19 collisions with Spark, preserving source codes and scope."""

import argparse
import json
from pathlib import Path

from pyspark.sql import SparkSession, Window, functions as F


CODE_FIELDS = (
    "local_authority_district", "local_authority_ons_district",
    "local_authority_highway_current", "road_type", "urban_or_rural_area",
    "weather_conditions", "light_conditions", "road_surface_conditions",
)
COUNTS = ("number_of_vehicles", "number_of_casualties")


def sum_flag(predicate, alias):
    return F.count(F.when(predicate, 1)).alias(alias)


def read_raw(spark, path):
    return (spark.read.option("header", True).option("mode", "FAILFAST")
            .option("enforceSchema", False).csv(path))


def clean(raw):
    cols = [
        "collision_index", "collision_year", "date", "time", "latitude", "longitude",
        "collision_severity", "collision_adjusted_severity_serious", *CODE_FIELDS, *COUNTS,
    ]
    missing = set(cols) - set(raw.columns)
    if missing:
        raise ValueError(f"Missing collision fields: {sorted(missing)}")
    rows = raw.select(*(F.trim(F.col(name)).alias(name) for name in cols))
    rows = rows.withColumnRenamed("collision_index", "collision_id")
    rows = rows.withColumn("date_parsed", F.to_date("date", "dd/MM/yyyy"))
    rows = rows.withColumn("year", F.col("collision_year").cast("int"))
    rows = rows.withColumn("issue", F.when(
        F.col("collision_id").isNull() | (F.length("collision_id") == 0), "missing_id"
    ).when(F.col("date_parsed").isNull(), "bad_date").when(
        F.col("year").isNull() | (F.year("date_parsed") != F.col("year")), "year_mismatch"
    ))
    return rows


def standardize(rows):
    rows = rows.withColumn("month", F.month("date_parsed"))
    rows = rows.withColumn("weekday", (F.dayofweek("date_parsed") + 5) % 7 + 1)
    rows = rows.withColumn("hour", F.when(F.col("time").rlike(r"^(?:[01]\d|2[0-3]):[0-5]\d$"),
                                           F.substring("time", 1, 2).cast("int")))
    rows = rows.withColumn("authority", F.when(F.col("local_authority_ons_district").rlike(
        r"^[ESW]\d{8}$"), F.col("local_authority_ons_district")).when(
        F.col("local_authority_district").rlike(r"^\d+$") &
        (F.col("local_authority_district").cast("int") > 0),
        F.concat(F.lit("legacy:"), "local_authority_district")
    ).otherwise("UNKNOWN"))
    for field in ("latitude", "longitude", "collision_adjusted_severity_serious"):
        rows = rows.withColumn(field, F.col(field).cast("double"))
    for field in COUNTS:
        value = F.col(field).cast("int")
        rows = rows.withColumn(field, F.when(value >= 0, value))
    rows = rows.withColumn("severity", F.when(F.col("collision_severity").isin("1", "2", "3"),
                                            F.col("collision_severity").cast("int")))
    rows = rows.withColumn("ksi", F.when(F.col("severity").isNotNull(),
                                         F.col("severity").isin(1, 2).cast("int")))
    probability = F.col("collision_adjusted_severity_serious")
    rows = rows.withColumn("adjusted_ksi", F.when(F.col("severity") == 1, F.lit(1.0)).when(
        (F.col("year") >= 2005) & F.col("severity").isin(2, 3) & probability.between(0, 1), probability))
    valid_geo = F.col("latitude").between(49, 61.5) & F.col("longitude").between(-9, 3)
    rows = rows.withColumn("valid_geo", F.coalesce(valid_geo, F.lit(False)))
    return rows.select(
        "collision_id", F.col("date_parsed").alias("collision_date"), "year", "month",
        "weekday", "hour", "authority", "latitude", "longitude", "valid_geo", "severity",
        "ksi", "adjusted_ksi", *COUNTS, *CODE_FIELDS,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw")
    parser.add_argument("parquet", help="New output path on file:// or hdfs://")
    parser.add_argument("audit", type=Path)
    parser.add_argument("--snapshot-sha256", required=True)
    parser.add_argument("--shuffle-partitions", type=int, default=12)
    args = parser.parse_args()
    spark = (SparkSession.builder.appName("GB STATS19 clean")
             .config("spark.sql.ansi.enabled", "false")
             .config("spark.sql.legacy.timeParserPolicy", "CORRECTED")
             .config("spark.sql.shuffle.partitions", str(args.shuffle_partitions)).getOrCreate())
    spark.sparkContext.setLogLevel("WARN")
    try:
        staged = clean(read_raw(spark, args.raw))
        input_profile = staged.groupBy("issue").count().collect()
        issues = {row.issue or "eligible": row["count"] for row in input_profile}
        eligible = staged.filter(F.col("issue").isNull()).drop("issue")
        # The input has no revision timestamp. Keep the same selected record on every rerun.
        order = [F.col(name).asc_nulls_last() for name in sorted(eligible.columns) if name != "collision_id"]
        window = Window.partitionBy("collision_id").orderBy(*order)
        unique = eligible.withColumn("row_num", F.row_number().over(window)).filter("row_num = 1")
        output = standardize(unique).withColumn("snapshot_sha256", F.lit(args.snapshot_sha256))
        (output.repartition(args.shuffle_partitions, "year", "month").write.mode("errorifexists")
         .partitionBy("year", "month").parquet(args.parquet))
        cleaned = spark.read.parquet(args.parquet)
        stats = cleaned.agg(
            F.count("*").alias("clean_rows"), F.min("collision_date").alias("min_date"),
            F.max("collision_date").alias("max_date"), sum_flag(~F.col("valid_geo"), "invalid_geo"),
            sum_flag(F.col("authority") == "UNKNOWN", "unknown_authority"),
            sum_flag(F.col("authority").startswith("legacy:"), "legacy_authority"),
            sum_flag(F.col("hour").isNull(), "missing_hour"),
            sum_flag(F.col("severity").isNull(), "missing_severity"),
        ).first().asDict()
        if not stats["clean_rows"]:
            raise ValueError("No eligible collision records")
        profile = dict(snapshot_sha256=args.snapshot_sha256, spark_version=spark.version,
                       spark_master=spark.sparkContext.master, raw_rows=sum(issues.values()),
                       input_issue_counts=issues,
                       removed_duplicate_ids=issues.get("eligible", 0) - stats["clean_rows"], **stats)
        args.audit.parent.mkdir(parents=True, exist_ok=True)
        args.audit.write_text(json.dumps(profile, default=str, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(profile, default=str), flush=True)
    finally:
        spark.stop()


if __name__ == "__main__":
    main()
