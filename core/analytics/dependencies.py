"""Dependências comerciais e poder de estrangulamento (chokepoints).

Critérios GeoDep (Lefebvre & Wibaux, IFE-CEPII WP 2026-16), citados por H. Sander:
  Importação
    C1 concentração das importações: HHI(fornecedores) > 0,4
    C2 concentração das exportações mundiais do produto: HHI(exportadores mundiais) > 0,4
    C3 não-substituibilidade: importações / exportações do produto pelo país > 1
    C4 persistência: C1–C3 verificados no ano corrente e em ≥1 dos 2 anos anteriores
  Exportação (simétrico): HHI(destinos) > 0,4, HHI(importadores mundiais) > 0,4, exportações/importações > 1

Poder de estrangulamento (Clayton, Maggiori & Schreger; slides 47–50):
  A perda de quem é cortado depende da quota controlada pelo "hegemon" e da substituibilidade,
  e é NÃO-LINEAR. Com um agregado CES de fornecedores (elasticidade σ>1), retirar fornecedores
  com quota de despesa s aumenta o custo efetivo do input em  (1 − s)^(−1/(σ−1)) − 1.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

HHI_THRESHOLD = 0.4


def hhi(values) -> float:
    v = np.asarray([x for x in values if x and x > 0], dtype=float)
    if v.size == 0:
        return float("nan")
    s = v / v.sum()
    return float((s ** 2).sum())


def chokepoint_cost_increase(share: float, sigma: float) -> float:
    """Aumento proporcional do custo efetivo do input quando se perde a quota `share`."""
    share = min(max(float(share), 0.0), 1.0)
    if share <= 0:
        return 0.0
    if share >= 1 or sigma <= 1:
        return math.inf  # complementos perfeitos/sem alternativa: perda total
    return (1 - share) ** (-1 / (sigma - 1)) - 1


def loss_curve(sigmas=(1.5, 3, 6), points: int = 60) -> pd.DataFrame:
    rows = []
    for sg in sigmas:
        for s in np.linspace(0, 0.95, points):
            rows.append({"quota_controlada": s, "sigma": f"σ = {sg}",
                         "aumento_custo_pct": 100 * chokepoint_cost_increase(s, sg)})
    return pd.DataFrame(rows)


def _flag(cond) -> str:
    if cond is None or (isinstance(cond, float) and math.isnan(cond)):
        return "n.d."
    return "✔" if cond else "✘"


def import_dependencies(df: pd.DataFrame, persist: pd.DataFrame | None = None) -> pd.DataFrame:
    """df colunas: produto, pais (ISO3), valor, [hhi_mundial], [racio_imp_exp].

    `persist` (opcional): df com produto e dependente_ano_anterior (bool) para C4.
    """
    need = {"produto", "pais", "valor"}
    if not need.issubset(df.columns):
        raise ValueError(f"Faltam colunas: {need - set(df.columns)}")
    df = df.copy()
    for col in ("hhi_mundial", "racio_imp_exp"):
        if col not in df.columns:
            df[col] = np.nan
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df["valor"] = pd.to_numeric(df["valor"], errors="coerce").fillna(0)
    rows = []
    for prod, g in df.groupby("produto"):
        g = g.groupby("pais", as_index=False).agg(valor=("valor", "sum"), hhi_mundial=("hhi_mundial", "max"),
                                                  racio=("racio_imp_exp", "max"))
        total = g["valor"].sum()
        if total <= 0:
            continue
        g["quota"] = g["valor"] / total
        top = g.sort_values("quota", ascending=False).iloc[0]
        h = hhi(g["valor"])
        hw = g["hhi_mundial"].dropna().max() if g["hhi_mundial"].notna().any() else np.nan
        rc = g["racio"].dropna().max() if g["racio"].notna().any() else np.nan
        c1 = bool(h > HHI_THRESHOLD)
        c2 = None if pd.isna(hw) else bool(hw > HHI_THRESHOLD)
        c3 = None if pd.isna(rc) else bool(rc > 1)
        c4 = None
        if persist is not None and "produto" in persist and "dependente_ano_anterior" in persist:
            m = persist.loc[persist["produto"] == prod, "dependente_ano_anterior"]
            c4 = bool(m.iloc[0]) if len(m) else None
        known = [c for c in (c1, c2, c3) if c is not None]
        if all(c is True for c in (c1, c2, c3)) and c4 is not False:
            status = "DEPENDÊNCIA CRÍTICA" if c4 else "DEPENDÊNCIA"
        elif c1 and len(known) < 3:
            status = "ALERTA (dados incompletos)"
        elif c1:
            status = "Concentrado, mas substituível"
        else:
            status = "Diversificado"
        rows.append({"produto": prod, "valor_total": total, "n_fornecedores": len(g), "principal_fornecedor": top["pais"],
                     "quota_principal": top["quota"], "hhi_fornecedores": h, "hhi_mundial": hw, "racio_imp_exp": rc,
                     "C1": _flag(c1), "C2": _flag(c2), "C3": _flag(c3), "C4": _flag(c4), "estado": status})
    if not rows:
        return pd.DataFrame()
    out = pd.DataFrame(rows).sort_values(["hhi_fornecedores"], ascending=False)
    return out[["produto", "estado"] + [c for c in out.columns if c not in ("produto", "estado")]]


def export_dependencies(df: pd.DataFrame) -> pd.DataFrame:
    """df colunas: produto, pais (destino ISO3), valor, [hhi_mundial_import], [racio_exp_imp]."""
    df = df.copy()
    for col in ("hhi_mundial_import", "racio_exp_imp"):
        if col not in df.columns:
            df[col] = np.nan
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df["valor"] = pd.to_numeric(df["valor"], errors="coerce").fillna(0)
    rows = []
    for prod, g in df.groupby("produto"):
        agg = g.groupby("pais")["valor"].sum()
        total = agg.sum()
        if total <= 0:
            continue
        h = hhi(agg.values)
        hw = g["hhi_mundial_import"].max()
        rc = g["racio_exp_imp"].max()
        c1 = bool(h > HHI_THRESHOLD)
        c2 = None if pd.isna(hw) else bool(hw > HHI_THRESHOLD)
        c3 = None if pd.isna(rc) else bool(rc > 1)
        status = ("DEPENDÊNCIA DE MERCADO" if all(c is True for c in (c1, c2, c3))
                  else "ALERTA (mercados concentrados)" if c1 else "Diversificado")
        rows.append({"produto": prod, "valor_total": total, "n_destinos": len(agg), "principal_destino": agg.idxmax(),
                     "quota_principal": agg.max() / total, "hhi_destinos": h, "C1": _flag(c1), "C2": _flag(c2),
                     "C3": _flag(c3), "estado": status})
    return pd.DataFrame(rows).sort_values("hhi_destinos", ascending=False) if rows else pd.DataFrame()


def country_cutoff(df: pd.DataFrame, iso3_list: list[str], sigma: float) -> pd.DataFrame:
    """Simula corte de abastecimento por um país/coligação: quota perdida e aumento de custo por produto."""
    rows = []
    for prod, g in df.groupby("produto"):
        total = g["valor"].sum()
        if total <= 0:
            continue
        lost = g.loc[g["pais"].isin(iso3_list), "valor"].sum() / total
        inc = chokepoint_cost_increase(lost, sigma)
        rows.append({"produto": prod, "quota_perdida": lost, "valor_exposto": lost * total,
                     "aumento_custo_pct": (np.inf if math.isinf(inc) else 100 * inc)})
    return pd.DataFrame(rows).sort_values("quota_perdida", ascending=False) if rows else pd.DataFrame()


def country_concentration(df: pd.DataFrame) -> pd.DataFrame:
    """Peso de cada país no total (para o mapa de exposição)."""
    agg = df.groupby("pais", as_index=False)["valor"].sum()
    agg["quota"] = agg["valor"] / agg["valor"].sum()
    return agg.sort_values("quota", ascending=False)
