# Power BI report

`flotation.pbip` is a Power BI project: the semantic model is stored as TMDL and the report as JSON, so both can be
read and compared in git.

## Open it

1. Create the tables: `python -m flotation.export_powerbi`. Seven Parquet files go to `powerbi/tables/`. Parquet keeps
   the column types, so the decimal separator of the Windows locale does not matter.
2. Open `powerbi/flotation.pbip` in Power BI Desktop.
3. If the repository is not in `D:\Projetos\flotation-soft-sensor`, go to Transform data > Edit parameters and set
   `TablesFolder` to your `powerbi\tables\` folder, with the final backslash.
4. Refresh.

## Pages

- **Model performance.** Error of the chosen model beside persistence, MAE by model, MAE reduction by month, and
  measured against predicted silica. The model slicer does not filter the bar chart or the matrix, which always
  compare every model. A lab delay other than 1 h only has the models trained on the full feature set.
- **Data quality.** Laboratory hours that were measured, repeated or interpolated, and the daily mean of a process tag.

![Data quality page](page_quality.png)

## Model

Star schema, one-to-many, single direction:

| From (one) | To (many) | Key |
|---|---|---|
| `dim_time` | `fact_prediction`, `fact_lab_hourly`, `fact_process_hourly` | `time_key` |
| `dim_model` | `fact_prediction` | `model_key` |
| `dim_assay` | `fact_lab_hourly` | `assay_key` |
| `dim_tag` | `fact_process_hourly` | `tag_key` |

The measures are in [`fact_prediction.tmdl`](flotation.SemanticModel/definition/tables/fact_prediction.tmdl). `MAE`,
`RMSE` and `R2` use measured laboratory values only, as in `reports/`. `Persistence MAE` keeps the selected delay and
ignores the selected model.

## Check the measures

With the report open and refreshed, this compares every DAX result with the CSV files in `reports/`:

```
powershell -File powerbi\check_measures.ps1
```
