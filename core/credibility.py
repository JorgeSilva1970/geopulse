"""Motor de credibilidade de fontes (Source Credibility Engine).

Nível 1 — Oficial / regulatório: governos, jornais oficiais, UE, bancos centrais, OMC, FMI, BM, OCDE, ONU, OFAC/BIS.
Nível 2 — Institucional / académico: think tanks, universidades, bases de dados económicas (CEPII, GTA, FRED…).
Nível 3 — Media de referência e especializada: FT, Reuters, Bloomberg, Politico, Lusa, imprensa setorial.
Nível 4 — Outras / não verificadas: blogues, agregadores, redes sociais, fontes desconhecidas.

A classificação é feita no servidor pelo domínio — não se confia na classificação devolvida pelo modelo.
"""
from __future__ import annotations

import re
from urllib.parse import urlparse

TIER_LABELS = {1: "N1 · Oficial/regulatório", 2: "N2 · Institucional/académico", 3: "N3 · Media de referência",
               4: "N4 · Outra/não verificada"}

TIER1 = [
    "europa.eu", "ecb.europa.eu", "eur-lex.europa.eu", "consilium.europa.eu", "europarl.europa.eu", "wto.org", "imf.org",
    "worldbank.org", "oecd.org", "un.org", "unctad.org", "unctad.org", "bis.org", "iea.org", "ilo.org", "who.int",
    "treasury.gov", "treas.gov", "state.gov", "commerce.gov", "bis.doc.gov", "ustr.gov", "whitehouse.gov", "federalregister.gov",
    "cbp.gov", "federalreserve.gov", "stlouisfed.org", "gov.uk", "bankofengland.co.uk", "fcdo.gov.uk", "gov.pt", "dre.pt",
    "diariodarepublica.pt", "bportugal.pt", "aicep.pt", "portaldasfinancas.gov.pt", "ine.pt", "mofcom.gov.cn", "pbc.gov.cn",
    "gov.cn", "meti.go.jp", "boj.or.jp", "canada.ca", "gc.ca", "gov.br", "bcb.gov.br", "gob.mx", "gov.in", "rbi.org.in",
    "bundesregierung.de", "bundesbank.de", "economie.gouv.fr", "banque-france.fr", "lamoncloa.gob.es", "bde.es",
    "sanctionsmap.eu", "nato.int", "iaea.org", "imo.org", "wcoomd.org",
]
TIER2 = [
    "ife.eco", "cepii.fr", "globaltradealert.org", "bruegel.org", "piie.com", "chathamhouse.org", "cepr.org", "csis.org",
    "ecfr.eu", "brookings.edu", "carnegieendowment.org", "iiss.org", "merics.org", "cfr.org", "crisisgroup.org",
    "acleddata.com", "matteoiacoviello.com", "policyuncertainty.com", "nber.org", "ssrn.com", "rand.org", "sipri.org",
    "kielinstitut.de", "ifw-kiel.de", "ifo.de", "wiiw.ac.at", "rhg.com", "atlanticcouncil.org", "gmfus.org", "ispionline.it",
    "iris-france.org", "ifri.org", "egmontinstitute.be", "opensanctions.org", "ucdp.uu.se", "gdeltproject.org",
    "ft-ipp", "maastrichtuniversity.nl", "carloalberto.org", "dannyquah.com", "routledge.com", "wits.worldbank.org",
    "comtradeplus.un.org", "trademap.org", "ihs.com", "spglobal.com", "oxfordeconomics.com", "eiu.com", "moodys.com",
    "fitchratings.com", "coface.com", "allianz-trade.com", "credendo.com",
]
TIER3 = [
    "ft.com", "reuters.com", "bloomberg.com", "politico.eu", "politico.com", "economist.com", "wsj.com", "nytimes.com",
    "washingtonpost.com", "theguardian.com", "bbc.com", "bbc.co.uk", "apnews.com", "afp.com", "lusa.pt", "publico.pt",
    "expresso.pt", "jornaldenegocios.pt", "eco.sapo.pt", "observador.pt", "rtp.pt", "dn.pt", "jornaleconomico.pt",
    "nikkei.com", "asia.nikkei.com", "scmp.com", "dw.com", "france24.com", "lemonde.fr", "handelsblatt.com", "faz.net",
    "elpais.com", "expansion.com", "lesechos.fr", "aljazeera.com", "cnbc.com", "axios.com", "foreignaffairs.com",
    "foreignpolicy.com", "lloydslist.com", "splash247.com", "joc.com", "freightwaves.com", "theloadstar.com",
    "argusmedia.com", "fastmarkets.com", "platts", "mining.com", "eetimes.com", "semianalysis.com", "caixinglobal.com",
    "valor.globo.com", "folha.uol.com.br", "infobae.com", "thehindu.com", "economictimes.indiatimes.com",
]


def domain(url: str) -> str:
    try:
        host = urlparse(url).netloc.lower()
    except Exception:
        return ""
    return host[4:] if host.startswith("www.") else host


def _match(host: str, items: list[str]) -> bool:
    return any(host == d or host.endswith("." + d) or (d in host and "." not in d) for d in items)


def tier(url_or_domain: str) -> int:
    host = domain(url_or_domain) if "://" in (url_or_domain or "") else (url_or_domain or "").lower()
    if not host:
        return 4
    if _match(host, TIER1) or re.search(r"\.(gov|gob|gouv|gv|mil)(\.[a-z]{2})?$", host) or host.endswith(".int"):
        return 1
    if _match(host, TIER2) or re.search(r"\.(edu|ac\.[a-z]{2})$", host):
        return 2
    if _match(host, TIER3):
        return 3
    return 4


def tier_label(t: int) -> str:
    return TIER_LABELS.get(int(t or 4), TIER_LABELS[4])


def source_type_from_tier(t: int) -> str:
    return {1: "governo", 2: "think_tank", 3: "media", 4: "outra"}.get(int(t or 4), "outra")
