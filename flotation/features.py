"""Hourly features. Every one is known at the end of hour h, when silica for h is estimated."""
import pandas as pd

from flotation.config import LAB_DELAY_H, PROCESS_TAGS, TARGET

FEATURE_SETS = ("process", "history", "full", "full+iron")


def known_silica(hourly):
    """Measured results only: an interpolated value contains the next result, and a
    repeated one is not a new measurement."""
    return hourly[f"{TARGET}_value"].where(hourly[f"{TARGET}_status"] == "measured")


def persistence(hourly, delay=LAB_DELAY_H):
    """Newest measured result on hand at the end of each hour."""
    return known_silica(hourly).ffill().shift(delay)


def last_finished_block(hourly, assay, delay):
    """Feed assays hold one value for several hours. Whether that value is known while
    the block is still running is not documented, so only the previous block is used."""
    value = hourly[f"{assay}_value"]
    new_block = hourly[f"{assay}_status"] == "measured"
    return value.shift(1).where(new_block).ffill().shift(delay)


def build_features(hourly, feature_set="full", delay=LAB_DELAY_H):
    """`hourly` is the model_input query indexed by hour, with no hours missing."""
    if not (hourly.index.to_series().diff().dropna() == pd.Timedelta(hours=1)).all():
        raise ValueError("hourly table must have one row for every calendar hour")
    if feature_set not in FEATURE_SETS:
        raise ValueError(f"unknown feature set {feature_set!r}")
    columns = {}
    if feature_set != "history":
        for tag in PROCESS_TAGS:
            mean = hourly[f"{tag}_mean"]
            columns[f"{tag}_mean"] = mean
            columns[f"{tag}_std"] = hourly[f"{tag}_std"]
            columns[f"{tag}_mean_3h"] = mean.rolling(3, min_periods=1).mean()
        for assay in ("iron_feed", "silica_feed"):
            columns[f"{assay}_last_block"] = last_finished_block(hourly, assay, delay)
    if feature_set != "process":
        silica = known_silica(hourly)
        position = pd.Series(range(len(hourly)), index=hourly.index, dtype=float)
        columns["silica_last"] = persistence(hourly, delay)
        columns["silica_age_h"] = position - position.where(silica.notna()).ffill().shift(delay)
        columns["silica_mean_3h"] = silica.rolling(3, min_periods=1).mean().shift(delay)
        columns["silica_mean_24h"] = silica.rolling(24, min_periods=1).mean().shift(delay)
    if feature_set == "full+iron":
        # Leakage on purpose, to measure it: same sample and same analysis as the target.
        columns["iron_conc_same_hour"] = hourly["iron_conc_value"]
    return pd.DataFrame(columns, index=hourly.index)
