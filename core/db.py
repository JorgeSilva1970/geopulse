"""Camada de persistência (PostgreSQL no Render; SQLite em desenvolvimento).

Tabelas:
  watchlists       — conjuntos de países pré-selecionados + perfil da empresa
  exposures        — exposição da empresa por país (fornecedores, clientes, ativos…)
  articles         — notícias/comunicados recolhidos (Media, governos, ONG, think tanks)
  indicators       — cache de indicadores (Banco Mundial, GPR…)
  risk_snapshots   — histórico do Índice GeoPulse por país (evolução temporal)
  analyses         — briefings, cenários, dependências e conversas guardadas
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta, timezone
from typing import Any, Iterable

import pandas as pd
from sqlalchemy import (
    JSON, Column, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint,
    create_engine, delete, func, select,
)
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from .config import DATABASE_URL


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Base(DeclarativeBase):
    pass


class Watchlist(Base):
    __tablename__ = "watchlists"
    id = Column(Integer, primary_key=True)
    name = Column(String(120), unique=True, nullable=False)
    countries = Column(JSON, nullable=False, default=list)       # lista ISO3
    sectors = Column(JSON, nullable=False, default=list)
    topics = Column(JSON, nullable=False, default=list)          # temas a vigiar
    company_profile = Column(Text, default="")
    industry = Column(String(60), default="")
    hq = Column(String(3), default="PRT")
    activities = Column(JSON, default=list)
    hs_codes = Column(Text, default="")
    alert_threshold = Column(Integer, default=4)          # severidade mínima para alerta
    created_at = Column(DateTime, default=utcnow)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)


class Exposure(Base):
    __tablename__ = "exposures"
    id = Column(Integer, primary_key=True)
    watchlist_id = Column(Integer, ForeignKey("watchlists.id", ondelete="CASCADE"), index=True)
    iso3 = Column(String(3), index=True)
    kind = Column(String(40))      # fornecedores | clientes | ativos | pessoas | logística
    value = Column(Float, default=0.0)
    note = Column(Text, default="")


class Article(Base):
    __tablename__ = "articles"
    id = Column(String(40), primary_key=True)                 # sha1(url)
    iso3 = Column(String(3), index=True)
    title = Column(Text)
    url = Column(Text)
    source = Column(String(200))
    source_type = Column(String(30), index=True)              # media | governo | ong | think_tank | multilateral
    language = Column(String(10))
    published = Column(DateTime, index=True)
    tone = Column(Float, nullable=True)
    category = Column(String(40), nullable=True, index=True)
    severity = Column(Integer, nullable=True)                 # 1..5
    relevance = Column(Integer, nullable=True)                # 1..5 para a empresa
    summary = Column(Text, nullable=True)
    tier = Column(Integer, nullable=True, index=True)        # credibilidade N1..N4
    collected_at = Column(DateTime, default=utcnow, index=True)


class IndicatorValue(Base):
    __tablename__ = "indicators"
    __table_args__ = (UniqueConstraint("iso3", "code", "period", name="uq_indicator"),)
    id = Column(Integer, primary_key=True)
    iso3 = Column(String(3), index=True)
    code = Column(String(60), index=True)
    period = Column(String(10))
    value = Column(Float)
    source = Column(String(60))
    fetched_at = Column(DateTime, default=utcnow)


class RiskSnapshot(Base):
    __tablename__ = "risk_snapshots"
    id = Column(Integer, primary_key=True)
    watchlist_id = Column(Integer, index=True)
    iso3 = Column(String(3), index=True)
    taken_at = Column(DateTime, default=utcnow, index=True)
    score = Column(Float)
    company_risk = Column(Float, nullable=True)
    components = Column(JSON)


class Analysis(Base):
    __tablename__ = "analyses"
    id = Column(Integer, primary_key=True)
    watchlist_id = Column(Integer, index=True, nullable=True)
    kind = Column(String(40), index=True)       # briefing | cenarios | dependencias | poder | chat | jogo
    title = Column(String(240))
    content = Column(Text)                      # markdown
    payload = Column(JSON, nullable=True)       # dados estruturados
    created_at = Column(DateTime, default=utcnow, index=True)


class SanctionEntry(Base):
    __tablename__ = "sanction_entries"
    id = Column(Integer, primary_key=True)
    lista = Column(String(60), index=True)
    uid = Column(String(80))
    nome = Column(Text)
    norm = Column(Text, index=True)
    tipo = Column(String(60))
    programa = Column(Text)
    pais = Column(String(120))
    obs = Column(Text)
    loaded_at = Column(DateTime, default=utcnow)


class Alert(Base):
    __tablename__ = "alerts"
    id = Column(Integer, primary_key=True)
    watchlist_id = Column(Integer, index=True)
    created_at = Column(DateTime, default=utcnow, index=True)
    level = Column(String(20))                    # CRÍTICO | ELEVADO | MODERADO
    title = Column(String(300))
    body = Column(Text)
    iso3 = Column(String(3), index=True)
    article_ids = Column(JSON, default=list)
    status = Column(String(20), default="novo")   # novo | visto | tratado
    notified = Column(Integer, default=0)


_engine = None
_Session: sessionmaker | None = None


def engine():
    global _engine, _Session
    if _engine is None:
        kwargs: dict[str, Any] = {"pool_pre_ping": True, "future": True}
        if DATABASE_URL.startswith("sqlite"):
            kwargs["connect_args"] = {"check_same_thread": False}
        _engine = create_engine(DATABASE_URL, **kwargs)
        Base.metadata.create_all(_engine)
        _migrate(_engine)
        _Session = sessionmaker(bind=_engine, expire_on_commit=False)
    return _engine


def _migrate(eng) -> None:
    """Acrescenta colunas novas a tabelas existentes (evolução do esquema sem perder dados)."""
    from sqlalchemy import inspect, text

    insp = inspect(eng)
    for table in Base.metadata.sorted_tables:
        if not insp.has_table(table.name):
            continue
        have = {c["name"] for c in insp.get_columns(table.name)}
        for col in table.columns:
            if col.name not in have:
                ddl = col.type.compile(dialect=eng.dialect)
                with eng.begin() as conn:
                    conn.execute(text(f'ALTER TABLE {table.name} ADD COLUMN {col.name} {ddl}'))


def session() -> Session:
    engine()
    assert _Session is not None
    return _Session()


def db_kind() -> str:
    return "PostgreSQL" if DATABASE_URL.startswith("postgresql") else "SQLite (local)"


# ----------------------------------------------------------------------------- watchlists
def list_watchlists() -> list[Watchlist]:
    with session() as s:
        return list(s.scalars(select(Watchlist).order_by(Watchlist.name)))


def get_watchlist(wid: int) -> Watchlist | None:
    with session() as s:
        return s.get(Watchlist, wid)


def save_watchlist(name: str, countries: list[str], sectors: list[str], topics: list[str],
                   company_profile: str, wid: int | None = None, **extra) -> int:
    with session() as s:
        wl = s.get(Watchlist, wid) if wid else None
        if wl is None:
            wl = s.scalar(select(Watchlist).where(Watchlist.name == name)) or Watchlist(name=name)
            s.add(wl)
        wl.name, wl.countries, wl.sectors, wl.topics = name, countries, sectors, topics
        wl.company_profile = company_profile
        for k, v in extra.items():
            if hasattr(Watchlist, k):
                setattr(wl, k, v)
        wl.updated_at = utcnow()
        s.commit()
        return wl.id


def delete_watchlist(wid: int) -> None:
    with session() as s:
        s.execute(delete(Exposure).where(Exposure.watchlist_id == wid))
        s.execute(delete(Watchlist).where(Watchlist.id == wid))
        s.commit()


def ensure_demo_watchlist() -> None:
    """Cria uma watchlist de exemplo na primeira execução."""
    with session() as s:
        if s.scalar(select(func.count(Watchlist.id))):
            return
    save_watchlist(
        "Exemplo — Cadeia de abastecimento industrial (PT)",
        ["CHN", "USA", "DEU", "ESP", "TWN", "NLD", "BRA", "AGO", "IND", "TUR"],
        ["Automóvel / componentes", "Semicondutores", "Matérias-primas críticas"],
        ["sanções", "tarifas", "controlos à exportação", "terras raras", "logística marítima"],
        "PME exportadora portuguesa de componentes metalomecânicos; importa eletrónica da Ásia, "
        "vende sobretudo para a UE e EUA; fornecedor de terras raras indireto via China.",
        industry="metalomecanica", hq="PRT", activities=["compras", "supply_chain", "comercial"],
        hs_codes="8505.11, 8534.00, 8542.31, 7208",
    )


# ----------------------------------------------------------------------------- exposures
def get_exposures(wid: int) -> pd.DataFrame:
    with session() as s:
        rows = s.scalars(select(Exposure).where(Exposure.watchlist_id == wid)).all()
    return pd.DataFrame([{"iso3": r.iso3, "tipo": r.kind, "valor": r.value, "nota": r.note} for r in rows],
                        columns=["iso3", "tipo", "valor", "nota"])


def replace_exposures(wid: int, df: pd.DataFrame) -> None:
    with session() as s:
        s.execute(delete(Exposure).where(Exposure.watchlist_id == wid))
        for _, r in df.dropna(subset=["iso3"]).iterrows():
            s.add(Exposure(watchlist_id=wid, iso3=str(r["iso3"]).upper()[:3], kind=str(r.get("tipo", "")),
                           value=float(r.get("valor") or 0), note=str(r.get("nota") or "")))
        s.commit()


# ----------------------------------------------------------------------------- articles
def article_id(url: str) -> str:
    return hashlib.sha1(url.encode("utf-8", "ignore")).hexdigest()


def upsert_articles(items: Iterable[dict]) -> int:
    """Insere artigos novos (deduplicados por URL). Devolve o nº de novos."""
    new = 0
    with session() as s:
        for it in items:
            if not it.get("url"):
                continue
            aid = article_id(it["url"])
            if s.get(Article, aid):
                continue
            from .credibility import tier as _tier

            t = _tier(it.get("source_url") or it["url"])
            if t == 4 and it.get("source_type") in ("governo", "multilateral"):
                t = 1
            elif t == 4 and it.get("source_type") in ("think_tank", "ong"):
                t = 2
            s.add(Article(id=aid, iso3=it.get("iso3"), title=(it.get("title") or "")[:2000], url=it["url"],
                          source=(it.get("source") or "")[:200], source_type=it.get("source_type", "media"),
                          language=it.get("language"), published=it.get("published"), tone=it.get("tone"), tier=t))
            new += 1
        s.commit()
    return new


def update_article_labels(labels: list[dict]) -> None:
    with session() as s:
        for lb in labels:
            a = s.get(Article, lb.get("id"))
            if not a:
                continue
            a.category = lb.get("category") or a.category
            a.severity = _int(lb.get("severity"), a.severity)
            a.relevance = _int(lb.get("relevance"), a.relevance)
            a.summary = lb.get("summary") or a.summary
        s.commit()


def _int(v, default):
    try:
        return max(1, min(5, int(v)))
    except Exception:
        return default


def articles_df(countries: list[str] | None = None, days: int = 30, source_types: list[str] | None = None,
                only_unlabeled: bool = False, limit: int = 2000) -> pd.DataFrame:
    since = utcnow() - timedelta(days=days)
    q = select(Article).where(Article.collected_at >= since)
    if countries:
        q = q.where(Article.iso3.in_(countries))
    if source_types:
        q = q.where(Article.source_type.in_(source_types))
    if only_unlabeled:
        q = q.where(Article.category.is_(None))
    q = q.order_by(Article.published.desc().nullslast()).limit(limit)
    with session() as s:
        rows = s.scalars(q).all()
    cols = ["id", "iso3", "title", "url", "source", "source_type", "language", "published", "tone",
            "category", "severity", "relevance", "summary", "tier", "collected_at"]
    return pd.DataFrame([{c: getattr(r, c) for c in cols} for r in rows], columns=cols)


def purge_old_articles(days: int = 180) -> int:
    with session() as s:
        res = s.execute(delete(Article).where(Article.collected_at < utcnow() - timedelta(days=days)))
        s.commit()
        return res.rowcount or 0


# ----------------------------------------------------------------------------- indicators
def save_indicators(df: pd.DataFrame, source: str) -> None:
    """df: colunas iso3, code, period, value."""
    if df is None or df.empty:
        return
    with session() as s:
        for _, r in df.iterrows():
            existing = s.scalar(select(IndicatorValue).where(
                IndicatorValue.iso3 == r["iso3"], IndicatorValue.code == r["code"],
                IndicatorValue.period == str(r["period"])))
            if existing:
                existing.value, existing.fetched_at = float(r["value"]), utcnow()
            else:
                s.add(IndicatorValue(iso3=r["iso3"], code=r["code"], period=str(r["period"]),
                                     value=float(r["value"]), source=source))
        s.commit()


def indicators_df(countries: list[str], codes: list[str] | None = None) -> pd.DataFrame:
    q = select(IndicatorValue).where(IndicatorValue.iso3.in_(countries))
    if codes:
        q = q.where(IndicatorValue.code.in_(codes))
    with session() as s:
        rows = s.scalars(q).all()
    return pd.DataFrame([{"iso3": r.iso3, "code": r.code, "period": r.period, "value": r.value,
                          "source": r.source, "fetched_at": r.fetched_at} for r in rows],
                        columns=["iso3", "code", "period", "value", "source", "fetched_at"])


def indicators_age_hours(countries: list[str]) -> float | None:
    with session() as s:
        last = s.scalar(select(func.max(IndicatorValue.fetched_at)).where(IndicatorValue.iso3.in_(countries)))
    return None if last is None else (utcnow() - last).total_seconds() / 3600


# ----------------------------------------------------------------------------- risk snapshots
def save_risk_snapshot(wid: int, df: pd.DataFrame) -> None:
    with session() as s:
        now = utcnow()
        for _, r in df.iterrows():
            comps = {k: (None if pd.isna(v) else float(v)) for k, v in r.items()
                     if k not in ("iso3", "pais", "score", "company_risk") and isinstance(v, (int, float))}
            s.add(RiskSnapshot(watchlist_id=wid, iso3=r["iso3"], taken_at=now, score=float(r["score"]),
                               company_risk=None if pd.isna(r.get("company_risk")) else float(r["company_risk"]),
                               components=comps))
        s.commit()


def risk_history(wid: int) -> pd.DataFrame:
    with session() as s:
        rows = s.scalars(select(RiskSnapshot).where(RiskSnapshot.watchlist_id == wid)
                         .order_by(RiskSnapshot.taken_at)).all()
    return pd.DataFrame([{"iso3": r.iso3, "taken_at": r.taken_at, "score": r.score,
                          "company_risk": r.company_risk} for r in rows],
                        columns=["iso3", "taken_at", "score", "company_risk"])


# ----------------------------------------------------------------------------- analyses
def save_analysis(kind: str, title: str, content: str, payload: Any = None, wid: int | None = None) -> int:
    with session() as s:
        a = Analysis(kind=kind, title=title[:240], content=content,
                     payload=json.loads(json.dumps(payload, default=str)) if payload is not None else None,
                     watchlist_id=wid)
        s.add(a)
        s.commit()
        return a.id


def list_analyses(wid: int | None = None, kind: str | None = None, limit: int = 200) -> list[Analysis]:
    q = select(Analysis)
    if wid:
        q = q.where(Analysis.watchlist_id == wid)
    if kind:
        q = q.where(Analysis.kind == kind)
    with session() as s:
        return list(s.scalars(q.order_by(Analysis.created_at.desc()).limit(limit)))


def delete_analysis(aid: int) -> None:
    with session() as s:
        s.execute(delete(Analysis).where(Analysis.id == aid))
        s.commit()


def latest_country_risk(iso3s: list[str]) -> dict:
    """Último Índice GeoPulse conhecido por país (qualquer watchlist)."""
    out = {}
    with session() as s:
        for iso in iso3s:
            r = s.scalar(select(RiskSnapshot).where(RiskSnapshot.iso3 == iso).order_by(RiskSnapshot.taken_at.desc()).limit(1))
            if r:
                out[iso] = {"score": round(r.score, 1), "data": r.taken_at.strftime("%Y-%m-%d"),
                            "componentes": {k: (round(v, 1) if v is not None else None) for k, v in (r.components or {}).items()}}
    return out


# ----------------------------------------------------------------------------- sanções
_sanctions_cache: pd.DataFrame | None = None


def save_sanctions(df: pd.DataFrame) -> int:
    global _sanctions_cache
    with session() as s:
        s.execute(delete(SanctionEntry))
        s.commit()
    if df.empty:
        return 0
    df = df[["lista", "uid", "nome", "norm", "tipo", "programa", "pais", "obs"]].fillna("").astype(str)
    df = df.assign(loaded_at=utcnow())
    df.to_sql("sanction_entries", engine(), if_exists="append", index=False, chunksize=2000)
    _sanctions_cache = None
    return len(df)


def sanctions_df() -> pd.DataFrame:
    global _sanctions_cache
    if _sanctions_cache is None:
        _sanctions_cache = pd.read_sql("SELECT lista, uid, nome, norm, tipo, programa, pais, obs FROM sanction_entries", engine())
    return _sanctions_cache


def sanctions_meta() -> dict:
    with session() as s:
        rows = s.execute(select(SanctionEntry.lista, func.count(SanctionEntry.id), func.max(SanctionEntry.loaded_at))
                         .group_by(SanctionEntry.lista)).all()
    return {r[0]: {"registos": r[1], "atualizado": r[2].strftime("%Y-%m-%d") if r[2] else ""} for r in rows}


# ----------------------------------------------------------------------------- alertas
def add_alert(wid: int, level: str, title: str, body: str, iso3: str | None, article_ids: list[str]) -> int | None:
    with session() as s:
        # evita duplicar alertas para os mesmos artigos
        for a in s.scalars(select(Alert).where(Alert.watchlist_id == wid, Alert.created_at >= utcnow() - timedelta(days=14))):
            if set(a.article_ids or []) & set(article_ids):
                return None
        a = Alert(watchlist_id=wid, level=level, title=title[:300], body=body, iso3=iso3, article_ids=article_ids)
        s.add(a)
        s.commit()
        return a.id


def list_alerts(wid: int | None = None, status: str | None = None, limit: int = 200) -> list[Alert]:
    q = select(Alert)
    if wid:
        q = q.where(Alert.watchlist_id == wid)
    if status:
        q = q.where(Alert.status == status)
    with session() as s:
        return list(s.scalars(q.order_by(Alert.created_at.desc()).limit(limit)))


def update_alert(aid: int, **fields) -> None:
    with session() as s:
        a = s.get(Alert, aid)
        if a:
            for k, v in fields.items():
                setattr(a, k, v)
            s.commit()


def get_analysis(aid: int) -> Analysis | None:
    with session() as s:
        return s.get(Analysis, aid)
