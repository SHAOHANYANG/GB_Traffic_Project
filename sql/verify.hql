-- Registers a snapshot-specific table in the existing personal course database.

CREATE EXTERNAL TABLE IF NOT EXISTS sy4782_nyu_edu.gb_stats19_7b80a3a8 (
    collision_id STRING,
    collision_date DATE,
    weekday INT,
    hour INT,
    authority STRING,
    latitude DOUBLE,
    longitude DOUBLE,
    valid_geo BOOLEAN,
    severity INT,
    ksi INT,
    adjusted_ksi DOUBLE,
    number_of_vehicles INT,
    number_of_casualties INT,
    local_authority_district STRING,
    local_authority_ons_district STRING,
    local_authority_highway_current STRING,
    road_type STRING,
    urban_or_rural_area STRING,
    weather_conditions STRING,
    light_conditions STRING,
    road_surface_conditions STRING,
    snapshot_sha256 STRING
)
PARTITIONED BY (year INT, month INT)
STORED AS PARQUET
LOCATION '${hivevar:parquet_path}';

MSCK REPAIR TABLE sy4782_nyu_edu.gb_stats19_7b80a3a8;

SELECT snapshot_sha256, COUNT(*) AS collision_count, COUNT(DISTINCT collision_id) AS unique_ids
FROM sy4782_nyu_edu.gb_stats19_7b80a3a8
GROUP BY snapshot_sha256;

SELECT year, month, COUNT(*) AS collision_count, COUNT(ksi) AS severity_known,
       COALESCE(SUM(ksi), 0) AS recorded_ksi,
       SUM(CASE WHEN valid_geo THEN 1 ELSE 0 END) AS valid_geo
FROM sy4782_nyu_edu.gb_stats19_7b80a3a8
GROUP BY year, month
ORDER BY year, month;
