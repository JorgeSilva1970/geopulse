"""Países (ISO3), nomes em português e grupos geoeconómicos pré-definidos."""
from __future__ import annotations

from functools import lru_cache

import pycountry

try:
    from babel import Locale

    _PT = Locale("pt", "PT").territories
except Exception:  # pragma: no cover
    _PT = {}

# Territórios que o pycountry não trata como país mas interessam
_EXTRA = {"XKX": ("XK", "Kosovo", "Kosovo")}


@lru_cache(maxsize=1)
def all_countries() -> dict[str, dict]:
    out: dict[str, dict] = {}
    for c in pycountry.countries:
        a2, a3 = c.alpha_2, c.alpha_3
        out[a3] = {"iso3": a3, "iso2": a2, "en": getattr(c, "common_name", None) or c.name,
                   "pt": _PT.get(a2, getattr(c, "common_name", None) or c.name)}
    for a3, (a2, en, pt) in _EXTRA.items():
        out[a3] = {"iso3": a3, "iso2": a2, "en": en, "pt": pt}
    # nomes curtos mais usados nos media
    fixes = {"USA": ("United States", "Estados Unidos"), "GBR": ("United Kingdom", "Reino Unido"),
             "RUS": ("Russia", "Rússia"), "IRN": ("Iran", "Irão"), "KOR": ("South Korea", "Coreia do Sul"),
             "PRK": ("North Korea", "Coreia do Norte"), "TWN": ("Taiwan", "Taiwan"),
             "VNM": ("Vietnam", "Vietname"), "SYR": ("Syria", "Síria"), "VEN": ("Venezuela", "Venezuela"),
             "BOL": ("Bolivia", "Bolívia"), "TZA": ("Tanzania", "Tanzânia"), "COD": ("DR Congo", "RD Congo"),
             "MDA": ("Moldova", "Moldávia"), "LAO": ("Laos", "Laos"), "PSE": ("Palestine", "Palestina")}
    for a3, (en, pt) in fixes.items():
        if a3 in out:
            out[a3]["en"], out[a3]["pt"] = en, pt
    return out


def name(iso3: str, lang: str = "pt") -> str:
    c = all_countries().get((iso3 or "").upper())
    return c[lang] if c else iso3


def iso2(iso3: str) -> str:
    c = all_countries().get((iso3 or "").upper())
    return c["iso2"] if c else ""


def options() -> list[str]:
    """ISO3 ordenados pelo nome em português."""
    return sorted(all_countries(), key=lambda k: all_countries()[k]["pt"])


def label(iso3: str) -> str:
    return f"{name(iso3)} ({iso3})"


def to_iso3(value: str) -> str | None:
    """Converte ISO2/ISO3/nome (PT ou EN) para ISO3."""
    if not value:
        return None
    v = str(value).strip()
    allc = all_countries()
    if v.upper() in allc:
        return v.upper()
    for a3, c in allc.items():
        if v.upper() == c["iso2"] or v.lower() in (c["pt"].lower(), c["en"].lower()):
            return a3
    try:
        return pycountry.countries.search_fuzzy(v)[0].alpha_3
    except Exception:
        return None


EU27 = ["AUT", "BEL", "BGR", "HRV", "CYP", "CZE", "DNK", "EST", "FIN", "FRA", "DEU", "GRC", "HUN", "IRL",
        "ITA", "LVA", "LTU", "LUX", "MLT", "NLD", "POL", "PRT", "ROU", "SVK", "SVN", "ESP", "SWE"]

GROUPS: dict[str, list[str]] = {
    "União Europeia (UE27)": EU27,
    "G7": ["USA", "JPN", "DEU", "GBR", "FRA", "ITA", "CAN"],
    "BRICS+": ["BRA", "RUS", "IND", "CHN", "ZAF", "EGY", "ETH", "IRN", "ARE", "IDN"],
    "CPLP / PALOP": ["PRT", "BRA", "AGO", "MOZ", "CPV", "GNB", "STP", "TLS", "GNQ"],
    "Mercosul": ["ARG", "BRA", "PRY", "URY", "BOL"],
    "ASEAN": ["BRN", "KHM", "IDN", "LAO", "MYS", "MMR", "PHL", "SGP", "THA", "VNM"],
    "CPTPP": ["AUS", "BRN", "CAN", "CHL", "JPN", "MYS", "MEX", "NZL", "PER", "SGP", "VNM", "GBR"],
    "Golfo / Médio Oriente": ["SAU", "ARE", "QAT", "KWT", "OMN", "BHR", "IRN", "ISR", "IRQ", "TUR"],
    # Clayton, Maggiori & Schreger (2026) — coligações usadas no webinar de H. Sander (slide 52)
    "Coligação americana (CMS)": ["USA", "CAN", "AUS", "NZL", "JPN", "SWE", "NOR", "GBR", "DNK", "CHE", "TWN",
                                  "KOR", "BGR", "HRV", "CZE", "AUT", "BEL", "CYP", "EST", "FIN", "FRA", "DEU",
                                  "GRC", "IRL", "ITA", "LVA", "LTU", "LUX", "MLT", "NLD", "PRT", "SVK", "SVN",
                                  "ESP"],
    "Coligação chinesa (CMS)": ["CHN", "RUS", "BLR", "SYR", "IRN"],
    "Potências médias (stag hunt)": ["CAN", "JPN", "KOR", "IND", "BRA", "AUS", "MEX", "IDN", "TUR", "ZAF"],
    "Pontos de estrangulamento (chokepoints)": ["CHN", "TWN", "NLD", "KOR", "COD", "CHL", "IRN", "EGY", "PAN",
                                                 "SGP", "YEM", "TUR", "UKR", "RUS", "AUS"],
}

SECTORS = [
    "Automóvel / componentes", "Semicondutores", "Eletrónica", "Matérias-primas críticas", "Energia",
    "Petróleo e gás", "Agroalimentar", "Farmacêutico / saúde", "Têxtil e vestuário", "Metalomecânica",
    "Químico", "Logística e transporte marítimo", "Serviços financeiros / pagamentos", "Seguros",
    "Tecnologia / software / IA", "Defesa", "Turismo", "Construção / infraestruturas", "Retalho",
    "Telecomunicações",
]

TOPICS = [
    "sanções", "tarifas", "controlos à exportação", "terras raras", "minerais críticos", "semicondutores",
    "logística marítima", "estreito de Ormuz", "canal de Suez / Mar Vermelho", "eleições", "conflito armado",
    "regulação digital", "moeda / pagamentos", "energia", "investimento direto estrangeiro", "acordos comerciais",
    "protestos / instabilidade", "ciberataques", "clima / eventos extremos",
]
