-- Star schema: hourly grain, three dimensions, two fact tables.
CREATE TABLE dim_time (
    time_key    INTEGER PRIMARY KEY,   -- YYYYMMDDHH
    hour_start  TIMESTAMP NOT NULL UNIQUE,
    date        DATE NOT NULL,
    month_start DATE NOT NULL,
    iso_week    INTEGER NOT NULL,
    day_of_week INTEGER NOT NULL,      -- 1 = Monday
    hour_of_day INTEGER NOT NULL,
    has_data    BOOLEAN NOT NULL       -- false inside the logging gap
);

CREATE TABLE dim_tag (
    tag_key     INTEGER PRIMARY KEY,
    tag         VARCHAR NOT NULL UNIQUE,
    tag_group   VARCHAR NOT NULL,      -- reagent, pulp, air flow, level
    flotation_column INTEGER           -- 1 to 7 for air flow and level tags
);

CREATE TABLE dim_assay (
    assay_key   INTEGER PRIMARY KEY,
    assay       VARCHAR NOT NULL UNIQUE,
    stream      VARCHAR NOT NULL       -- feed or concentrate
);

CREATE TABLE fact_process_hourly (
    time_key    INTEGER NOT NULL REFERENCES dim_time,
    tag_key     INTEGER NOT NULL REFERENCES dim_tag,
    mean_value  DOUBLE NOT NULL,
    std_value   DOUBLE NOT NULL,
    min_value   DOUBLE NOT NULL,
    max_value   DOUBLE NOT NULL,
    n_samples   INTEGER NOT NULL,
    PRIMARY KEY (time_key, tag_key)
);

CREATE TABLE fact_lab_hourly (
    time_key    INTEGER NOT NULL REFERENCES dim_time,
    assay_key   INTEGER NOT NULL REFERENCES dim_assay,
    value_pct   DOUBLE NOT NULL,
    status      VARCHAR NOT NULL CHECK (status IN ('measured', 'repeated', 'interpolated')),
    PRIMARY KEY (time_key, assay_key)
);

-- Filled by flotation/train.py.
CREATE TABLE dim_model (
    model_key   INTEGER PRIMARY KEY,
    algorithm   VARCHAR NOT NULL,      -- persistence, mean, ridge, boosting
    feature_set VARCHAR NOT NULL,
    lab_delay_h INTEGER NOT NULL,
    UNIQUE (algorithm, feature_set, lab_delay_h)
);

CREATE TABLE fact_prediction (
    time_key      INTEGER NOT NULL REFERENCES dim_time,
    model_key     INTEGER NOT NULL REFERENCES dim_model,
    predicted_pct DOUBLE NOT NULL,
    PRIMARY KEY (time_key, model_key)
);
