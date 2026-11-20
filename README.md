# Irish Rent Tracker: an automated data pipeline

An end-to-end pipeline on official Irish rent data: it **extracts** the RTB average monthly rent dataset from the CSO's public API, **transforms** it into a tidy table, **loads** it into a **star schema** in DuckDB, **analyses** it with SQL window functions, and **refreshes itself every month** with GitHub Actions. Outputs are CSVs ready for Power BI.

**Data:** RTB Average Monthly Rent Report (CSO table RIA02), 2008 to 2025, 438 areas, 7 bedroom groups, 6 property types: **113,679 rent figures**.

## What it found

| Question | Answer |
|---|---|
| Fastest rent growth since 2015 | **Longford +157%** (€436 to €1,120 a month), then Limerick +144%, Cavan +132% |
| Slowest growth since 2015 | **Sligo +58%**, Dublin +70%, Kildare +81% |
| Dublin premium over the rest of Ireland | Peaked at **2.03x in 2015**, down to **1.69x in 2025** as rents outside Dublin caught up |
| Dublin rent, latest year | **€2,159 a month in 2025**, up 4.4% on 2024 |
| Dearest and cheapest Dublin districts | **Dublin 4 €2,168**, Dublin 10 €1,348 (2021, the last year the RTB published districts) |
| Price of a second bedroom | Largest in **Wicklow (+€532)** and Dublin (+€511) |

## How it works

```
CSO PxStat API ──extract──> data/raw/ria02.json ──transform──> tidy table ──load──> DuckDB star schema ──SQL──> outputs/*.csv ──> Power BI
                                                                                    ^
                                                          GitHub Actions: monthly refresh + tests
```

| Step | File | What it does |
|---|---|---|
| Extract | `pipeline/extract.py` | Downloads the JSON-stat dataset from the CSO API (no key needed) and keeps the raw file |
| Transform | `pipeline/transform.py` | Maps the flat JSON-stat value list back to year, bedrooms, property type and area; drops suppressed figures; classifies each area as county, postal district, town or local area |
| Load | `pipeline/load.py` | Builds a star schema: `fact_rent` plus `dim_area`, `dim_year`, `dim_bedrooms`, `dim_property` with integer keys |
| Analyse | `sql/analysis.sql` | Window functions (`FIRST_VALUE`, `LAG`, `RANK`), `FILTER` aggregates and views for each question |
| Test | `tests/test_pipeline.py` | 8 data-quality tests: no missing or impossible rents, unique keys, all 26 counties, continuous years, referential integrity, no empty results |
| Automate | `.github/workflows/refresh.yml` | Runs the pipeline and tests on every push and on the 2nd of each month, and commits refreshed outputs |

## Star schema

```
 dim_area (area_id, area, county, area_level)  ─┐
 dim_year (year_id, year)                        ├── fact_rent (area_id, year_id, bedrooms_id, property_id, rent)
 dim_bedrooms (bedrooms_id, bedrooms)            │
 dim_property (property_id, property_type)      ─┘
```

## Run it

```
pip install -r requirements.txt
python -m pipeline.run          # download, build and analyse
python -m pytest -q             # data-quality tests
```

In Power BI: load the five `outputs/fact_*` and `outputs/dim_*` CSVs and relate each dimension's key to the fact table.

## Notes and limits

- The RTB suppresses figures for small samples, so about two thirds of possible combinations are empty; they are dropped, not filled.
- Dublin postal-district figures stop in 2021; the district analysis uses the latest year available and says so.
- Figures are averages of new tenancies registered with the RTB, not all rents paid.

Source: CSO PxStat, table RIA02 (RTB Average Monthly Rent Report), used under the CSO's open data licence.
