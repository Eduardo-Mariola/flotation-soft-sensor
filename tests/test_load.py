import numpy as np
import pandas as pd
import pytest

from flotation.config import COLUMNS
from flotation.download import verify
from flotation.load import read_raw


def write_arff(path, rows, last_column="%_Silica_Concentrate"):
    names = ["date"] + [f"c{i}" for i in range(len(COLUMNS) - 2)] + [f'"{last_column}"']
    header = ["% comment", "@RELATION x"] + [f"@ATTRIBUTE {n} STRING" for n in names] + ["", "@DATA"]
    path.write_text("\n".join(header + rows) + "\n", encoding="utf-8")


def row(hour, value):
    return ",".join([f"'{hour}'"] + [f"'{value}'"] * (len(COLUMNS) - 1))


def test_decimal_comma_and_sample_position(tmp_path):
    path = tmp_path / "x.arff"
    write_arff(path, [row("2017-03-10 01:00:00", "55,2"), row("2017-03-10 01:00:00", "3019,53"),
                      row("2017-03-10 02:00:00", "7")])
    raw = read_raw(path)
    assert raw["silica_conc"].tolist() == [55.2, 3019.53, 7.0]
    assert raw["sample"].tolist() == [0, 1, 0]
    assert raw["hour"].iloc[2] == pd.Timestamp("2017-03-10 02:00")
    assert all(raw[c].dtype == np.float64 for c in COLUMNS[1:])


def test_unparsed_text_is_rejected(tmp_path):
    path = tmp_path / "x.arff"
    write_arff(path, [row("2017-03-10 01:00:00", "bad")])
    with pytest.raises(ValueError, match="not parsed"):
        read_raw(path)


def test_changed_columns_are_rejected(tmp_path):
    path = tmp_path / "x.arff"
    write_arff(path, [row("2017-03-10 01:00:00", "1,0")], last_column="other")
    with pytest.raises(ValueError, match="unexpected columns"):
        read_raw(path)


def test_wrong_hash_is_rejected(tmp_path):
    path = tmp_path / "x.arff"
    path.write_text("tampered")
    with pytest.raises(ValueError, match="md5"):
        verify(path)
