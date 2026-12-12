"""Ingestão multimodal de ficheiros da empresa e pré-análise determinística.

Suporta: CSV, XLSX/XLS, JSON, XML, TXT/MD, PDF (texto; se digitalizado, é enviado ao Claude como documento),
DOCX e imagens (JPG/PNG/WEBP — ex.: fotografia de fatura ou guia aduaneira, lida pelo Claude com visão).

Pré-análise (sem IA): códigos HS/TARIC, países, moedas, Incoterms, cláusulas sensíveis e, em tabelas,
concentração por fornecedor/país (HHI, quota > 50% = gatilho DiversifyEU).
"""
from __future__ import annotations

import base64
import io
import json
import re
from dataclasses import dataclass, field

import pandas as pd

from ..analytics.dependencies import hhi
from ..countries import EU27, all_countries, to_iso3

INCOTERMS = ["EXW", "FCA", "FAS", "FOB", "CFR", "CIF", "CPT", "CIP", "DAP", "DPU", "DDP"]
CURRENCIES = ["USD", "EUR", "CNY", "RMB", "GBP", "JPY", "CHF", "INR", "BRL", "MXN", "KRW", "TWD", "RUB", "AED", "SAR", "TRY"]
CLAUSES = {
    "força maior": r"for[çc]a maior|force majeure",
    "sanções": r"san[çc][õo]es|sanction",
    "controlo de exportação / duplo uso": r"dual[- ]use|duplo uso|export control|controlo de exporta|2021/821|EAR\b|ITAR",
    "FDPR (EUA)": r"FDPR|foreign direct product",
    "jurisdição / arbitragem": r"jurisdi[çc][ãa]o|jurisdiction|arbitra",
    "lei aplicável": r"lei aplic[áa]vel|governing law",
    "pagamento em USD / banco correspondente": r"USD|d[óo]lar|correspondent bank|banco correspondente|nova iorque|new york",
    "hardship / revisão de preço": r"hardship|revis[ãa]o de pre[çc]o|price adjustment|escalation",
    "rescisão / resolução": r"rescis[ãa]o|resolu[çc][ãa]o|termination",
    "origem / regras de origem": r"regras? de origem|rules? of origin|certificado de origem|country of origin",
}
COUNTRY_ALIASES = {"EUA": "USA", "E.U.A.": "USA", "US": "USA", "U.S.": "USA", "UK": "GBR", "Reino Unido": "GBR",
                   "Vietname": "VNM", "Vietnam": "VNM", "Coreia do Sul": "KOR", "South Korea": "KOR", "Rússia": "RUS",
                   "Irão": "IRN", "Taiwan": "TWN", "China": "CHN", "Holanda": "NLD", "Países Baixos": "NLD"}
SKIP_SHORT = {"Chad", "Niger", "Oman", "Mali", "Peru", "Jordan", "Georgia", "Guinea", "Turkey", "Togo", "Cuba"}

COL_HINTS = {
    "produto": ["produto", "product", "item", "componente", "component", "material", "artigo", "descricao", "descrição", "sku", "part"],
    "pais": ["pais", "país", "country", "origem", "origin", "destino", "destination", "coo"],
    "fornecedor": ["fornecedor", "supplier", "vendor", "cliente", "customer", "contraparte", "counterparty"],
    "valor": ["valor", "value", "amount", "montante", "custo", "cost", "spend", "total", "eur", "usd"],
    "quota": ["quota", "share", "%", "percent", "peso"],
    "hs": ["hs", "taric", "ncm", "pautal", "tariff code", "codigo", "código"],
}


@dataclass
class ParsedDoc:
    filename: str
    kind: str
    text: str = ""
    tables: list[pd.DataFrame] = field(default_factory=list)
    attachments: list[dict] = field(default_factory=list)   # blocos multimodais para o Claude
    facts: dict = field(default_factory=dict)
    supply: pd.DataFrame | None = None
    warnings: list[str] = field(default_factory=list)


def _country_patterns():
    pats = {}
    for a3, c in all_countries().items():
        for nm in {c["pt"], c["en"]}:
            if nm and len(nm) > 3 and nm not in SKIP_SHORT:
                pats[nm] = a3
    pats.update(COUNTRY_ALIASES)
    return pats


_CPATS = None


def extract_facts(text: str) -> dict:
    global _CPATS
    if _CPATS is None:
        _CPATS = _country_patterns()
    t = text or ""
    countries = {}
    for nm, a3 in _CPATS.items():
        n = len(re.findall(rf"(?<![\w]){re.escape(nm)}(?![\w])", t))
        if n:
            countries[a3] = countries.get(a3, 0) + n
    hs = sorted(set(re.findall(r"\b\d{4}\.\d{2}(?:\.\d{2,4})?\b", t)))
    return {
        "paises": dict(sorted(countries.items(), key=lambda x: -x[1])),
        "codigos_hs": hs[:60],
        "moedas": [c for c in CURRENCIES if re.search(rf"\b{c}\b", t)],
        "incoterms": [i for i in INCOTERMS if re.search(rf"\b{i}\b", t)],
        "clausulas": [k for k, p in CLAUSES.items() if re.search(p, t, re.I)],
        "percentagens": re.findall(r"\b\d{1,3}(?:[.,]\d+)?\s?%", t)[:40],
    }


def _find_col(df: pd.DataFrame, key: str) -> str | None:
    cols = {c: str(c).strip().lower() for c in df.columns}
    for c, lc in cols.items():
        if any(h == lc or h in lc for h in COL_HINTS[key]):
            return c
    return None


def supply_table(df: pd.DataFrame) -> pd.DataFrame | None:
    """Tenta normalizar uma tabela (BOM, lista de fornecedores/faturas) → produto, pais, fornecedor, valor."""
    pc = _find_col(df, "pais")
    vc = _find_col(df, "valor") or _find_col(df, "quota")
    if not pc or not vc:
        return None
    out = pd.DataFrame({
        "produto": df[_find_col(df, "produto")].astype(str) if _find_col(df, "produto") else "Total",
        "pais": df[pc].map(lambda v: to_iso3(str(v)) or str(v)),
        "fornecedor": df[_find_col(df, "fornecedor")].astype(str) if _find_col(df, "fornecedor") else "",
        "valor": pd.to_numeric(df[vc].astype(str).str.replace(r"[^\d,.\-]", "", regex=True).str.replace(",", ".", regex=False),
                               errors="coerce"),
    })
    if _find_col(df, "hs"):
        out["hs"] = df[_find_col(df, "hs")].astype(str)
    out = out.dropna(subset=["valor"])
    return out if not out.empty else None


def concentration(supply: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for prod, g in supply.groupby("produto"):
        byc = g.groupby("pais")["valor"].sum()
        tot = byc.sum()
        if tot <= 0:
            continue
        top = byc.idxmax()
        rows.append({"produto": prod, "valor": tot, "pais_principal": top, "quota_principal": byc.max() / tot,
                     "hhi_paises": hhi(byc.values),
                     "hhi_fornecedores": hhi(g.groupby("fornecedor")["valor"].sum().values) if g["fornecedor"].str.len().sum() else None,
                     "fonte_extra_ue": top not in EU27,
                     "diversifyeu_50": bool(byc.max() / tot > 0.5 and top not in EU27), "c1_hhi_04": bool(hhi(byc.values) > 0.4)})
    return pd.DataFrame(rows).sort_values("quota_principal", ascending=False) if rows else pd.DataFrame()


def parse(data: bytes, filename: str) -> ParsedDoc:
    ext = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""
    doc = ParsedDoc(filename, ext)
    try:
        if ext in ("csv", "tsv"):
            df = pd.read_csv(io.BytesIO(data), sep=None, engine="python")
            doc.tables, doc.text = [df], df.head(300).to_csv(index=False)
        elif ext in ("xlsx", "xlsm", "xls"):
            sheets = pd.read_excel(io.BytesIO(data), sheet_name=None)
            doc.tables = [d for d in sheets.values() if not d.empty]
            doc.text = "\n\n".join(f"## Folha {n}\n{d.head(200).to_csv(index=False)}" for n, d in sheets.items())
        elif ext == "json":
            obj = json.loads(data.decode("utf-8", "ignore"))
            doc.text = json.dumps(obj, ensure_ascii=False, indent=1)[:40000]
            try:
                doc.tables = [pd.json_normalize(obj if isinstance(obj, list) else obj.get(next(iter(obj)), obj))]
            except Exception:
                pass
        elif ext == "pdf":
            from pypdf import PdfReader

            reader = PdfReader(io.BytesIO(data))
            doc.text = "\n".join((p.extract_text() or "") for p in reader.pages[:60])
            if len(doc.text.strip()) < 200 and len(data) < 30_000_000:
                doc.attachments.append({"type": "document", "source": {"type": "base64", "media_type": "application/pdf",
                                                                       "data": base64.b64encode(data).decode()}})
                doc.warnings.append("PDF sem texto extraível (digitalizado) — enviado ao Claude para leitura visual.")
        elif ext == "docx":
            import docx

            d = docx.Document(io.BytesIO(data))
            parts = [p.text for p in d.paragraphs]
            for t in d.tables:
                rows = [[c.text for c in r.cells] for r in t.rows]
                if len(rows) > 1:
                    doc.tables.append(pd.DataFrame(rows[1:], columns=rows[0]))
                parts += [" | ".join(r) for r in rows]
            doc.text = "\n".join(parts)
        elif ext in ("png", "jpg", "jpeg", "webp", "gif"):
            mt = {"jpg": "image/jpeg", "jpeg": "image/jpeg"}.get(ext, f"image/{ext}")
            doc.attachments.append({"type": "image", "source": {"type": "base64", "media_type": mt,
                                                                "data": base64.b64encode(data).decode()}})
            doc.warnings.append("Imagem — conteúdo lido pelo Claude (visão).")
        else:  # txt, md, xml, log…
            doc.text = data.decode("utf-8", "ignore")
    except Exception as exc:  # noqa: BLE001
        doc.warnings.append(f"Erro ao processar: {exc}")
        doc.text = doc.text or data[:40000].decode("utf-8", "ignore")

    doc.facts = extract_facts(doc.text)
    for t in doc.tables:
        st = supply_table(t)
        if st is not None:
            doc.supply = st if doc.supply is None else pd.concat([doc.supply, st], ignore_index=True)
    return doc


def summary_for_ai(doc: ParsedDoc, max_chars: int = 30000) -> str:
    f = doc.facts
    lines = [f"FICHEIRO: {doc.filename} ({doc.kind})",
             "PRÉ-ANÁLISE AUTOMÁTICA:",
             f"- Países mencionados (ocorrências): {f.get('paises')}",
             f"- Códigos HS/TARIC: {', '.join(f.get('codigos_hs', [])) or '—'}",
             f"- Moedas: {', '.join(f.get('moedas', [])) or '—'} · Incoterms: {', '.join(f.get('incoterms', [])) or '—'}",
             f"- Cláusulas sensíveis detetadas: {', '.join(f.get('clausulas', [])) or '—'}"]
    if doc.supply is not None:
        conc = concentration(doc.supply)
        if not conc.empty:
            lines.append("- Concentração calculada (quota do país principal, HHI; >50% = gatilho DiversifyEU):\n" +
                         conc.to_markdown(index=False, floatfmt=".2f"))
    if doc.warnings:
        lines.append("- Avisos: " + "; ".join(doc.warnings))
    lines.append("\nCONTEÚDO:\n" + (doc.text[:max_chars] if doc.text else "(ver anexo multimodal)"))
    return "\n".join(lines)
