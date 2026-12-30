-- fact_prediction with the laboratory value beside it, so error measures need no cross-fact join.
SELECT p.time_key, p.model_key, p.predicted_pct, l.value_pct AS actual_pct, l.status
FROM fact_prediction p
JOIN fact_lab_hourly l USING (time_key)
JOIN dim_assay a USING (assay_key)
WHERE a.assay = 'silica_conc'
ORDER BY p.model_key, p.time_key;
