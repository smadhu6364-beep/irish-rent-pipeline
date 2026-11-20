"""TRANSFORM: turn the JSON-stat cube into a tidy table, one row per rent figure.

JSON-stat stores every combination of the dimensions in one flat list, in
"row-major" order: the last dimension changes fastest. So position i in the
list maps to (year, bedrooms, property type, area) by repeatedly dividing by
the dimension sizes. Most combinations are empty (null) because the RTB does
not publish small samples; we drop those.

We also classify each area:
  county            e.g. "Carlow"
  postal district   e.g. "Dublin 8"
  town              e.g. "Carlow Town", "Cork City"
  local area        e.g. "Swords, Dublin"  (county = text after the comma)
"""
from __future__ import annotations

import itertools
import json
import pathlib

import pandas as pd

COUNTIES = [
    "Carlow", "Cavan", "Clare", "Cork", "Donegal", "Dublin", "Galway", "Kerry", "Kildare", "Kilkenny",
    "Laois", "Leitrim", "Limerick", "Longford", "Louth", "Mayo", "Meath", "Monaghan", "Offaly",
    "Roscommon", "Sligo", "Tipperary", "Waterford", "Westmeath", "Wexford", "Wicklow",
]


def classify_area(label: str) -> tuple[str, str]:
    """Return (county, level) for an RTB area label."""
    if label in COUNTIES:
        return label, "county"
    if label.startswith("Dublin ") and label.split(" ", 1)[1][:1].isdigit():
        return "Dublin", "postal district"
    if ", " in label:
        tail = label.rsplit(", ", 1)[1]
        county = "Dublin" if tail.startswith("Dublin") else tail
        return county, "local area"
    first = label.split(" ")[0]
    if first in COUNTIES:
        return first, "town"
    raise ValueError(f"Cannot place area: {label!r}")


def transform(raw_path: pathlib.Path) -> pd.DataFrame:
    """Read the raw JSON-stat file and return a tidy DataFrame."""
    d = json.loads(raw_path.read_text(encoding="utf-8"))
    ids, sizes, values = d["id"], d["size"], d["value"]
    # Category labels for each dimension, in the order the API lists them.
    labels = []
    for dim in ids:
        cat = d["dimension"][dim]["category"]
        order = cat["index"] if isinstance(cat["index"], list) else sorted(cat["index"], key=cat["index"].get)
        labels.append([cat["label"][code] for code in order])
    assert len(values) == _product(sizes), "value count does not match dimension sizes"

    rows = []
    for combo, value in zip(itertools.product(*labels), values):
        if value is None:
            continue
        rows.append(dict(zip(ids, combo), rent=float(value)))
    df = pd.DataFrame(rows)

    # Friendly column names (the CSO codes change between datasets, so map by position).
    df = df.rename(columns={ids[1]: "year", ids[2]: "bedrooms", ids[3]: "property_type", ids[4]: "area"})
    df = df.drop(columns=[ids[0]])  # the single STATISTIC dimension adds nothing
    df["year"] = df["year"].astype(int)
    placed = df["area"].map(classify_area)
    df["county"] = placed.map(lambda t: t[0])
    df["area_level"] = placed.map(lambda t: t[1])
    return df[["year", "area", "county", "area_level", "bedrooms", "property_type", "rent"]]


def _product(xs: list[int]) -> int:
    n = 1
    for x in xs:
        n *= x
    return n
