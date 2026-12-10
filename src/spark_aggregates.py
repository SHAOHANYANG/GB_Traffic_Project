"""Materialize the Hive verification queries independently with Spark SQL."""

import argparse
import csv
from pathlib import Path

from pyspark.sql import SparkSession


NATIONAL = """
SELECT year, month, COUNT(*), COUNT(ksi), COALESCE(SUM(ksi), 0),
       SUM(CASE WHEN valid_geo THEN 1 ELSE 0 END)
FROM collisions
GROUP BY year, month
ORDER BY year, month
"""
AUTHORITY = """
SELECT year, month, authority, COUNT(*), COUNT(ksi), COALESCE(SUM(ksi), 0),
       COUNT(number_of_casualties), COALESCE(SUM(number_of_casualties), 0),
       SUM(CASE WHEN severity = 1 THEN 1 ELSE 0 END),
       SUM(CASE WHEN valid_geo THEN 1 ELSE 0 END)
FROM collisions
GROUP BY year, month, authority
ORDER BY year, month, authority
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("parquet")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    spark = SparkSession.builder.appName("GB STATS19 Hive cross-check").getOrCreate()
    try:
        spark.read.parquet(args.parquet).createOrReplaceTempView("collisions")
        for name, query in (("spark_month.tsv", NATIONAL), ("spark_authority.tsv", AUTHORITY)):
            path = args.output / name
            temporary = path.with_suffix(".tmp")
            with temporary.open("w", encoding="utf-8", newline="") as stream:
                csv.writer(stream, delimiter="\t", lineterminator="\n").writerows(spark.sql(query).toLocalIterator())
            temporary.replace(path)
    finally:
        spark.stop()


if __name__ == "__main__":
    main()
