"""Índice de Risco Geopolítico (GPR) de Caldara & Iacoviello (AER, 2022), por país.

Ficheiro público: https://www.matteoiacoviello.com/gpr.htm (≈44 países, mensal).
Colunas: GPRC_<ISO3> (índice) e GPRHC_<ISO3> (histórico). Atualizado mensalmente pelos autores.
"""
from __future__ import annotations

import io

import pandas as pd

from .http import get

URL = "https://www.matteoiacoviello.com/gpr_files/data_gpr_export.xls"


def fetch() -> pd.DataFrame:
    """Devolve df longo [iso3, period (AAAA-MM), value] com o GPR por país."""
    r = get(URL)
    r.raise_for_status()
    raw = pd.read_excel(io.BytesIO(r.content))
    date_col = next((c for c in raw.columns if str(c).lower() in ("month", "date")), raw.columns[0])
    raw[date_col] = pd.to_datetime(raw[date_col], errors="coerce")
    cols = [c for c in raw.columns if str(c).startswith("GPRC_")]
    long = raw[[date_col] + cols].melt(id_vars=date_col, var_name="col", value_name="value").dropna()
    long["iso3"] = long["col"].str.replace("GPRC_", "", regex=False)
    long["period"] = long[date_col].dt.strftime("%Y-%m")
    long["code"] = "gpr"
    out = long[["iso3", "code", "period", "value"]]
    if "GPR" in raw.columns:  # índice global
        g = raw[[date_col, "GPR"]].dropna()
        out = pd.concat([out, pd.DataFrame({"iso3": "WLD", "code": "gpr", "period": g[date_col].dt.strftime("%Y-%m"),
                                            "value": g["GPR"]})], ignore_index=True)
    return out


def percentile_latest(df: pd.DataFrame) -> pd.Series:
    """Percentil (0–100) do último valor face à história do próprio país — base do risco."""
    out = {}
    for iso, g in df[df["code"] == "gpr"].groupby("iso3"):
        g = g.sort_values("period")
        if len(g) < 12:
            continue
        last = g["value"].iloc[-1]
        out[iso] = float((g["value"] <= last).mean() * 100)
    return pd.Series(out, name="gpr_pct")
