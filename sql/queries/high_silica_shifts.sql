-- The ten 8-hour blocks with the highest measured silica, with amine flow and pH beside them.
WITH hourly AS (
    SELECT t.date, t.hour_of_day // 8 + 1 AS block, t.time_key, f.value_pct AS silica_pct
    FROM fact_lab_hourly f
    JOIN dim_time t USING (time_key)
    JOIN dim_assay a USING (assay_key)
    WHERE a.assay = 'silica_conc' AND f.status = 'measured'
),
process AS (
    SELECT time_key,
           max(mean_value) FILTER (WHERE tag = 'amina_flow') AS amine_flow,
           max(mean_value) FILTER (WHERE tag = 'pulp_ph')    AS pulp_ph
    FROM fact_process_hourly JOIN dim_tag USING (tag_key)
    GROUP BY time_key
)
SELECT date, block, count(*) AS measured_hours,
       round(avg(silica_pct), 2) AS mean_silica_pct,
       round(avg(amine_flow), 1) AS mean_amine_flow,
       round(avg(pulp_ph), 2)    AS mean_pulp_ph
FROM hourly JOIN process USING (time_key)
GROUP BY date, block
HAVING count(*) >= 6
ORDER BY mean_silica_pct DESC, date, block
LIMIT 10;
