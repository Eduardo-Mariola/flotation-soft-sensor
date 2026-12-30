"""Walk-forward training: tune before June, then refit monthly and predict the next month.

Usage: python -m flotation.train
"""
import json

import duckdb
import numpy as np
import pandas as pd
from joblib import Parallel, delayed, parallel_config
from sklearn.base import clone
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.model_selection import GridSearchCV, TimeSeriesSplit
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import FunctionTransformer, StandardScaler

from flotation.config import DB_FILE, LAB_DELAY_H, REPORTS, TARGET
from flotation.database import query
from flotation.features import FEATURE_SETS, build_features, persistence

TEST_MONTHS = ["2017-06", "2017-07", "2017-08", "2017-09"]
DELAYS = [1, 2, 4, 8]

# Air flow 04 and 05 are logged as constants in the first weeks. When they start to move,
# their standardised values reach hundreds, and an unclipped linear model extrapolates.
clip = FunctionTransformer(np.clip, kw_args={"a_min": -3, "a_max": 3})

MODELS = {
    "ridge": (
        make_pipeline(SimpleImputer(strategy="median"), StandardScaler(), clip, Ridge()),
        {"ridge__alpha": [1, 10, 100, 300, 1000, 3000]},
    ),
    "boosting": (
        HistGradientBoostingRegressor(learning_rate=0.05, early_stopping=False, random_state=0),
        {"max_iter": [50, 100, 200], "max_leaf_nodes": [5, 15], "min_samples_leaf": [20, 80]},
    ),
}


def load_hourly(con):
    return query(con, "model_input").set_index("hour_start")


def temporal_folds(index, delay):
    """Yield (month, train_mask, test_mask). At the first prediction of the month, the
    newest label on hand is `delay` hours old, so training stops there."""
    for month in TEST_MONTHS:
        start = pd.Timestamp(month)
        test = (index >= start) & (index < start + pd.offsets.MonthBegin(1))
        yield month, index <= start - pd.Timedelta(hours=delay), test


def tune(hourly):
    """Pick hyperparameters on data before the first test month, in time order."""
    before = hourly.index < pd.Timestamp(TEST_MONTHS[0])
    usable = before & (hourly[f"{TARGET}_status"] == "measured").to_numpy()
    x, y = build_features(hourly)[usable], hourly.loc[usable, f"{TARGET}_value"]
    fitted, report = {}, {}
    for name, (model, grid) in MODELS.items():
        search = GridSearchCV(model, grid, scoring="neg_mean_absolute_error",
                              cv=TimeSeriesSplit(n_splits=4), refit=False).fit(x, y)
        fitted[name] = model.set_params(**search.best_params_)
        report[name] = {"params": search.best_params_, "validation_mae": round(-search.best_score_, 4)}
    last = persistence(hourly)[usable]
    fold_errors = [(last.iloc[rows] - y.iloc[rows]).abs().mean()
                   for _, rows in TimeSeriesSplit(n_splits=4).split(x)]
    report["persistence_validation_mae"] = round(float(np.mean(fold_errors)), 4)
    report["selected"] = min(MODELS, key=lambda m: report[m]["validation_mae"])
    return fitted, report


def walk_forward(hourly, model, feature_set, delay):
    """Predictions for every hour in the test months. Only measured hours train the model."""
    x, y = build_features(hourly, feature_set, delay), hourly[f"{TARGET}_value"]
    measured = (hourly[f"{TARGET}_status"] == "measured").to_numpy()
    has_data = y.notna().to_numpy()
    parts = []
    for _, train, test in temporal_folds(hourly.index, delay):
        model.fit(x[train & measured], y[train & measured])
        rows = x[test & has_data]
        parts.append(pd.Series(model.predict(rows), index=rows.index))
    return pd.concat(parts)


def baselines(hourly, delay):
    y = hourly[f"{TARGET}_value"]
    measured = (hourly[f"{TARGET}_status"] == "measured").to_numpy()
    last, last_parts, mean_parts = persistence(hourly, delay), [], []
    for _, train, test in temporal_folds(hourly.index, delay):
        rows = hourly.index[test & y.notna().to_numpy()]
        last_parts.append(last[rows])
        mean_parts.append(pd.Series(y[train & measured].mean(), index=rows))
    return {"persistence": pd.concat(last_parts), "mean": pd.concat(mean_parts)}


def store(con, predictions):
    con.execute("DELETE FROM fact_prediction")
    con.execute("DELETE FROM dim_model")
    for key, ((algorithm, feature_set, delay), values) in enumerate(predictions.items(), start=1):
        con.execute("INSERT INTO dim_model VALUES (?, ?, ?, ?)", [key, algorithm, feature_set, delay])
        frame = values.rename("predicted").rename_axis("hour").reset_index()
        con.register("stg_prediction", frame)
        con.execute("""INSERT INTO fact_prediction
                       SELECT t.time_key, ?, p.predicted
                       FROM stg_prediction p JOIN dim_time t ON t.hour_start = p.hour""", [key])
        con.unregister("stg_prediction")


def main():
    # Two single-threaded workers: the fits are too small to gain from more threads each.
    with (parallel_config("loky", n_jobs=2, inner_max_num_threads=1),
          duckdb.connect(str(DB_FILE), config={"threads": 2}) as con):
        hourly = load_hourly(con)
        models, report = tune(hourly)
        print(json.dumps(report, indent=2))
        predictions, variants = {}, []
        for delay in DELAYS:
            for name, values in baselines(hourly, delay).items():
                predictions[name, "none", delay] = values
            for feature_set in FEATURE_SETS if delay == LAB_DELAY_H else ("full",):
                variants += [(name, feature_set, delay) for name in models]
        results = Parallel()(delayed(walk_forward)(hourly, clone(models[name]), feature_set, delay)
                             for name, feature_set, delay in variants)
        predictions.update(zip(variants, results))
        store(con, predictions)
    REPORTS.mkdir(exist_ok=True)
    (REPORTS / "tuning.json").write_text(json.dumps(report, indent=2) + "\n",
                                         encoding="utf-8", newline="\n")
    print(f"Stored predictions of {len(predictions)} model variants")


if __name__ == "__main__":
    main()
