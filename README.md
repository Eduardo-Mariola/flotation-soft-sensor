# Flotation soft sensor

Estimates the silica content of iron ore flotation concentrate every hour, before the laboratory result is
available, and tests whether that estimate is better than repeating the last laboratory result.

**Result: at a one-hour lab delay it is not better on MAE.**

<!-- headline:start -->
With the lab result available one hour later, the soft sensor chosen before the test period (boosting, process + lab history) has MAE 0.520, against 0.512 for persistence. MAE gain: -0.008 (95% interval -0.026 to +0.009). RMSE gain: +0.081 (95% interval +0.058 to +0.102). The same model without any process data has an RMSE gain of +0.087 (95% interval +0.065 to +0.108).
<!-- headline:end -->

The RMSE gain comes from smoothing the last results, not from the process data: the model that sees only
laboratory history does as well. Process data on its own explains almost none of the variance (R2 near zero).

![Error by model](reports/error_by_model.png)

## Data

[Quality Prediction in a Mining Process](https://www.openml.org/d/43311), OpenML id 43311, CC0 public domain:
19 process tags logged every 20 s and four laboratory assays, March to September 2017. The raw file is not in
this repository; the download is checked against the hash published by OpenML.

What the audit (`flotation/quality.py`) found before any modelling:

<!-- quality:start -->
- 737,453 rows at 20 s cover 4,097 of 4,415 calendar hours. One gap of 318 hours starts after 2017-03-16 05:00.
- Only 3,412 (83.3%) hourly silica values look like real measurements.
- 310 (7.6%) are interpolated: the value drifts inside the hour. In 36 of the 36 isolated cases the ramp ends at the next result, so the fill contains the future.
- 375 (9.2%) repeat an earlier result, for up to 73 hours.
- Feed silica changes only 306 times, and one value lasts 792 hours.
<!-- quality:end -->

Interpolated and repeated values are not used as targets, in training or in scoring, and never as "last result".

## Method

- **Storage.** DuckDB star schema at hourly grain (`sql/schema.sql`), queries in `sql/queries/`.
- **Timing.** The estimate for hour h is made at the end of hour h. The newest lab result on hand is the one for
  h - 1, the best case for persistence, because the data set does not state the real delay. Longer delays are below.
- **Features.** Mean, standard deviation and 3 h mean of each process tag; the last finished feed assay block; last
  silica result, its age, and its 3 h and 24 h means.
- **Models.** Ridge regression and histogram gradient boosting. Hyperparameters were chosen with time-ordered
  validation on data before June. Ridge inputs are clipped at 3 standard deviations, because two air flow tags are
  logged as constants in the first weeks and an unclipped linear model extrapolates when they start to move.
- **Split.** Strictly temporal: refit at the start of each month from June to September, predict that month.
- **Intervals.** Bootstrap over whole days.

## Results

<!-- results:start -->
| Model | MAE | RMSE | R2 | MAE reduction vs persistence |
|---|---:|---:|---:|---:|
| Training mean | 0.801 | 0.983 | -0.071 | -56.4% |
| Persistence (last lab result) | 0.512 | 0.806 | 0.279 | +0.0% |
| Ridge, process data only | 0.734 | 0.954 | -0.011 | -43.4% |
| Boosting, process data only | 0.758 | 0.977 | -0.060 | -48.1% |
| Ridge, lab history only | 0.521 | 0.724 | 0.419 | -1.8% |
| Boosting, lab history only | 0.513 | 0.719 | 0.426 | -0.2% |
| Ridge, process + lab history | 0.519 | 0.732 | 0.405 | -1.3% |
| Boosting, process + lab history | 0.520 | 0.725 | 0.417 | -1.6% |

2,071 measured hours. Before June, persistence had validation MAE 0.611, boosting 0.642 and ridge 0.689.
<!-- results:end -->

By month, persistence against the selected model:

<!-- by_month:start -->
| Month | Hours | MAE pers. | MAE sensor | RMSE pers. | RMSE sensor | R2 pers. | R2 sensor |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2017-06 | 659 | 0.471 | 0.482 | 0.740 | 0.677 | 0.191 | 0.322 |
| 2017-07 | 653 | 0.540 | 0.548 | 0.881 | 0.764 | 0.078 | 0.306 |
| 2017-08 | 577 | 0.506 | 0.522 | 0.772 | 0.712 | 0.470 | 0.550 |
| 2017-09 | 182 | 0.578 | 0.554 | 0.859 | 0.790 | 0.272 | 0.384 |
<!-- by_month:end -->

The slower the laboratory, the more a model helps, but R2 falls close to zero as well:

<!-- by_delay:start -->
| Lab delay | Persistence MAE | Ridge MAE | Boosting MAE | Ridge R2 | Boosting R2 |
|---|---:|---:|---:|---:|---:|
| 1 h | 0.512 | 0.519 (-1.3%) | 0.520 (-1.6%) | 0.405 | 0.417 |
| 2 h | 0.634 | 0.610 (+3.8%) | 0.628 (+1.0%) | 0.230 | 0.237 |
| 4 h | 0.782 | 0.682 (+12.8%) | 0.713 (+8.8%) | 0.077 | 0.044 |
| 8 h | 0.928 | 0.723 (+22.1%) | 0.761 (+18.0%) | 0.011 | -0.052 |
<!-- by_delay:end -->

The sensor follows the laboratory with a delay and misses the peaks, which is what a model leaning on past results
looks like:

![Predictions in early August](reports/prediction_window.png)

### Two ways to get a misleading score

**Iron in the concentrate.** It comes from the same sample and analysis as silica, so it is never available earlier.
<!-- leak:start -->
Adding iron in the concentrate for the same hour moves the boosting model from R2 0.417 to 0.628 and MAE from 0.520 to 0.441.
<!-- leak:end -->

**Filled lab values.** A repeated value is predicted perfectly by persistence, and an interpolated one contains the
next result.
<!-- filled:start -->
Scored on all 2,424 hours, filled values included, persistence has MAE 0.470 and the boosting model 0.545.
<!-- filled:end -->

## Limitations

- One plant, about six months, no information on ore type, equipment changes or sampling procedure.
- The hour stamp of a lab result may refer to the start, the end or a composite of the hour; the source does not say.
- The rule for repeated values (three or more equal results in a row) is a judgement and can discard a few real ones.
- Hyperparameters were tuned once on the full feature set at a one-hour delay and reused for the other variants.
- This is an offline study, not a sensor validated for control.

## Reproduce

Python 3.12, about 200 MB of disk for the data. The full run uses two CPU cores.

```
python -m venv .venv
.venv\Scripts\activate          # Linux or macOS: source .venv/bin/activate
pip install -r requirements.txt
python -m flotation             # download, audit, database, training, evaluation, export, report
python -m pytest
python -m flotation.report --check   # every number above matches reports/
```

Power BI tables and DAX measures: [powerbi/README.md](powerbi/README.md).
