"""Build the DuckDB star schema and run the queries in sql/queries.

Usage: python -m flotation.database
"""
import duckdb

from flotation.config import DB_FILE, ROOT
from flotation.load import read_raw
from flotation.quality import lab_hourly

SQL = ROOT / "sql"


def build(raw, path=DB_FILE):
    """Create the database from scratch at `path` (':memory:' works for tests)."""
    if path != ":memory:":
        path.parent.mkdir(parents=True, exist_ok=True)
        path.unlink(missing_ok=True)
    # One thread: parallel sums add in a different order each run and change the last digits.
    con = duckdb.connect(str(path), config={"threads": 1})
    con.register("stg_samples", raw)
    con.register("stg_lab", lab_hourly(raw))
    con.execute((SQL / "schema.sql").read_text(encoding="utf-8"))
    con.execute((SQL / "load.sql").read_text(encoding="utf-8"))
    con.unregister("stg_samples")
    con.unregister("stg_lab")
    return con


def query(con, name):
    return con.execute((SQL / "queries" / f"{name}.sql").read_text(encoding="utf-8")).df()


def main():
    with build(read_raw()) as con:
        for table in ("dim_time", "dim_tag", "dim_assay", "fact_process_hourly", "fact_lab_hourly"):
            count = con.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
            print(f"{table}: {count} rows")
        for name in ("lab_status_by_month", "high_silica_shifts"):
            print(f"\n{name}\n{query(con, name).to_string(index=False)}")


if __name__ == "__main__":
    main()
