"""Synthetic plant data, so the tests run without the 185 MB download."""
import numpy as np
import pandas as pd
import pytest

from flotation.config import COLUMNS, PROCESS_TAGS

SAMPLES = 6  # samples per synthetic hour


def make_raw(start="2017-05-01", hours=24 * 75, seed=0):
    rng = np.random.default_rng(seed)
    hour = np.repeat(pd.date_range(start, periods=hours, freq="h"), SAMPLES)
    raw = pd.DataFrame({"hour": hour, "sample": np.tile(np.arange(SAMPLES), hours)})
    for tag in PROCESS_TAGS:
        raw[tag] = rng.normal(100, 5, len(raw))
    block = np.repeat(rng.normal(55, 3, hours // 6 + 1), 6 * SAMPLES)[: len(raw)]
    raw["iron_feed"], raw["silica_feed"] = block.round(2), (70 - block).round(2)
    # Consecutive results always differ, so none is mistaken for a repeat.
    silica = (2 + np.cumsum(rng.choice([-1, 1], hours) * 0.05)).round(2)
    raw["silica_conc"] = np.repeat(silica, SAMPLES)
    raw["iron_conc"] = np.repeat((68 - silica).round(2), SAMPLES)
    return raw[["hour", "sample"] + COLUMNS[1:]]


@pytest.fixture
def raw():
    return make_raw()


@pytest.fixture(scope="session")
def hourly():
    from flotation.database import build
    from flotation.train import load_hourly

    with build(make_raw(), ":memory:") as con:
        return load_hourly(con)
