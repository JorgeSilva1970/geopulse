"""Fontes RSS: Google News (por país/tema e filtrada por domínio institucional) + feeds diretos.

O filtro `site:` no Google News permite recolher, sem chaves de API, publicações de:
  • governos e instituições (UE, EUA, Reino Unido, Portugal…)
  • organizações multilaterais (OMC, FMI, Banco Mundial, OCDE, ONU)
  • ONG e think tanks (Crisis Group, Chatham House, Bruegel, PIIE, CEPR/VoxEU, CSIS, ECFR…)
"""
from __future__ import annotations

from datetime import datetime
from time import mktime
from urllib.parse import quote_plus

import feedparser

from ..countries import name
from .http import get
from .topics import keywords_for

# Grupos de fontes institucionais (domínios) — editáveis na página "Radar"
SOURCE_GROUPS: dict[str, dict] = {
    "governo": {
        "label": "Governos e instituições públicas",
        "domains": ["ec.europa.eu", "consilium.europa.eu", "europarl.europa.eu", "state.gov", "ustr.gov",
                    "commerce.gov", "treasury.gov", "whitehouse.gov", "gov.uk", "portugal.gov.pt",
                    "mofcom.gov.cn", "meti.go.jp"],
    },
    "multilateral": {
        "label": "Organizações multilaterais",
        "domains": ["wto.org", "imf.org", "worldbank.org", "oecd.org", "un.org", "unctad.org", "iea.org"],
    },
    "think_tank": {
        "label": "Think tanks e investigação",
        "domains": ["bruegel.org", "piie.com", "chathamhouse.org", "cepr.org", "csis.org", "ecfr.eu",
                    "brookings.edu", "carnegieendowment.org", "iiss.org", "merics.org", "cfr.org"],
    },
    "ong": {
        "label": "ONG e monitorização humanitária / conflito",
        "domains": ["crisisgroup.org", "acleddata.com", "hrw.org", "amnesty.org", "icrc.org",
                    "reliefweb.int", "transparency.org"],
    },
}

# Feeds diretos (gerais) — falhas são ignoradas sem interromper a recolha
DIRECT_FEEDS = {
    "UN News": ("https://news.un.org/feed/subscribe/en/news/all/rss.xml", "multilateral"),
    "WTO News": ("https://www.wto.org/library/rss/latest_news_e.xml", "multilateral"),
}

LOCALES = {"en": ("en-US", "US", "US:en"), "pt": ("pt-PT", "PT", "PT:pt-150")}


def _entry_date(e) -> datetime | None:
    t = e.get("published_parsed") or e.get("updated_parsed")
    return datetime.fromtimestamp(mktime(t)) if t else None


def _parse(url: str, iso3: str | None, source_type: str, language: str, default_source: str = "") -> list[dict]:
    r = get(url)
    r.raise_for_status()
    feed = feedparser.parse(r.content)
    out = []
    for e in feed.entries:
        src, src_url = default_source, ""
        if "source" in e and isinstance(e.source, dict):
            src = e.source.get("title", src)
            src_url = e.source.get("href", "")
        title = e.get("title", "")
        # Google News acrescenta " - Fonte" ao título
        if src and title.endswith(f" - {src}"):
            title = title[: -len(src) - 3]
        out.append({"iso3": iso3, "title": title, "url": e.get("link"), "source": src or default_source,
                    "source_url": src_url or (url if default_source else ""),
                    "source_type": source_type, "language": language, "published": _entry_date(e)})
    return out


def google_news(iso3: str, topics: list[str] | None = None, lang: str = "en", days: int = 7,
                domains: list[str] | None = None, source_type: str = "media", max_items: int = 40) -> list[dict]:
    country = name(iso3, "en" if lang == "en" else "pt")
    kws = keywords_for(topics)[:6]
    q = f'"{country}" (' + " OR ".join(f'"{k}"' for k in kws) + ")"
    if domains:
        q += " (" + " OR ".join(f"site:{d}" for d in domains) + ")"
    q += f" when:{days}d"
    hl, gl, ceid = LOCALES.get(lang, LOCALES["en"])
    url = f"https://news.google.com/rss/search?q={quote_plus(q)}&hl={hl}&gl={gl}&ceid={ceid}"
    return _parse(url, iso3, source_type, lang)[:max_items]


def institutional(iso3: str, group: str, topics: list[str] | None = None, days: int = 30) -> list[dict]:
    g = SOURCE_GROUPS[group]
    return google_news(iso3, topics, "en", days, g["domains"], source_type=group, max_items=25)


def direct_feeds(countries: list[str]) -> list[dict]:
    """Feeds gerais: só guarda itens que mencionam um país da watchlist."""
    names = {iso: (name(iso, "en").lower(), name(iso, "pt").lower()) for iso in countries}
    out = []
    for label, (url, stype) in DIRECT_FEEDS.items():
        try:
            items = _parse(url, None, stype, "en", label)
        except Exception:
            continue
        for it in items:
            t = (it["title"] or "").lower()
            for iso, (en, pt) in names.items():
                if en in t or pt in t:
                    out.append({**it, "iso3": iso})
                    break
    return out
