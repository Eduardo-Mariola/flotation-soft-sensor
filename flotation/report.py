"""Draw the figures and write every measured number into README.md.

Usage: python -m flotation.report           update figures and README
       python -m flotation.report --check   fail if README.md is out of date
"""
import json
import re
import sys

import duckdb
import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd

from flotation.config import DB_FILE, LAB_DELAY_H, REPORTS, ROOT
from flotation.database import query

README = ROOT / "README.md"
INK, MUTED, GRID = "#191919", "#666666", "#e4e4e4"
BLUE, ORANGE = "#257de0", "#f47230"
WEEK = ("2017-08-01", "2017-08-10")  # includes the end of the longest repeated run

LABELS = {
    ("mean", "none"): "Training mean",
    ("persistence", "none"): "Persistence (last lab result)",
    ("ridge", "process"): "Ridge, process data only",
    ("boosting", "process"): "Boosting, process data only",
    ("ridge", "history"): "Ridge, lab history only",
    ("boosting", "history"): "Boosting, lab history only",
    ("ridge", "full"): "Ridge, process + lab history",
    ("boosting", "full"): "Boosting, process + lab history",
}

plt.rcParams.update({"font.size": 10, "text.color": INK, "axes.edgecolor": GRID,
                     "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": INK,
                     "axes.spines.top": False, "axes.spines.right": False})


def read(name):
    return pd.read_csv(REPORTS / f"{name}.csv", keep_default_na=False)


def labelled(table):
    table = table.assign(label=[LABELS.get(k) for k in zip(table.algorithm, table.feature_set)])
    order = list(LABELS.values())
    return table.dropna(subset="label").sort_values("label", key=lambda s: s.map(order.index))


def figure_errors():
    table = labelled(read("metrics_overall")).iloc[::-1]
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.6), sharey=True, layout="constrained")
    for ax, metric in zip(axes, ("mae", "rmse")):
        baseline = table.loc[table.algorithm == "persistence", metric].item()
        colors = [ORANGE if a == "persistence" else MUTED if a == "mean" else BLUE for a in table.algorithm]
        ax.axvline(baseline, color=ORANGE, lw=1, zorder=1)
        ax.scatter(table[metric], table.label, s=60, c=colors, zorder=3)
        for value, label in zip(table[metric], table.label):
            left = value < baseline  # keep the number off the persistence line
            ax.annotate(f"{value:.3f}", (value, label), xytext=(-9 if left else 9, 0),
                        textcoords="offset points", ha="right" if left else "left", va="center",
                        color=MUTED, fontsize=9, bbox={"fc": "white", "ec": "none", "pad": 1})
        ax.set_xlim(0.4, 1.1)
        ax.set_xlabel(f"{metric.upper()} (% silica)")
        ax.grid(axis="y", color=GRID, lw=0.8)
        ax.tick_params(length=0)
        ax.spines["left"].set_visible(False)
    fig.suptitle("Error on measured hours, June to September 2017 (line: persistence)", x=0.01, ha="left")
    fig.savefig(REPORTS / "error_by_model.png", dpi=150)
    plt.close(fig)


def figure_week():
    with duckdb.connect(str(DB_FILE), read_only=True) as con:
        p = query(con, "predictions_vs_lab")
    selected = json.loads((REPORTS / "tuning.json").read_text(encoding="utf-8"))["selected"]
    p = p[(p.lab_delay_h == LAB_DELAY_H) & (p.hour_start >= WEEK[0]) & (p.hour_start < WEEK[1])]
    model = p[(p.algorithm == selected) & (p.feature_set == "full")].set_index("hour_start")
    fig, ax = plt.subplots(figsize=(9, 3.6), layout="constrained")
    filled = model.status != "measured"
    half = pd.Timedelta(minutes=30)
    for i, hour in enumerate(model.index[filled]):
        ax.axvspan(hour - half, hour + half, color="#efefef", lw=0, zorder=0,
                   label="Lab value repeated or interpolated" if i == 0 else None)
    measured = model.actual_pct.where(~filled)
    ax.plot(measured.index, measured, color=INK, lw=1, marker="o", ms=3, label="Measured by the lab")
    ax.plot(model.index, model.predicted_pct, color=BLUE, lw=2, label=f"Soft sensor ({selected}, process + lab history)")
    ax.set_ylabel("Silica in concentrate (%)")
    ax.set_ylim(0, None)
    ax.xaxis.set_major_locator(mdates.DayLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.tick_params(length=0)
    fig.legend(loc="outside upper left", ncols=3, frameon=False, fontsize=9)
    fig.savefig(REPORTS / "prediction_window.png", dpi=150)
    plt.close(fig)


def markdown(header, rows):
    line = "| " + " | ".join(header) + " |"
    rule = "|" + "|".join(["---"] + ["---:"] * (len(header) - 1)) + "|"
    return "\n".join([line, rule] + ["| " + " | ".join(r) + " |" for r in rows])


def blocks():
    q = json.loads((REPORTS / "data_quality.json").read_text(encoding="utf-8"))
    boot = json.loads((REPORTS / "bootstrap.json").read_text(encoding="utf-8"))
    tuning = json.loads((REPORTS / "tuning.json").read_text(encoding="utf-8"))
    overall, monthly, delay = read("metrics_overall"), read("metrics_by_month"), read("metrics_by_delay")
    filled = read("metrics_including_filled")
    selected = boot["selected_before_test"]

    def metric(table, algorithm, features, name):
        return table.loc[(table.algorithm == algorithm) & (table.feature_set == features), name].item()

    def interval(features, name):
        g = boot["gain_over_persistence"][f"{selected}, {features}"]
        return f"{g[name + '_gain']:+.3f} (95% interval {g[name + '_ci95_low']:+.3f} to {g[name + '_ci95_high']:+.3f})"

    hours = q["hours_present"]
    gap = q["gaps"][0]
    share = lambda k: f"{q[k]:,} ({100 * q[k] / hours:.1f}%)"
    quality = "\n".join([
        f"- {q['rows']:,} rows at 20 s cover {hours:,} of {q['hours_in_span']:,} calendar hours. One gap of "
        f"{gap['missing_hours']} hours starts after {gap['last_before'][:16]}.",
        f"- Only {share('silica_measured_hours')} hourly silica values look like real measurements.",
        f"- {share('silica_interpolated_hours')} are interpolated: the value drifts inside the hour. In "
        f"{q['single_interpolated_hours_matching_both_neighbours']} of the {q['single_interpolated_hours']} isolated "
        "cases the ramp ends at the next result, so the fill contains the future.",
        f"- {share('silica_repeated_hours')} repeat an earlier result, for up to {q['silica_longest_repeat_h']} hours.",
        f"- Feed silica changes only {q['silica_feed_changes']} times, and one value lasts "
        f"{q['silica_feed_longest_block_h']} hours.",
    ])

    headline = (
        f"With the lab result available one hour later, the soft sensor chosen before the test period "
        f"({selected}, process + lab history) has MAE {metric(overall, selected, 'full', 'mae'):.3f}, against "
        f"{metric(overall, 'persistence', 'none', 'mae'):.3f} for persistence. MAE gain: {interval('full', 'mae')}. "
        f"RMSE gain: {interval('full', 'rmse')}. The same model without any process data has an RMSE gain of "
        f"{interval('history', 'rmse')}.")
    results = markdown(["Model", "MAE", "RMSE", "R2", "MAE reduction vs persistence"],
                       [[r.label, f"{r.mae:.3f}", f"{r.rmse:.3f}", f"{r.r2:.3f}", f"{r.mae_reduction_pct:+.1f}%"]
                        for r in labelled(overall).itertuples()])
    results += (f"\n\n{metric(overall, 'persistence', 'none', 'n_hours'):,} measured hours. Before June, persistence "
                f"had validation MAE {tuning['persistence_validation_mae']:.3f}, boosting "
                f"{tuning['boosting']['validation_mae']:.3f} and ridge {tuning['ridge']['validation_mae']:.3f}.")

    rows = []
    for month, g in monthly.groupby("month"):
        rows.append([month, str(g.n_hours.iloc[0])] + [
            f"{metric(g, a, f, m):.3f}" for m in ("mae", "rmse", "r2")
            for a, f in (("persistence", "none"), (selected, "full"))])
    by_month = markdown(["Month", "Hours", "MAE pers.", "MAE sensor", "RMSE pers.", "RMSE sensor",
                         "R2 pers.", "R2 sensor"], rows)
    rows = []
    for d, g in delay.groupby("lab_delay_h"):
        rows.append([f"{d} h", f"{metric(g, 'persistence', 'none', 'mae'):.3f}"]
                    + [f"{metric(g, a, 'full', 'mae'):.3f} ({metric(g, a, 'full', 'mae_reduction_pct'):+.1f}%)"
                       for a in ("ridge", "boosting")]
                    + [f"{metric(g, a, 'full', 'r2'):.3f}" for a in ("ridge", "boosting")])
    by_delay = markdown(["Lab delay", "Persistence MAE", "Ridge MAE", "Boosting MAE", "Ridge R2", "Boosting R2"], rows)
    leak = (
        f"Adding iron in the concentrate for the same hour moves the {selected} model from R2 "
        f"{metric(overall, selected, 'full', 'r2'):.3f} to {metric(overall, selected, 'full+iron', 'r2'):.3f} and MAE "
        f"from {metric(overall, selected, 'full', 'mae'):.3f} to {metric(overall, selected, 'full+iron', 'mae'):.3f}.")
    filled_text = (
        f"Scored on all {metric(filled, 'persistence', 'none', 'n_hours'):,} hours, filled values included, "
        f"persistence has MAE {metric(filled, 'persistence', 'none', 'mae'):.3f} and the {selected} model "
        f"{metric(filled, selected, 'full', 'mae'):.3f}.")
    return {"quality": quality, "headline": headline, "results": results, "by_month": by_month,
            "by_delay": by_delay, "leak": leak, "filled": filled_text}


def render(text):
    for name, body in blocks().items():
        pattern = rf"(<!-- {name}:start -->\n).*?(<!-- {name}:end -->)"
        text, count = re.subn(pattern, lambda m: m[1] + body + "\n" + m[2], text, flags=re.S)
        if count != 1:
            raise ValueError(f"README.md needs exactly one {name} block, found {count}")
    return text


def main():
    current = README.read_text(encoding="utf-8")
    updated = render(current)
    if "--check" in sys.argv:
        sys.exit("README.md is out of date" if updated != current else 0)
    figure_errors()
    figure_week()
    README.write_text(updated, encoding="utf-8", newline="\n")
    print("README.md and figures updated")


if __name__ == "__main__":
    main()
