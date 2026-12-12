"""Constrói o contexto compacto que o agente IA recebe (watchlist, eventos, risco, análises)."""
from __future__ import annotations

import pandas as pd

from . import db
from .countries import name
from .credibility import tier_label
from .industries import industry_context
from .sources.topics import EVENT_CATEGORIES


def build(wl, extra: dict | None = None, max_articles: int = 60, days: int = 30) -> str:
    parts = [f"WATCHLIST: {wl.name}",
             "Países: " + ", ".join(f"{name(c)} ({c})" for c in wl.countries),
             "Setores: " + (", ".join(wl.sectors) or "—"),
             "Temas vigiados: " + (", ".join(wl.topics) or "—"),
             "Perfil da empresa: " + (wl.company_profile or "—"),
             f"Sede: {name(wl.hq) if getattr(wl, 'hq', None) else '—'} · Códigos HS: {getattr(wl, 'hs_codes', '') or '—'}",
             industry_context(getattr(wl, "industry", ""), getattr(wl, "activities", []) or [])]

    exp = db.get_exposures(wl.id)
    if not exp.empty:
        tot = exp["valor"].sum() or 1
        g = exp.groupby(["iso3", "tipo"])["valor"].sum().reset_index()
        parts.append("EXPOSIÇÃO DA EMPRESA (quota do total):\n" + "\n".join(
            f"- {name(r.iso3)}: {r.tipo} {r.valor:,.0f} ({r.valor / tot:.0%})" for r in g.itertuples()))

    arts = db.articles_df(wl.countries, days=days)
    if not arts.empty:
        a = arts.copy()
        a["sev"] = a["severity"].fillna(1)
        a["rel"] = a["relevance"].fillna(2)
        a = a.sort_values(["sev", "rel", "published"], ascending=False).head(max_articles)
        lines = []
        for r in a.itertuples():
            dt = pd.to_datetime(r.published).strftime("%Y-%m-%d") if pd.notna(r.published) else "s/d"
            cat = EVENT_CATEGORIES.get(r.category or "", "—")
            tl = tier_label(int(r.tier)) if pd.notna(r.tier) else tier_label(4)
            lines.append(f"- [{dt}] {name(r.iso3) if r.iso3 else '—'} | {cat} | sev {int(r.sev)} | {tl} | "
                         f"{r.source}: {r.title} — {r.summary or ''} <{r.url}>")
        parts.append(f"EVENTOS RECENTES ({days} dias, ordenados por severidade):\n" + "\n".join(lines))
    else:
        parts.append("EVENTOS RECENTES: nenhum recolhido ainda (usar pesquisa web se ativa).")

    hist = db.risk_history(wl.id)
    if not hist.empty:
        last = hist[hist["taken_at"] == hist["taken_at"].max()]
        parts.append("ÍNDICE GEOPULSE (último cálculo, 0–100):\n" + "\n".join(
            f"- {name(r.iso3)}: risco país {r.score:.0f}" +
            (f", risco p/ empresa {r.company_risk:.0f}" if pd.notna(r.company_risk) else "")
            for r in last.sort_values("score", ascending=False).itertuples()))

    for kind in ("dependencias", "poder", "cenarios", "decisao"):
        prev = db.list_analyses(wl.id, kind, limit=1)
        if prev:
            parts.append(f"ÚLTIMA ANÁLISE DE {kind.upper()} ({prev[0].created_at:%Y-%m-%d}):\n{prev[0].content[:2500]}")

    for k, v in (extra or {}).items():
        parts.append(f"{k}:\n{v}")
    return "\n\n".join(parts)
