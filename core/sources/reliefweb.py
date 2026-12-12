"""ReliefWeb (UN OCHA) — relatórios de ONG, agências da ONU e governos sobre crises.

A API v2 exige um `appname` aprovado: https://apidoc.reliefweb.int/parameters#appname
Definir RELIEFWEB_APPNAME no ambiente; sem ele esta fonte é ignorada.
"""
from __future__ import annotations

from datetime import datetime

from ..config import RELIEFWEB_APPNAME
from .http import http

URL = "https://api.reliefweb.int/v2/reports"


def enabled() -> bool:
    return bool(RELIEFWEB_APPNAME)


def fetch(iso3: str, limit: int = 15) -> list[dict]:
    if not enabled():
        return []
    body = {
        "filter": {"field": "country.iso3", "value": iso3.lower()},
        "sort": ["date.created:desc"], "limit": limit,
        "fields": {"include": ["title", "url_alias", "url", "source.name", "date.created"]},
    }
    r = http().post(URL, params={"appname": RELIEFWEB_APPNAME}, json=body, timeout=25)
    r.raise_for_status()
    out = []
    for item in r.json().get("data", []):
        f = item.get("fields", {})
        src = ", ".join(s.get("name", "") for s in f.get("source", [])[:2])
        created = f.get("date", {}).get("created")
        try:
            pub = datetime.fromisoformat(created.replace("Z", "+00:00")).replace(tzinfo=None) if created else None
        except ValueError:
            pub = None
        out.append({"iso3": iso3, "title": f.get("title"), "url": f.get("url_alias") or f.get("url"),
                    "source": src or "ReliefWeb", "source_type": "ong", "language": "en", "published": pub})
    return out
