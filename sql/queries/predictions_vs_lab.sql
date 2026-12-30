-- Every stored prediction beside the laboratory value of the same hour.
SELECT t.hour_start, strftime(t.hour_start, '%Y-%m') AS month,
       m.algorithm, m.feature_set, m.lab_delay_h,
       l.status, l.value_pct AS actual_pct, p.predicted_pct
FROM fact_prediction p
JOIN dim_model m USING (model_key)
JOIN dim_time t USING (time_key)
JOIN fact_lab_hourly l USING (time_key)
JOIN dim_assay a USING (assay_key)
WHERE a.assay = 'silica_conc'
ORDER BY m.lab_delay_h, m.feature_set, m.algorithm, t.hour_start;
