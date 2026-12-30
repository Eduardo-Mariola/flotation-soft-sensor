-- One row per calendar hour, gap hours included as nulls, so that lags taken by
-- row position are lags in time. Everything the models use comes from here.
WITH process AS (
    PIVOT (SELECT time_key, tag, mean_value, std_value
           FROM fact_process_hourly JOIN dim_tag USING (tag_key))
    ON tag USING first(mean_value) AS mean, first(std_value) AS std
    GROUP BY time_key
),
lab AS (
    PIVOT (SELECT time_key, assay, value_pct, status
           FROM fact_lab_hourly JOIN dim_assay USING (assay_key))
    ON assay USING first(value_pct) AS value, first(status) AS status
    GROUP BY time_key
)
SELECT t.hour_start, p.* EXCLUDE (time_key), l.* EXCLUDE (time_key)
FROM dim_time t
LEFT JOIN process p USING (time_key)
LEFT JOIN lab l USING (time_key)
ORDER BY t.hour_start;
