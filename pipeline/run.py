"""Run the whole pipeline: extract -> transform -> load -> analyse -> export.

    python -m pipeline.run            (download fresh data)
    python -m pipeline.run --offline  (reuse data/raw/ria02.json)

Exports CSVs to outputs/ for Power BI and for the README charts.
"""
from __future__ import annotations

import pathlib
import sys

import duckdb

from .extract import RAW, extract
from .load import DB, load
from .transform import transform

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs"
VIEWS = ["q1_growth_since_2015", "q2_yoy", "q3_dublin_premium", "q4_dublin_districts", "q5_bedroom_gap"]


def main(offline: bool = False) -> None:
    raw = RAW if offline and RAW.exists() else extract()
    tidy = transform(raw)
    counts = load(tidy)
    print("loaded:", counts)

    con = duckdb.connect(str(DB))
    con.execute((ROOT / "sql" / "analysis.sql").read_text(encoding="utf-8"))
    OUT.mkdir(exist_ok=True)
    for v in VIEWS:
        con.execute(f"COPY (SELECT * FROM {v}) TO '{(OUT / (v + '.csv')).as_posix()}' (HEADER, DELIMITER ',')")
    # Star schema tables too, so Power BI can rebuild the model.
    for t in ["fact_rent", "dim_area", "dim_year", "dim_bedrooms", "dim_property"]:
        con.execute(f"COPY {t} TO '{(OUT / (t + '.csv')).as_posix()}' (HEADER, DELIMITER ',')")
    print(con.execute("SELECT * FROM q1_growth_since_2015 LIMIT 5").df().to_string(index=False))
    con.close()


if __name__ == "__main__":
    main(offline="--offline" in sys.argv)
