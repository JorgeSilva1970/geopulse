"""FRED (Reserva Federal de St. Louis) — Global Economic Policy Uncertainty (GEPUCURRENT). Sem chave (CSV)."""
from __future__ import annotations

import io

import pandas as pd

from .http import get

URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={series}"


def fetch(series: str = "GEPUCURRENT") -> pd.DataFrame:
    r = get(URL.format(series=series))
    r.raise_for_status()
    df = pd.read_csv(io.StringIO(r.text))
    df.columns = ["date", "value"]
    df["value"] = pd.to_numeric(df["value"], errors="coerce")
    df = df.dropna()
    return pd.DataFrame({"iso3": "WLD", "code": series.lower(), "period": pd.to_datetime(df["date"]).dt.strftime("%Y-%m"),
                         "value": df["value"]})
