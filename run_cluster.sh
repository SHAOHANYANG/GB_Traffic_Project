#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "$0")"
dft="$PWD/collisions.csv"
sha=7b80a3a8d9df7b54633a4019e73c8512ca052b166ca2afac0fff4d1448565edc
if [[ $(id -un) != sy4782_nyu_edu ]]; then
    echo 'Run under the personal NYU course account sy4782_nyu_edu.' >&2
    exit 1
fi
root="$(hdfs getconf -confKey fs.defaultFS)/user/sy4782_nyu_edu/gb_stats19/$sha"
raw="$root/raw/collisions.csv"
parquet="$root/parquet"
out="$PWD/results"
mkdir -p "$out"
printf '%s  %s\n' "$sha" "$dft" | sha256sum -c -
hdfs dfs -mkdir -p "$root/raw"
if ! hdfs dfs -test -e "$raw"; then
    hdfs dfs -put "$dft" "$raw"
fi
[[ $(hdfs dfs -stat '%b' "$raw") == 1534937928 ]]
uploaded_hash=$(hdfs dfs -cat "$raw" | sha256sum)
[[ ${uploaded_hash%% *} == "$sha" ]]
echo 'GB_HDFS_SNAPSHOT_VERIFIED'

spark_args=(--master yarn --deploy-mode client --driver-memory 1g --num-executors 2
            --executor-cores 2 --executor-memory 2g --conf spark.dynamicAllocation.enabled=false
            --conf spark.sql.shuffle.partitions=12 --conf spark.eventLog.enabled=false)
if [[ ! -f "$out/spark_quality.json" ]]; then
    spark-submit "${spark_args[@]}" src/prepare.py "$raw" "$parquet" "$out/spark_quality.json" --snapshot-sha256 "$sha"
fi
hdfs dfs -test -e "$parquet/_SUCCESS"
echo 'GB_SPARK_COMPLETE'

beeline -u jdbc:hive2://localhost:10000 --hivevar "parquet_path=$parquet" \
    --silent=true --showHeader=false --outputformat=tsv2 -f sql/verify.hql > "$out/hive.tsv"
beeline -u jdbc:hive2://localhost:10000 \
    --silent=true --showHeader=false --outputformat=tsv2 -f sql/verify_authority.hql > "$out/hive_authority.tsv"
python3 src/verify_cluster.py reference "$out" --authority
echo 'GB_HIVE_COMPLETE'

if [[ ! -f "$out/benchmarks/environment.json" ]]; then
    csv="$root/benchmark_csv_$(date -u +%Y%m%dT%H%M%SZ)"
    spark-submit "${spark_args[@]}" src/benchmark_spark.py "$parquet" "$csv" "$out/benchmarks" --repeats 3
fi
evidence=(spark_quality.json hive.tsv hive_authority.tsv cluster_validation.json benchmarks)
if [[ ${GB_STATS19_LAYOUT_MATRIX:-0} == 1 ]]; then
    if [[ ! -f "$out/layout_benchmark/environment.json" ]]; then
        layouts="$root/benchmark_layouts_$(date -u +%Y%m%dT%H%M%SZ)"
        spark-submit "${spark_args[@]}" src/benchmark_spark.py "$parquet" "$layouts" \
            "$out/layout_benchmark" --layout-matrix --repeats 3
    fi
    evidence+=(layout_benchmark)
fi
tar -czf "$PWD/GB_STATS19_course_results.tar.gz" -C "$out" "${evidence[@]}"
echo 'GB_CLUSTER_COMPLETE'
