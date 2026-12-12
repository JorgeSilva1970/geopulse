"""Triagem preliminar de contrapartes em listas de sanções públicas.

Listas descarregadas automaticamente (sem chave):
  • OFAC SDN (EUA) — nomes principais e aliases (sdn.csv + alt.csv) e lista consolidada não-SDN (cons_prim.csv)
  • UK Sanctions List (FCDO) — fonte única do Reino Unido desde 28/01/2026
Opcional (mais cobertura, inclui UE e ONU): API OpenSanctions — definir OPENSANCTIONS_API_KEY.

⚠️ Triagem indicativa por semelhança de nomes. Um "match" exige verificação manual (datas de nascimento,
moradas, identificadores) e não substitui um processo de compliance de sanções.
"""
from __future__ import annotations

import csv
import io
import os
import re
import unicodedata

import pandas as pd

from .http import get, http

OFAC_BASE = "https://sanctionslistservice.ofac.treas.gov/api/PublicationPreview/exports/"
UK_CSV = os.getenv("UK_SANCTIONS_CSV", "https://sanctionslist.fcdo.gov.uk/docs/UK-Sanctions-List.csv")
OPENSANCTIONS_KEY = os.getenv("OPENSANCTIONS_API_KEY", "").strip()

_cache: pd.DataFrame | None = None


def normalize(name: str) -> str:
    s = unicodedata.normalize("NFKD", str(name or "")).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\b(ltd|limited|llc|inc|co|corp|corporation|company|sa|s\.a|lda|gmbh|ag|plc|jsc|ooo|oao|pjsc|bv|nv|srl|spa)\b\.?", " ", s)
    return " ".join(re.sub(r"[^a-z0-9 ]+", " ", s).split())


def _clean(v) -> str:
    v = "" if v is None else str(v).strip()
    return "" if v in ("-0-", "nan", "None") else v


def fetch_ofac() -> pd.DataFrame:
    rows = []
    for fname, lst in (("SDN.CSV", "OFAC SDN"), ("CONS_PRIM.CSV", "OFAC não-SDN")):
        r = get(OFAC_BASE + fname)
        r.raise_for_status()
        for rec in csv.reader(io.StringIO(r.content.decode("latin-1"))):
            if len(rec) < 4 or not rec[0].strip().isdigit():
                continue
            rows.append({"lista": lst, "uid": f"{lst}:{rec[0].strip()}", "nome": _clean(rec[1]), "tipo": _clean(rec[2]),
                         "programa": _clean(rec[3]), "pais": "", "obs": _clean(rec[11]) if len(rec) > 11 else ""})
    try:  # aliases (AKA) do SDN
        r = get(OFAC_BASE + "ALT.CSV")
        r.raise_for_status()
        main = {x["uid"]: x for x in rows}
        for rec in csv.reader(io.StringIO(r.content.decode("latin-1"))):
            if len(rec) >= 4 and rec[0].strip().isdigit():
                base = main.get(f"OFAC SDN:{rec[0].strip()}")
                if base:
                    rows.append({**base, "nome": _clean(rec[3]), "obs": f"alias de {base['nome']}"})
    except Exception:
        pass
    return pd.DataFrame(rows)


def fetch_uk() -> pd.DataFrame:
    r = get(UK_CSV)
    r.raise_for_status()
    text = r.content.decode("utf-8-sig", errors="ignore")
    lines = text.splitlines()
    start = next((i for i, ln in enumerate(lines[:10]) if "Name 6" in ln or "Unique ID" in ln), 0)
    df = pd.read_csv(io.StringIO("\n".join(lines[start:])), dtype=str, on_bad_lines="skip")
    name_cols = [c for c in (f"Name {i}" for i in (1, 2, 3, 4, 5, 6)) if c in df.columns]
    if name_cols:
        names = df[name_cols].fillna("").agg(" ".join, axis=1).str.split().str.join(" ")
    else:
        col = next((c for c in df.columns if "name" in c.lower()), df.columns[0])
        names = df[col].fillna("")
    uid_col = next((c for c in df.columns if c.lower() in ("unique id", "group id", "ofsi group id")), None)
    reg_col = next((c for c in df.columns if "regime" in c.lower()), None)
    type_col = next((c for c in df.columns if c.lower() in ("designation type", "group type", "entity type")), None)
    ctry_col = next((c for c in df.columns if "country" in c.lower()), None)
    out = pd.DataFrame({"lista": "UK Sanctions List", "nome": names,
                        "uid": ("UK:" + df[uid_col].fillna("")) if uid_col else "UK",
                        "tipo": df[type_col].fillna("") if type_col else "",
                        "programa": df[reg_col].fillna("") if reg_col else "",
                        "pais": df[ctry_col].fillna("") if ctry_col else "", "obs": ""})
    return out[out["nome"].str.len() > 2]


def refresh() -> tuple[pd.DataFrame, list[str]]:
    """Descarrega todas as listas; devolve (df, erros)."""
    frames, errors = [], []
    for label, fn in (("OFAC", fetch_ofac), ("UK", fetch_uk)):
        try:
            frames.append(fn())
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{label}: {exc}")
    df = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(
        columns=["lista", "uid", "nome", "tipo", "programa", "pais", "obs"])
    df["norm"] = df["nome"].map(normalize)
    return df.drop_duplicates(subset=["lista", "norm"]), errors


def set_cache(df: pd.DataFrame) -> None:
    global _cache
    _cache = df


def screen(names: list[str], entries: pd.DataFrame | None = None, threshold: int = 88, limit: int = 5) -> pd.DataFrame:
    """Compara nomes com as listas (rapidfuzz). Devolve possíveis correspondências ordenadas por score."""
    from rapidfuzz import fuzz, process

    df = entries if entries is not None else _cache
    cols = ["consulta", "score", "nome_lista", "lista", "programa", "tipo", "pais", "obs"]
    if df is None or df.empty:
        return pd.DataFrame(columns=cols)
    choices = df["norm"].tolist()
    rows = []
    for q in [n for n in names if n and str(n).strip()]:
        nq = normalize(q)
        if len(nq) < 3:
            continue
        for _, score, idx in process.extract(nq, choices, scorer=fuzz.token_sort_ratio, limit=limit, score_cutoff=threshold):
            e = df.iloc[idx]
            rows.append({"consulta": q, "score": round(score, 1), "nome_lista": e["nome"], "lista": e["lista"],
                         "programa": e["programa"], "tipo": e["tipo"], "pais": e["pais"], "obs": e["obs"]})
    return pd.DataFrame(rows, columns=cols).sort_values("score", ascending=False)


def opensanctions_match(names: list[str], threshold: float = 0.7) -> pd.DataFrame:
    """API OpenSanctions (/match/default) — cobre UE, ONU, OFAC, UK e dezenas de outras listas e PEP."""
    cols = ["consulta", "score", "nome_lista", "lista", "programa", "tipo", "pais", "obs"]
    if not OPENSANCTIONS_KEY or not names:
        return pd.DataFrame(columns=cols)
    queries = {f"q{i}": {"schema": "LegalEntity", "properties": {"name": [n]}} for i, n in enumerate(names) if n}
    r = http().post("https://api.opensanctions.org/match/default", json={"queries": queries},
                    headers={"Authorization": f"ApiKey {OPENSANCTIONS_KEY}"}, timeout=30)
    r.raise_for_status()
    rows = []
    for key, resp in r.json().get("responses", {}).items():
        q = queries[key]["properties"]["name"][0]
        for res in resp.get("results", []):
            if res.get("score", 0) >= threshold:
                p = res.get("properties", {})
                rows.append({"consulta": q, "score": round(100 * res.get("score", 0), 1), "nome_lista": res.get("caption"),
                             "lista": "OpenSanctions: " + ", ".join(res.get("datasets", [])[:4]),
                             "programa": ", ".join(p.get("program", [])[:2]) if isinstance(p.get("program"), list) else "",
                             "tipo": res.get("schema", ""), "pais": ", ".join(p.get("country", [])[:3]),
                             "obs": ", ".join(p.get("topics", [])[:4])})
    return pd.DataFrame(rows, columns=cols)
