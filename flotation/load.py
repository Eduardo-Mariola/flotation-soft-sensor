"""Read the raw ARFF file into a typed table."""
import pandas as pd

from flotation.config import COLUMNS, RAW_FILE


def read_raw(path=RAW_FILE):
    """Return one row per 20 s sample, in file order.

    The file stores every field as quoted text with a decimal comma, and the
    timestamp only carries the hour, so `sample` keeps the position in the hour.
    """
    names = []
    with open(path, encoding="utf-8") as f:
        for header_rows, line in enumerate(f, start=1):
            if line.upper().startswith("@ATTRIBUTE"):
                names.append(line.split()[1].strip('"'))
            if line.upper().startswith("@DATA"):
                break
        else:
            raise ValueError(f"{path}: no @DATA section")
    if len(names) != len(COLUMNS) or names[0] != "date" or names[-1] != "%_Silica_Concentrate":
        raise ValueError(f"{path}: unexpected columns {names}")

    raw = pd.read_csv(path, skiprows=header_rows, header=None, names=COLUMNS,
                      quotechar="'", decimal=",")
    text = [c for c in COLUMNS[1:] if not pd.api.types.is_numeric_dtype(raw[c])]
    if text:
        raise ValueError(f"{path}: columns not parsed as numbers: {text}")
    raw["date"] = pd.to_datetime(raw["date"], format="%Y-%m-%d %H:%M:%S")
    raw = raw.rename(columns={"date": "hour"})
    raw.insert(1, "sample", raw.groupby("hour").cumcount())
    return raw
