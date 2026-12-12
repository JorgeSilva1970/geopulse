"""Índice GeoPulse de risco-país (0 = baixo, 100 = muito elevado) e risco para a empresa.

Componentes (todos normalizados 0–100, maior = mais risco):
  instabilidade   WGI Estabilidade política (−2,5…+2,5)                      → (2,5 − x)/5·100
  institucional   média WGI Estado de direito, Qualidade regulatória, Corrupção → idem
  gpr             percentil do GPR atual face à história do país (Caldara–Iacoviello)
  eventos         intensidade de eventos críticos classificados (últimos 30 dias, severidade²)
  tom_media       tom médio GDELT (≈ −10…+10)                                  → 50 − 5·tom
  macro           inflação e crescimento (stress macroeconómico)
Os pesos são ajustáveis; componentes em falta são ignorados e os pesos renormalizados.

Risco para a empresa = √(Índice país × Índice de exposição), em que a exposição é a quota do país
no total de exposição da empresa, normalizada pelo país mais exposto (lógica probabilidade × impacto).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

DEFAULT_WEIGHTS = {"instabilidade": 0.25, "institucional": 0.15, "gpr": 0.20, "eventos": 0.20,
                   "tom_media": 0.10, "macro": 0.10}

LABELS = {"instabilidade": "Instabilidade política (WGI)", "institucional": "Fragilidade institucional (WGI)",
          "gpr": "Risco geopolítico (GPR)", "eventos": "Eventos críticos recentes",
          "tom_media": "Tom dos media (GDELT)", "macro": "Stress macroeconómico"}


def _wgi_to_risk(x):
    return np.clip((2.5 - x) / 5 * 100, 0, 100)


def event_intensity(articles: pd.DataFrame) -> pd.Series:
    """Σ severidade² com decaimento temporal (meia-vida 10 dias) → escala log 0–100."""
    if articles is None or articles.empty or "severity" not in articles:
        return pd.Series(dtype=float)
    a = articles.dropna(subset=["severity"]).copy()
    if a.empty:
        return pd.Series(dtype=float)
    ref = pd.Timestamp.now("UTC").tz_localize(None)
    dates = pd.to_datetime(a["published"].fillna(a["collected_at"]), errors="coerce")
    age = (ref - dates).dt.total_seconds().div(86400).fillna(15).clip(lower=0)
    a["w"] = (a["severity"].astype(float) ** 2) * np.power(0.5, age / 10)
    raw = a.groupby("iso3")["w"].sum()
    return (np.log1p(raw) / np.log1p(60) * 100).clip(0, 100)


def macro_stress(wide: pd.DataFrame) -> pd.Series:
    if wide is None or wide.empty:
        return pd.Series(dtype=float)
    parts = []
    if "inflation" in wide:
        parts.append(np.clip(wide["inflation"].abs() / 20 * 100, 0, 100))
    if "gdp_growth" in wide:
        parts.append(np.clip((3 - wide["gdp_growth"]) / 8 * 100, 0, 100))
    if not parts:
        return pd.Series(dtype=float)
    return pd.concat(parts, axis=1).mean(axis=1)


def compute(countries: list[str], wide: pd.DataFrame | None, gpr_pct: pd.Series | None,
            events: pd.Series | None, tone: pd.Series | None, exposure: pd.Series | None,
            weights: dict[str, float] | None = None) -> pd.DataFrame:
    w = {**DEFAULT_WEIGHTS, **(weights or {})}
    df = pd.DataFrame(index=pd.Index(countries, name="iso3"))
    wide = wide if wide is not None else pd.DataFrame()
    if "wgi_pv" in wide:
        df["instabilidade"] = _wgi_to_risk(wide["wgi_pv"])
    inst = [c for c in ("wgi_rl", "wgi_rq", "wgi_cc") if c in wide]
    if inst:
        df["institucional"] = _wgi_to_risk(wide[inst].mean(axis=1))
    if gpr_pct is not None and len(gpr_pct):
        df["gpr"] = gpr_pct
    if events is not None:
        df["eventos"] = events.reindex(df.index).fillna(0) if len(events) else 0.0
    if tone is not None and len(tone):
        df["tom_media"] = np.clip(50 - 5 * tone, 0, 100)
    ms = macro_stress(wide)
    if len(ms):
        df["macro"] = ms

    comps = [c for c in DEFAULT_WEIGHTS if c in df.columns]

    def score(row):
        vals = {c: row[c] for c in comps if pd.notna(row.get(c))}
        tw = sum(w[c] for c in vals)
        return np.nan if tw == 0 else sum(w[c] * v for c, v in vals.items()) / tw

    df["score"] = df.apply(score, axis=1) if comps else np.nan
    df["cobertura"] = df[comps].notna().sum(axis=1) / len(DEFAULT_WEIGHTS) if comps else 0

    if exposure is not None and len(exposure) and exposure.sum() > 0:
        share = exposure.reindex(df.index).fillna(0) / exposure.sum()
        df["exposicao_pct"] = share * 100
        idx = share / share.max() * 100 if share.max() > 0 else share
        df["company_risk"] = np.sqrt(df["score"].fillna(0) * idx)
    else:
        df["exposicao_pct"] = np.nan
        df["company_risk"] = np.nan
    return df.reset_index()


def band(score: float) -> str:
    if pd.isna(score):
        return "s/ dados"
    if score >= 70:
        return "🔴 Muito elevado"
    if score >= 55:
        return "🟠 Elevado"
    if score >= 40:
        return "🟡 Moderado"
    return "🟢 Baixo"
