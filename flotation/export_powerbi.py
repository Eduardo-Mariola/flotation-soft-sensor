"""Export the star schema as Parquet for Power BI. Usage: python -m flotation.export_powerbi"""
import duckdb

from flotation.config import DB_FILE, ROOT
from flotation.database import SQL

OUT = ROOT / "powerbi" / "tables"
TABLES = {name: f"SELECT * FROM {name}" for name in
          ("dim_time", "dim_tag", "dim_assay", "dim_model", "fact_process_hourly", "fact_lab_hourly")}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    sources = TABLES | {"fact_prediction":
                        (SQL / "queries" / "powerbi_predictions.sql").read_text(encoding="utf-8").rstrip().rstrip(";")}
    with duckdb.connect(str(DB_FILE), read_only=True, config={"threads": 2}) as con:
        for name, sql in sources.items():
            path = OUT / f"{name}.parquet"
            con.execute(f"COPY ({sql}) TO '{path.as_posix()}' (FORMAT parquet)")
            expected = con.execute(f"SELECT count(*) FROM {name}").fetchone()[0]
            written = con.execute(f"SELECT count(*) FROM '{path.as_posix()}'").fetchone()[0]
            if written != expected:
                raise RuntimeError(f"{name}: wrote {written} rows, expected {expected}")
            print(f"{path.name}: {written} rows")


if __name__ == "__main__":
    main()
