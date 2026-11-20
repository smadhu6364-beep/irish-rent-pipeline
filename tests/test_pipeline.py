"""Data quality and logic tests. Run:  python -m pytest -q"""
import pathlib

import duckdb
import pytest

from pipeline.load import DB, load
from pipeline.transform import COUNTIES, classify_area, transform

RAW = pathlib.Path(__file__).resolve().parents[1] / "data" / "raw" / "ria02.json"


@pytest.fixture(scope="module")
def tidy():
    if not RAW.exists():
        pytest.skip("run the pipeline once to download data/raw/ria02.json")
    return transform(RAW)


def test_area_classification():
    assert classify_area("Carlow") == ("Carlow", "county")
    assert classify_area("Dublin 6W") == ("Dublin", "postal district")
    assert classify_area("Swords, Dublin") == ("Dublin", "local area")
    assert classify_area("I.F.S.C., Dublin 1") == ("Dublin", "local area")
    assert classify_area("Cork City") == ("Cork", "town")
    with pytest.raises(ValueError):
        classify_area("Atlantis")


def test_no_missing_or_silly_rents(tidy):
    assert tidy["rent"].notna().all()
    assert tidy["rent"].between(50, 10_000).all(), "rent outside a believable monthly range"


def test_one_row_per_combination(tidy):
    keys = ["year", "area", "bedrooms", "property_type"]
    assert not tidy.duplicated(keys).any()


def test_every_county_is_present(tidy):
    counties = set(tidy.loc[tidy["area_level"] == "county", "area"])
    assert counties == set(COUNTIES)


def test_years_are_continuous(tidy):
    years = sorted(tidy["year"].unique())
    assert years == list(range(years[0], years[-1] + 1))


def test_star_schema_keys(tidy, tmp_path):
    db = tmp_path / "t.duckdb"
    counts = load(tidy, db)
    assert counts["fact_rent"] == len(tidy)
    con = duckdb.connect(str(db))
    # every fact row points at an existing dimension row (referential integrity)
    orphans = con.execute(
        "SELECT COUNT(*) FROM fact_rent f LEFT JOIN dim_area a USING (area_id) WHERE a.area_id IS NULL"
    ).fetchone()[0]
    assert orphans == 0
    assert con.execute("SELECT COUNT(*) = COUNT(DISTINCT area_id) FROM dim_area").fetchone()[0]
    con.close()


def test_dublin_is_dearest_county(tidy):
    latest = tidy[(tidy["area_level"] == "county") & (tidy["bedrooms"] == "All bedrooms")
                  & (tidy["property_type"] == "All property types") & (tidy["year"] == tidy["year"].max())]
    assert latest.sort_values("rent").iloc[-1]["area"] == "Dublin"


def test_every_analysis_returns_rows(tidy, tmp_path):
    """Catches queries that silently return nothing (e.g. a year with no data)."""
    db = tmp_path / "a.duckdb"
    load(tidy, db)
    con = duckdb.connect(str(db))
    sql = (pathlib.Path(__file__).resolve().parents[1] / "sql" / "analysis.sql").read_text(encoding="utf-8")
    con.execute(sql)
    for view in ["q1_growth_since_2015", "q2_yoy", "q3_dublin_premium", "q4_dublin_districts", "q5_bedroom_gap"]:
        assert con.execute(f"SELECT COUNT(*) FROM {view}").fetchone()[0] > 0, view
    con.close()
