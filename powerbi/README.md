# Power BI guide

`python -m flotation.export_powerbi` writes seven Parquet files to `powerbi/tables/`. Parquet keeps the
column types, so the decimal separator of the Windows locale does not matter. No `.pbix` file is included:
the report still has to be assembled, and the measures below have not been run in Power BI Desktop.

## Model

Get data > Parquet, once per file. Then create these single-direction, one-to-many relationships:

| From (one) | To (many) | Key |
|---|---|---|
| `dim_time` | `fact_prediction`, `fact_lab_hourly`, `fact_process_hourly` | `time_key` |
| `dim_model` | `fact_prediction` | `model_key` |
| `dim_assay` | `fact_lab_hourly` | `assay_key` |
| `dim_tag` | `fact_process_hourly` | `tag_key` |

Mark `dim_time` as a date table only if you add a daily calendar; its grain is one hour. In `dim_model`, add
a label column:

```dax
Model = dim_model[algorithm] & " (" & dim_model[feature_set] & ")"
```

## Measures

Only measured laboratory values are scored, as in `reports/`. With a Portuguese (Brazil) locale, replace the
argument separator `,` with `;`.

```dax
MAE =
AVERAGEX (
    FILTER ( fact_prediction, fact_prediction[status] = "measured" ),
    ABS ( fact_prediction[predicted_pct] - fact_prediction[actual_pct] )
)

RMSE =
SQRT (
    AVERAGEX (
        FILTER ( fact_prediction, fact_prediction[status] = "measured" ),
        ( fact_prediction[predicted_pct] - fact_prediction[actual_pct] ) ^ 2
    )
)

Persistence MAE =
VAR Delay = SELECTEDVALUE ( dim_model[lab_delay_h], 1 )
RETURN
    CALCULATE (
        [MAE],
        REMOVEFILTERS ( dim_model ),
        dim_model[algorithm] = "persistence",
        dim_model[lab_delay_h] = Delay
    )

MAE reduction % = DIVIDE ( [Persistence MAE] - [MAE], [Persistence MAE] )

Measured lab hours % =
DIVIDE (
    CALCULATE ( COUNTROWS ( fact_lab_hourly ), fact_lab_hourly[status] = "measured" ),
    COUNTROWS ( fact_lab_hourly )
)

Average prediction = AVERAGE ( fact_prediction[predicted_pct] )

Average measured silica =
CALCULATE (
    AVERAGE ( fact_lab_hourly[value_pct] ),
    dim_assay[assay] = "silica_conc",
    fact_lab_hourly[status] = "measured"
)
```

## Suggested page

1. Slicers in one row: `dim_model[lab_delay_h]` (single select, 1), `dim_model[Model]`, `dim_time[month_start]`.
2. Cards: `MAE`, `Persistence MAE`, `MAE reduction %`, `RMSE`.
3. Line chart: `dim_time[hour_start]` on the axis, `Average measured silica` and `Average prediction`.
4. Bar chart: `MAE` by `Model`, with `Persistence MAE` as a constant line.
5. Matrix: `Model` by `month_start`, with `MAE reduction %`.
6. Stacked column: laboratory hours by `status` and `month_start`, filtered to `silica_conc`.

Check the measures against `reports/metrics_overall.csv` (delay 1 h, no month filter) before using the page.
