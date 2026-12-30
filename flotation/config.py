"""Paths, tag names and the assumptions every step shares."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW_FILE = ROOT / "data" / "raw" / "flotation.arff"
DB_FILE = ROOT / "data" / "flotation.duckdb"
REPORTS = ROOT / "reports"

URL = "https://openml.org/data/v1/download/22102136/Quality-Prediction-in-a-Mining-Process.arff"
MD5 = "c1091ada99b288fb881077dbd43ff562"  # published by the OpenML API for data id 43311
SHA256 = "a25122979ba8c5fb9c12e361db61032efc6892a24b5746cc8309da601d9639b2"

FEED_ASSAYS = ["iron_feed", "silica_feed"]
CONC_ASSAYS = ["iron_conc", "silica_conc"]
PROCESS_TAGS = (
    ["starch_flow", "amina_flow", "pulp_flow", "pulp_ph", "pulp_density"]
    + [f"air_flow_{i:02d}" for i in range(1, 8)]
    + [f"level_{i:02d}" for i in range(1, 8)]
)
COLUMNS = ["date"] + FEED_ASSAYS + PROCESS_TAGS + CONC_ASSAYS

TARGET = "silica_conc"
SAMPLES_PER_HOUR = 180  # one row every 20 s

# At the end of hour h the newest laboratory result on hand is the one for hour
# h - LAB_DELAY_H. One hour is the shortest delay possible on an hourly grid, so it
# gives persistence its best case. The data set does not state the real delay.
LAB_DELAY_H = 1

# Identical concentrate results in a row: two happen by chance at 0.01 resolution,
# from the third hour of a run on the value is treated as carried forward.
MIN_REPEAT_RUN = 3
