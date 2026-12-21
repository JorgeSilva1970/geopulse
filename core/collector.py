"""Orquestração da recolha (usada pela página Radar e pelo cron job do Render)."""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Callable

import pandas as pd

from . import config, db
from .ai import agent
from .analytics import risk_index
from .sources import gdelt, gpr, reliefweb, rss, worldbank

log = logging.getLogger(__name__)

Progress = Callable[[float, str], None]


@dataclass
class CollectOptions:
    days: int = 7
    gdelt: bool = True
    google_en: bool = True
    google_pt: bool = False
    groups: list[str] = field(default_factory=lambda: ["governo", "multilateral", "think_tank", "ong"])
    direct_feeds: bool = True
    reliefweb: bool = True
    tone: bool = True


_GDELT_CIRCUIT_THRESHOLD = 3  # desativa GDELT após este nº de falhas no mesmo job


def collect_news(countries: list[str], topics: list[str], opts: CollectOptions,
                 progress: Progress | None = None) -> dict:
    report = {"novos": 0, "erros": []}
    gdelt_failures = 0
    steps = max(1, len(countries))
    for k, iso in enumerate(countries):
        if progress:
            progress(k / steps, f"A recolher {iso}…")
        batches: list[list[dict]] = []

        def run(label, fn, *a, **kw):
            try:
                batches.append(fn(*a, **kw))
            except Exception as exc:  # noqa: BLE001 — uma fonte em falha não pára a recolha
                report["erros"].append(f"{iso} · {label}: {str(exc)[:140]}")

        if opts.gdelt and gdelt_failures < _GDELT_CIRCUIT_THRESHOLD:
            prev = len(report["erros"])
            run("GDELT", gdelt.fetch_articles, iso, topics, f"{opts.days}d")
            if len(report["erros"]) > prev:
                gdelt_failures += 1
                if gdelt_failures >= _GDELT_CIRCUIT_THRESHOLD:
                    log.warning("GDELT: %d falhas — API indisponível, desativada para o resto do job", gdelt_failures)
        if opts.google_en:
            run("Google News EN", rss.google_news, iso, topics, "en", opts.days)
        if opts.google_pt:
            run("Google News PT", rss.google_news, iso, topics, "pt", opts.days)
        for g in opts.groups:
            run(rss.SOURCE_GROUPS[g]["label"], rss.institutional, iso, g, topics, max(opts.days, 30))
        if opts.reliefweb and reliefweb.enabled():
            run("ReliefWeb", reliefweb.fetch, iso)
        if opts.tone and gdelt_failures < _GDELT_CIRCUIT_THRESHOLD:
            try:
                tl = gdelt.fetch_timeline(iso, topics, "1month", "timelinetone")
                if not tl.empty:
                    tl = tl.dropna()
                    db.save_indicators(pd.DataFrame([{"iso3": iso, "code": "tone",
                                                      "period": pd.Timestamp.now("UTC").strftime("%Y-%m-%d"),
                                                      "value": float(tl["value"].tail(14).mean())}]), "GDELT")
            except Exception as exc:  # noqa: BLE001
                gdelt_failures += 1
                if gdelt_failures >= _GDELT_CIRCUIT_THRESHOLD:
                    log.warning("GDELT: %d falhas — API indisponível, desativada para o resto do job", gdelt_failures)
                report["erros"].append(f"{iso} · tom GDELT: {str(exc)[:140]}")
        for b in batches:
            report["novos"] += db.upsert_articles(b)
    if opts.direct_feeds:
        try:
            report["novos"] += db.upsert_articles(rss.direct_feeds(countries))
        except Exception as exc:  # noqa: BLE001
            report["erros"].append(f"feeds diretos: {exc}")
    if progress:
        progress(1.0, "Recolha concluída")
    return report


def classify_pending(countries: list[str], profile: str, use_ai: bool = True, limit: int = 300) -> int:
    pending = db.articles_df(countries, days=60, only_unlabeled=True, limit=limit)
    if pending.empty:
        return 0
    if use_ai and config.ai_enabled():
        try:
            labels = agent.classify_articles(pending, profile)
        except Exception:  # noqa: BLE001
            labels = []
        done = {lb["id"] for lb in labels}
        rest = pending[~pending["id"].isin(done)]
        labels += agent.keyword_classify(rest) if not rest.empty else []
    else:
        labels = agent.keyword_classify(pending)
    db.update_article_labels(labels)
    return len(labels)


def refresh_indicators(countries: list[str], include_gpr: bool = True) -> list[str]:
    errors: list[str] = []
    df, errs = worldbank.fetch(countries)
    errors += errs
    db.save_indicators(df, "Banco Mundial")
    if include_gpr:
        try:
            g = gpr.fetch()
            # guarda só os últimos 15 anos para os países da watchlist (percentil histórico)
            g = g[g["iso3"].isin(list(countries) + ["WLD"]) & (g["period"] >= "2010-01")]
            db.save_indicators(g, "GPR Caldara-Iacoviello")
        except Exception as exc:  # noqa: BLE001
            errors.append(f"GPR: {exc}")
    try:
        from .sources import fred

        f = fred.fetch()
        db.save_indicators(f[f["period"] >= "2015-01"], "FRED")
    except Exception as exc:  # noqa: BLE001
        errors.append(f"FRED GEPU: {exc}")
    return errors


def refresh_sanctions() -> tuple[int, list[str]]:
    from .sources import sanctions

    df, errs = sanctions.refresh()
    n = db.save_sanctions(df) if not df.empty else 0
    return n, errs


def compute_risk(wl, weights: dict | None = None) -> pd.DataFrame:
    countries = wl.countries
    ind = db.indicators_df(countries)
    wide = worldbank.latest(ind[ind["code"].isin(worldbank.INDICATORS)]) if not ind.empty else pd.DataFrame()
    gpr_pct = gpr.percentile_latest(ind) if not ind.empty else pd.Series(dtype=float)
    tone_df = ind[ind["code"] == "tone"].sort_values("period") if not ind.empty else pd.DataFrame()
    tone = tone_df.groupby("iso3")["value"].last() if not tone_df.empty else pd.Series(dtype=float)
    arts = db.articles_df(countries, days=30)
    events = risk_index.event_intensity(arts)
    exp = db.get_exposures(wl.id)
    exposure = exp.groupby("iso3")["valor"].sum() if not exp.empty else None
    return risk_index.compute(countries, wide, gpr_pct, events, tone, exposure, weights)
