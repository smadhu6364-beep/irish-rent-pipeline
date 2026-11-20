"""LOAD: build a star schema in DuckDB.

A star schema is how company data warehouses are usually organised:
  * one FACT table with the numbers (rent), and
  * DIMENSION tables describing them (area, year, bedrooms, property type).
The fact table only stores small integer keys pointing at the dimensions.
This keeps it compact, avoids repeating text, and makes BI tools (Power BI)
fast and easy to slice. Power BI calls these "relationships".

    dim_area ─┐
    dim_year ─┼── fact_rent
dim_bedrooms ─┤
dim_property ─┘
"""
from __future__ import annotations

import pathlib

import duckdb
import pandas as pd

DB = pathlib.Path(__file__).resolve().parents[1] / "data" / "rent.duckdb"


def _dim(df: pd.DataFrame, cols: list[str], key: str) -> pd.DataFrame:
    """Unique rows of `cols`, sorted, with a new integer surrogate key."""
    dim = df[cols].drop_duplicates().sort_values(cols).reset_index(drop=True)
    dim.insert(0, key, range(1, len(dim) + 1))
    return dim


def load(tidy: pd.DataFrame, db_path: pathlib.Path = DB) -> dict[str, int]:
    """Write the star schema. Returns row counts per table."""
    dim_area = _dim(tidy, ["area", "county", "area_level"], "area_id")
    dim_year = _dim(tidy, ["year"], "year_id")
    dim_bed = _dim(tidy, ["bedrooms"], "bedrooms_id")
    dim_prop = _dim(tidy, ["property_type"], "property_id")

    fact = (
        tidy.merge(dim_area, on=["area", "county", "area_level"])
        .merge(dim_year, on="year")
        .merge(dim_bed, on="bedrooms")
        .merge(dim_prop, on="property_type")[["area_id", "year_id", "bedrooms_id", "property_id", "rent"]]
    )
    if len(fact) != len(tidy):
        raise ValueError("Rows were lost or duplicated while joining dimensions")

    db_path.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(db_path))
    tables = {"dim_area": dim_area, "dim_year": dim_year, "dim_bedrooms": dim_bed, "dim_property": dim_prop, "fact_rent": fact}
    for name, frame in tables.items():
        con.register("frame", frame)
        con.execute(f"CREATE OR REPLACE TABLE {name} AS SELECT * FROM frame")
        con.unregister("frame")
    con.close()
    return {name: len(frame) for name, frame in tables.items()}
