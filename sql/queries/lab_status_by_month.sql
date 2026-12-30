-- How many silica results per month are real measurements.
SELECT t.month_start,
       count(*) AS hours,
       count(*) FILTER (WHERE f.status = 'measured')     AS measured,
       count(*) FILTER (WHERE f.status = 'repeated')     AS repeated,
       count(*) FILTER (WHERE f.status = 'interpolated') AS interpolated,
       round(avg(f.value_pct) FILTER (WHERE f.status = 'measured'), 2) AS mean_silica_pct
FROM fact_lab_hourly f
JOIN dim_time t USING (time_key)
JOIN dim_assay a USING (assay_key)
WHERE a.assay = 'silica_conc'
GROUP BY t.month_start
ORDER BY t.month_start;
