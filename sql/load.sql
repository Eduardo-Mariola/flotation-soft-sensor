-- Fills the star schema from two staging views registered by flotation/database.py:
--   stg_samples (one row per 20 s sample) and stg_lab (hour, assay, value, status).
INSERT INTO dim_time
WITH span AS (SELECT min(hour) AS first_hour, max(hour) AS last_hour FROM stg_samples),
     hours AS (SELECT unnest(generate_series(first_hour, last_hour, INTERVAL 1 HOUR)) AS h FROM span)
SELECT CAST(strftime(h, '%Y%m%d%H') AS INTEGER), h, CAST(h AS DATE),
       CAST(date_trunc('month', h) AS DATE), week(h), isodow(h), hour(h),
       h IN (SELECT hour FROM stg_samples)
FROM hours
ORDER BY h;

CREATE TEMP TABLE samples_long AS
UNPIVOT (SELECT * EXCLUDE (sample, iron_feed, silica_feed, iron_conc, silica_conc) FROM stg_samples)
ON * EXCLUDE (hour) INTO NAME tag VALUE reading;

INSERT INTO dim_tag
SELECT row_number() OVER (ORDER BY tag), tag,
       CASE WHEN tag LIKE 'air_flow%' THEN 'air flow'
            WHEN tag LIKE 'level%' THEN 'level'
            WHEN tag LIKE 'pulp%' THEN 'pulp'
            ELSE 'reagent' END,
       TRY_CAST(regexp_extract(tag, '_(\d+)$', 1) AS INTEGER)
FROM (SELECT DISTINCT tag FROM samples_long);

INSERT INTO dim_assay
SELECT row_number() OVER (ORDER BY assay), assay,
       CASE WHEN assay LIKE '%_feed' THEN 'feed' ELSE 'concentrate' END
FROM (SELECT DISTINCT assay FROM stg_lab);

-- Rounded far below sensor resolution: differences of 1e-12 are enough to change tree splits.
INSERT INTO fact_process_hourly
SELECT t.time_key, g.tag_key, round(avg(reading), 6), round(stddev_pop(reading), 6), min(reading), max(reading), count(*)
FROM samples_long s
JOIN dim_time t ON t.hour_start = s.hour
JOIN dim_tag g USING (tag)
GROUP BY t.time_key, g.tag_key
ORDER BY t.time_key, g.tag_key;

INSERT INTO fact_lab_hourly
SELECT t.time_key, a.assay_key, l.value, l.status
FROM stg_lab l
JOIN dim_time t ON t.hour_start = l.hour
JOIN dim_assay a USING (assay)
ORDER BY t.time_key, a.assay_key;

DROP TABLE samples_long;
