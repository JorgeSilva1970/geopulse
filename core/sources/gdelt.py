"""GDELT DOC 2.0 API — media globais (65+ línguas), sem chave.

Documentação: https://blog.gdeltproject.org/gdelt-doc-2-0-api-debuts/
Limite: ~1 pedido / 5 s (gerido em http.py).
"""
from __future__ import annotations

from datetime import datetime

import pandas as pd

from ..countries import name
from .http import get
from .topics import keywords_for

BASE = "https://api.gdeltproject.org/api/v2/doc/doc"


def _query(iso3: str, topics: list[str] | None) -> str:
    country = name(iso3, "en")
    kws = [k for k in keywords_for(topics) if len(k) >= 3][:8]
    ors = " OR ".join(f'"{k}"' if " " in k else k for k in kws)
    return f'"{country}" ({ors})' if len(kws) > 1 else f'"{country}" {ors}'


def _parse_date(s: str | None) -> datetime | None:
    if not s:
        return None
    try:
        return datetime.strptime(s, "%Y%m%dT%H%M%SZ")
    except ValueError:
        return None


def fetch_articles(iso3: str, topics: list[str] | None = None, timespan: str = "7d",
                   max_records: int = 50) -> list[dict]:
    params = {"query": _query(iso3, topics), "mode": "artlist", "format": "json",
              "maxrecords": max_records, "timespan": timespan, "sort": "datedesc"}
    r = get(BASE, params=params, max_retries=1)
    r.raise_for_status()
    try:
        data = r.json()
    except ValueError:  # GDELT devolve texto quando a query é inválida
        return []
    out = []
    for a in data.get("articles", []):
        out.append({"iso3": iso3, "title": a.get("title"), "url": a.get("url"), "source": a.get("domain"),
                    "source_type": "media", "language": a.get("language"),
                    "published": _parse_date(a.get("seendate"))})
    return out


def fetch_timeline(iso3: str, topics: list[str] | None = None, timespan: str = "3months",
                   mode: str = "timelinetone") -> pd.DataFrame:
    """mode: timelinetone (tom médio) | timelinevolraw (nº artigos)."""
    params = {"query": _query(iso3, topics), "mode": mode, "format": "json", "timespan": timespan}
    r = get(BASE, params=params, max_retries=1)
    r.raise_for_status()
    try:
        data = r.json()
    except ValueError:
        return pd.DataFrame(columns=["date", "value", "iso3"])
    rows = []
    for series in data.get("timeline", [])[:1]:
        for p in series.get("data", []):
            rows.append({"date": _parse_date(p.get("date")), "value": p.get("value"), "iso3": iso3})
    return pd.DataFrame(rows, columns=["date", "value", "iso3"])
