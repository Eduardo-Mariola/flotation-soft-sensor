import pandas as pd
import pytest

from flotation.database import build, query


def test_hourly_facts_match_the_samples_and_gap_hours_are_kept(raw):
    gap = pd.Timestamp("2017-05-02 05:00")
    raw = raw[raw.hour != gap]
    with build(raw, ":memory:") as con:
        hourly = query(con, "model_input").set_index("hour_start")
    assert len(hourly) == raw.hour.nunique() + 1
    assert hourly.loc[gap].isna().all()
    hour = pd.Timestamp("2017-05-03 07:00")
    samples = raw[raw.hour == hour]
    assert hourly.loc[hour, "pulp_ph_mean"] == pytest.approx(samples.pulp_ph.mean())
    assert hourly.loc[hour, "pulp_ph_std"] == pytest.approx(samples.pulp_ph.std(ddof=0))
    assert hourly.loc[hour, "silica_conc_value"] == pytest.approx(samples.silica_conc.iloc[0])


def test_two_builds_give_identical_facts(raw):
    sql = "SELECT * FROM fact_process_hourly ORDER BY time_key, tag_key"
    with build(raw, ":memory:") as first, build(raw, ":memory:") as second:
        pd.testing.assert_frame_equal(first.execute(sql).df(), second.execute(sql).df(), check_exact=True)
