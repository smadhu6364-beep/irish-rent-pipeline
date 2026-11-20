"""EXTRACT: download the RTB average monthly rent dataset (RIA02) from the CSO.

The CSO publishes official statistics through its free PxStat API. No key is
needed. The data comes as JSON-stat 2.0: one long flat list of values plus a
description of the dimensions (year, bedrooms, property type, area) that tell
you which value is which. We save the raw file unchanged, so every later step
can be re-run from the same input (a reproducible pipeline).
"""
from __future__ import annotations

import json
import pathlib
import urllib.request

URL = "https://ws.cso.ie/public/api.restful/PxStat.Data.Cube_API.ReadDataset/RIA02/JSON-stat/2.0/en"
RAW = pathlib.Path(__file__).resolve().parents[1] / "data" / "raw" / "ria02.json"


def extract(url: str = URL, out: pathlib.Path = RAW, timeout: int = 60) -> pathlib.Path:
    """Download the dataset and save it to data/raw. Returns the file path."""
    out.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": "irish-rent-pipeline (student project)"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        body = r.read()
    data = json.loads(body)  # fail early if the API sent something that is not JSON
    if data.get("class") != "dataset":
        raise ValueError("Unexpected response: not a JSON-stat dataset")
    out.write_bytes(body)
    return out


if __name__ == "__main__":
    print("saved", extract())
