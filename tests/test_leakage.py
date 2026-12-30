"""The features and the split may only use what is known when the estimate is made."""
import numpy as np
import pandas as pd
import pytest

from flotation.config import FEED_ASSAYS, PROCESS_TAGS
from flotation.features import build_features, persistence
from flotation.train import MODELS, temporal_folds, walk_forward

HONEST_SETS = ["process", "history", "full"]


def scramble_unknown(hourly, now, delay):
    """Replace everything not yet known at the end of hour `now`."""
    changed = hourly.copy()
    process = [f"{t}_{s}" for t in PROCESS_TAGS for s in ("mean", "std")]
    changed.loc[changed.index > now, process] = -999.0
    unseen = changed.index > now - pd.Timedelta(hours=delay)
    for assay in FEED_ASSAYS + ["iron_conc", "silica_conc"]:
        changed.loc[unseen, f"{assay}_value"] = -999.0
        changed.loc[unseen, f"{assay}_status"] = "measured"
    return changed


@pytest.mark.parametrize("delay", [1, 2, 4])
@pytest.mark.parametrize("feature_set", HONEST_SETS)
def test_features_do_not_change_when_unknown_values_change(hourly, feature_set, delay):
    for now in hourly.index[[100, 503, 1200]]:
        before = build_features(hourly, feature_set, delay).loc[:now]
        after = build_features(scramble_unknown(hourly, now, delay), feature_set, delay).loc[:now]
        pd.testing.assert_frame_equal(before, after)


def test_the_leakage_check_catches_a_leak(hourly):
    now = hourly.index[503]
    before = build_features(hourly, "full+iron", 1).loc[now]
    after = build_features(scramble_unknown(hourly, now, 1), "full+iron", 1).loc[now]
    assert before["iron_conc_same_hour"] != after["iron_conc_same_hour"]


@pytest.mark.parametrize("feature_set", HONEST_SETS)
def test_honest_sets_never_use_iron_in_the_concentrate(hourly, feature_set):
    changed = hourly.assign(iron_conc_value=0.0)
    pd.testing.assert_frame_equal(build_features(hourly, feature_set), build_features(changed, feature_set))


def test_persistence_skips_filled_values(hourly):
    h = hourly.copy()
    i = 200
    h.iloc[i, h.columns.get_loc("silica_conc_status")] = "interpolated"
    assert persistence(h, 1).iloc[i + 1] == h["silica_conc_value"].iloc[i - 1]


def test_missing_calendar_hours_are_rejected(hourly):
    with pytest.raises(ValueError, match="every calendar hour"):
        build_features(hourly.drop(hourly.index[50]))


@pytest.mark.parametrize("delay", [1, 4])
def test_split_is_temporal(delay):
    index = pd.date_range("2017-03-10", "2017-09-09 23:00", freq="h")
    tested = np.zeros(len(index), dtype=int)
    for month, train, test in temporal_folds(index, delay):
        assert index[test].min() - index[train].max() == pd.Timedelta(hours=delay)
        assert not (train & test).any()
        assert set(index[test].strftime("%Y-%m")) == {month}
        tested += test
    assert (tested[index >= "2017-06-01"] == 1).all() and tested[index < "2017-06-01"].sum() == 0


def test_predictions_do_not_depend_on_later_results(hourly, monkeypatch):
    monkeypatch.setattr("flotation.train.TEST_MONTHS", ["2017-06"])
    now = pd.Timestamp("2017-06-10 12:00")
    before = walk_forward(hourly, MODELS["ridge"][0], "history", 1)
    after = walk_forward(scramble_unknown(hourly, now, 1), MODELS["ridge"][0], "history", 1)
    pd.testing.assert_series_equal(before.loc[:now], after.loc[:now])
