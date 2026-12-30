"""Classify laboratory values and measure data problems before any modelling.

Usage: python -m flotation.quality
"""
import json

import numpy as np
import pandas as pd

from flotation.config import (CONC_ASSAYS, FEED_ASSAYS, MIN_REPEAT_RUN, PROCESS_TAGS, REPORTS,
                              SAMPLES_PER_HOUR, TARGET)
from flotation.load import read_raw

HOUR = pd.Timedelta(hours=1)


def classify_assay(raw, assay):
    """One row per hour with the value and how it got there.

    interpolated: the value changes inside the hour. A lab result is one number per
        hour, so this is a fill between two results and contains the later one.
    repeated: carried forward from an earlier hour (see MIN_REPEAT_RUN).
    measured: everything else.
    """
    by_hour = raw.groupby("hour")[assay]
    out = pd.DataFrame({"first": by_hour.first(), "last": by_hour.last(),
                        "varies": by_hour.max() > by_hour.min()})
    value = out["first"]
    contiguous = out.index.to_series().diff() == HOUR
    same = (value == value.shift()) & contiguous & ~out["varies"] & ~out["varies"].shift(fill_value=False)
    run = (~same).cumsum()
    run_length = run.map(run.value_counts())
    min_run = MIN_REPEAT_RUN if assay in CONC_ASSAYS else 2  # feed is assayed in multi-hour blocks
    out["value"] = by_hour.mean()
    out["run_length"] = run_length
    out["status"] = np.select([out["varies"], same & (run_length >= min_run)],
                              ["interpolated", "repeated"], "measured")
    return out


def lab_hourly(raw):
    """Long table: hour, assay, value, status."""
    parts = [classify_assay(raw, a)[["value", "status"]].assign(assay=a)
             for a in FEED_ASSAYS + CONC_ASSAYS]
    return pd.concat(parts).reset_index()[["hour", "assay", "value", "status"]]


def interpolation_matches_neighbours(target):
    """Share of single interpolated hours whose ramp starts at the previous result and
    ends at the next one, which shows the fill uses a future result."""
    prev_, next_ = target.shift(1), target.shift(-1)
    single = ((target.status == "interpolated") & (prev_.status != "interpolated")
              & (next_.status != "interpolated") & prev_.value.notna() & next_.value.notna())
    step = (target["last"] - target["first"]) / (SAMPLES_PER_HOUR - 1)
    ok = (((target["first"] - step - prev_["last"]).abs() < 0.01)
          & ((target["last"] + step - next_["first"]).abs() < 0.01))
    return int(single.sum()), int((single & ok).sum())


def audit(raw):
    counts = raw.groupby("hour").size()
    step = counts.index.to_series().diff()
    gaps = step[step > HOUR]
    target = classify_assay(raw, TARGET)
    feed = classify_assay(raw, "silica_feed")
    spread = raw.groupby("hour")[PROCESS_TAGS].agg(lambda s: s.max() == s.min())
    single, matched = interpolation_matches_neighbours(target)
    status = target.status.value_counts()
    return {
        "rows": len(raw),
        "missing_cells": int(raw.isna().sum().sum()),
        "first_hour": str(counts.index[0]),
        "last_hour": str(counts.index[-1]),
        "hours_present": len(counts),
        "hours_in_span": int((counts.index[-1] - counts.index[0]) / HOUR) + 1,
        "incomplete_hours": {str(k): int(v) for k, v in counts[counts != SAMPLES_PER_HOUR].items()},
        "gaps": [{"last_before": str(t - d), "first_after": str(t),
                  "missing_hours": int(d / HOUR) - 1} for t, d in gaps.items()],
        "silica_measured_hours": int(status["measured"]),
        "silica_interpolated_hours": int(status["interpolated"]),
        "silica_repeated_hours": int(status["repeated"]),
        "silica_longest_repeat_h": int(target.run_length.max()),
        "single_interpolated_hours": single,
        "single_interpolated_hours_matching_both_neighbours": matched,
        "silica_feed_changes": int((feed.status == "measured").sum()),
        "silica_feed_longest_block_h": int(feed.run_length.max()),
        "process_tag_hours_flat_pct": {t: round(100 * float(spread[t].mean()), 1)
                                       for t in PROCESS_TAGS if spread[t].any()},
    }


def main():
    result = audit(read_raw())
    REPORTS.mkdir(exist_ok=True)
    text = json.dumps(result, indent=2)
    (REPORTS / "data_quality.json").write_text(text + "\n", encoding="utf-8", newline="\n")
    print(text)


if __name__ == "__main__":
    main()
