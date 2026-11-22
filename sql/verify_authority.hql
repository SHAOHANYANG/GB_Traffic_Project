-- Use the existing project-specific external table registered by verify.hql.
SELECT year, month, authority, COUNT(*) AS collision_count, COUNT(ksi) AS severity_known,
       COALESCE(SUM(ksi), 0) AS recorded_ksi, COUNT(number_of_casualties) AS casualty_count_known,
       COALESCE(SUM(number_of_casualties), 0) AS casualties,
       SUM(CASE WHEN severity = 1 THEN 1 ELSE 0 END) AS fatal_count,
       SUM(CASE WHEN valid_geo THEN 1 ELSE 0 END) AS valid_geo
FROM sy4782_nyu_edu.gb_stats19_7b80a3a8
GROUP BY year, month, authority
ORDER BY year, month, authority;
