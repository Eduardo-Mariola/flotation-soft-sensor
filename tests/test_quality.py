import numpy as np
import pandas as pd

from flotation.quality import classify_assay, interpolation_matches_neighbours


def assay(values_per_hour, hours=None):
    hours = hours or range(len(values_per_hour))
    start = pd.Timestamp("2017-04-01")
    return pd.concat([pd.DataFrame({"hour": start + pd.Timedelta(hours=h), "silica_conc": v})
                      for h, v in zip(hours, values_per_hour)], ignore_index=True)


def constant(value):
    return np.full(180, value)


def test_ramp_inside_an_hour_is_interpolated():
    ramp = np.linspace(3.0, 2.0, 182)[1:-1]
    out = classify_assay(assay([constant(3.0), ramp, constant(2.0)]), "silica_conc")
    assert out.status.tolist() == ["measured", "interpolated", "measured"]
    assert interpolation_matches_neighbours(out) == (1, 1)


def test_two_equal_results_are_kept_and_three_are_a_repeat():
    two = classify_assay(assay([constant(v) for v in (1.0, 2.0, 2.0, 3.0)]), "silica_conc")
    assert set(two.status) == {"measured"}
    three = classify_assay(assay([constant(v) for v in (1.0, 2.0, 2.0, 2.0, 3.0)]), "silica_conc")
    assert three.status.tolist() == ["measured", "measured", "repeated", "repeated", "measured"]


def test_equal_results_across_a_gap_are_not_a_repeat():
    out = classify_assay(assay([constant(2.0)] * 4, hours=[0, 1, 50, 51]), "silica_conc")
    assert set(out.status) == {"measured"}
