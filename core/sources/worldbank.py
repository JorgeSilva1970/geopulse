"""Banco Mundial — indicadores macro e Worldwide Governance Indicators (WGI). Sem chave."""
from __future__ import annotations

import pandas as pd

from .http import get

BASE = "https://api.worldbank.org/v2/country/{countries}/indicator/{code}"

# código interno -> (rótulo PT, [códigos API a tentar], source id, "maior é melhor?")
INDICATORS: dict[str, tuple[str, list[str], int | None, bool]] = {
    "gdp_growth": ("Crescimento do PIB real (%)", ["NY.GDP.MKTP.KD.ZG"], None, True),
    "inflation": ("Inflação (IPC, %)", ["FP.CPI.TOTL.ZG"], None, False),
    "trade_gdp": ("Comércio (% PIB)", ["NE.TRD.GNFS.ZS"], None, True),
    "fdi_gdp": ("IDE líquido (% PIB)", ["BX.KLT.DINV.WD.GD.ZS"], None, True),
    "gdp_ppp": ("PIB PPC (US$ internacionais)", ["NY.GDP.MKTP.PP.CD"], None, True),
    "debt_gdp": ("Dívida do governo central (% PIB)", ["GC.DOD.TOTL.GD.ZS"], None, False),
    # WGI (−2,5 a +2,5). Em 2024 o Banco Mundial passou a usar o prefixo GOV_WGI_ — tentamos ambos.
    "wgi_pv": ("Estabilidade política e ausência de violência (WGI)", ["GOV_WGI_PV.EST", "PV.EST"], 3, True),
    "wgi_rl": ("Estado de direito (WGI)", ["GOV_WGI_RL.EST", "RL.EST"], 3, True),
    "wgi_rq": ("Qualidade regulatória (WGI)", ["GOV_WGI_RQ.EST", "RQ.EST"], 3, True),
    "wgi_cc": ("Controlo da corrupção (WGI)", ["GOV_WGI_CC.EST", "CC.EST"], 3, True),
    "wgi_ge": ("Eficácia governativa (WGI)", ["GOV_WGI_GE.EST", "GE.EST"], 3, True),
    "wgi_va": ("Voz e responsabilização (WGI)", ["GOV_WGI_VA.EST", "VA.EST"], 3, True),
}


def _fetch_code(countries: list[str], api_code: str, source: int | None, years: str) -> pd.DataFrame:
    url = BASE.format(countries=";".join(countries), code=api_code)
    params = {"format": "json", "date": years, "per_page": 20000}
    if source:
        params["source"] = source
    r = get(url, params=params)
    r.raise_for_status()
    data = r.json()
    if not isinstance(data, list) or len(data) < 2 or not data[1]:
        return pd.DataFrame()
    rows = [{"iso3": d.get("countryiso3code"), "period": d.get("date"), "value": d.get("value")}
            for d in data[1] if d.get("value") is not None]
    return pd.DataFrame(rows)


def fetch(countries: list[str], codes: list[str] | None = None, years: str = "2010:2026") -> tuple[pd.DataFrame, list[str]]:
    """Devolve (df[iso3, code, period, value], erros)."""
    frames, errors = [], []
    for code in codes or list(INDICATORS):
        _, api_codes, source, _ = INDICATORS[code]
        got = False
        for api_code in api_codes:
            try:
                df = _fetch_code(countries, api_code, source, years)
            except Exception as exc:  # noqa: BLE001
                errors.append(f"{code}/{api_code}: {exc}")
                continue
            if not df.empty:
                df["code"] = code
                frames.append(df)
                got = True
                break
        if not got and not any(e.startswith(code) for e in errors):
            errors.append(f"{code}: sem dados")
    if not frames:
        return pd.DataFrame(columns=["iso3", "code", "period", "value"]), errors
    out = pd.concat(frames, ignore_index=True)
    return out[out["iso3"].isin(countries)], errors


def latest(df: pd.DataFrame) -> pd.DataFrame:
    """Último valor disponível por país e indicador → tabela larga (iso3 × code)."""
    if df.empty:
        return pd.DataFrame()
    d = df.copy()
    d["period_num"] = pd.to_numeric(d["period"], errors="coerce")
    d = d.sort_values("period_num").groupby(["iso3", "code"]).tail(1)
    return d.pivot(index="iso3", columns="code", values="value")
