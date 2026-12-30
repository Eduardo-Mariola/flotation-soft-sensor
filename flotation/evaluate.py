"""Score stored predictions against persistence. Usage: python -m flotation.evaluate"""
import json

import duckdb
import numpy as np
import pandas as pd

from flotation.config import DB_FILE, LAB_DELAY_H, REPORTS
from flotation.database import query

BOOTSTRAP_ROUNDS = 2000


def scores(actual, predicted):
    error = predicted - actual
    return {"n_hours": len(actual), "mae": error.abs().mean(), "rmse": np.sqrt((error**2).mean()),
            "r2": 1 - (error**2).sum() / ((actual - actual.mean()) ** 2).sum()}


def add_skill(table, group):
    """MAE reduction against the persistence row of the same group, in percent."""
    reference = table[table.algorithm == "persistence"].set_index(group)["mae"]
    base = reference.loc[pd.MultiIndex.from_frame(table[group]) if len(group) > 1
                         else table[group[0]]].to_numpy()
    return table.assign(mae_reduction_pct=100 * (1 - table["mae"] / base))


def score_by(predictions, keys):
    rows = [dict(zip(keys, key)) | scores(g.actual_pct, g.predicted_pct)
            for key, g in predictions.groupby(keys, sort=True)]
    return pd.DataFrame(rows)


def daily_bootstrap(model, reference, rounds=BOOTSTRAP_ROUNDS, seed=0):
    """95% intervals of the MAE and RMSE gain over the reference (positive = model better),
    resampling whole days because errors of neighbouring hours are not independent."""
    joined = model.set_index("hour_start")[["actual_pct", "predicted_pct"]].join(
        reference.set_index("hour_start")["predicted_pct"].rename("reference_pct"))
    e_model = joined.predicted_pct - joined.actual_pct
    e_ref = joined.reference_pct - joined.actual_pct
    sums = pd.DataFrame({"abs_model": e_model.abs(), "abs_ref": e_ref.abs(),
                         "sq_model": e_model**2, "sq_ref": e_ref**2, "n": 1})
    daily = sums.groupby(sums.index.normalize()).sum().to_numpy()
    draws = np.random.default_rng(seed).integers(0, len(daily), size=(rounds, len(daily)))

    def gains(totals):
        abs_model, abs_ref, sq_model, sq_ref, n = totals.T
        return (abs_ref - abs_model) / n, np.sqrt(sq_ref / n) - np.sqrt(sq_model / n)

    observed, sampled = gains(daily.sum(axis=0)), gains(daily[draws].sum(axis=1))
    result = {}
    for name, value, sample in zip(("mae", "rmse"), observed, sampled):
        low, high = np.percentile(sample, [2.5, 97.5])
        result |= {f"{name}_gain": float(value), f"{name}_ci95_low": float(low),
                   f"{name}_ci95_high": float(high)}
    return result


def main():
    with duckdb.connect(str(DB_FILE), read_only=True) as con:
        predictions = query(con, "predictions_vs_lab")
    REPORTS.mkdir(exist_ok=True)
    selected = json.loads((REPORTS / "tuning.json").read_text(encoding="utf-8"))["selected"]
    measured = predictions[predictions.status == "measured"]
    main_delay = measured[measured.lab_delay_h == LAB_DELAY_H]
    model = ["algorithm", "feature_set"]

    overall = add_skill(score_by(main_delay.assign(all="all"), ["all"] + model), ["all"]).drop(columns="all")
    monthly = add_skill(score_by(main_delay, ["month"] + model), ["month"])
    comparable = measured[measured.feature_set.isin(["none", "full"])]
    delay = add_skill(score_by(comparable, ["lab_delay_h"] + model), ["lab_delay_h"])
    # The same predictions scored on every hour, filled values included.
    every_hour = predictions[(predictions.lab_delay_h == LAB_DELAY_H)
                             & predictions.feature_set.isin(["none", "full"])]
    filled = add_skill(score_by(every_hour.assign(all="all"), ["all"] + model), ["all"]).drop(columns="all")

    last = main_delay[main_delay.algorithm == "persistence"]
    intervals = {}
    for (name, features), chosen in main_delay[main_delay.feature_set.isin(["full", "history"])].groupby(model):
        intervals[f"{name}, {features}"] = {k: round(v, 3) for k, v in daily_bootstrap(chosen, last).items()}

    for name, table in {"metrics_overall": overall, "metrics_by_month": monthly,
                        "metrics_by_delay": delay, "metrics_including_filled": filled}.items():
        table.round(3).to_csv(REPORTS / f"{name}.csv", index=False, lineterminator="\n")
        print(f"\n{name}\n{table.round(3).to_string(index=False)}")
    summary = {"selected_before_test": selected, "gain_over_persistence": intervals}
    (REPORTS / "bootstrap.json").write_text(json.dumps(summary, indent=2) + "\n",
                                            encoding="utf-8", newline="\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
