"""GeoPulse REST API (FastAPI) — núcleo partilhado pela app web e por apps móveis (Kotlin/Android, iOS).

Executar:  uvicorn api.main:app --reload
Documentação interativa: /docs (Swagger) · especificação: /openapi.json (gera o cliente Kotlin com openapi-generator).
Autenticação: cabeçalho  Authorization: Bearer <GEOPULSE_API_TOKEN>
"""
from __future__ import annotations

import hmac
import os
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from pydantic import BaseModel, Field

from core import alerts, collector, config, db
from core.analytics.dependencies import chokepoint_cost_increase
from core.countries import GROUPS, name, options
from core.directory import DIRECTORY
from core.engine import decision, doc_parser, report_render, stress
from core.industries import ACTIVITIES, INDUSTRIES, OPERATION_TYPES, RISK_DIMENSIONS, URGENCY
from core.pdf_report import build as build_pdf
from core.sources import sanctions

API_TOKEN = os.getenv("GEOPULSE_API_TOKEN", "").strip()
MAX_UPLOAD = int(os.getenv("MAX_UPLOAD_MB", "25")) * 1024 * 1024

@asynccontextmanager
async def lifespan(_app):
    db.engine()
    db.ensure_demo_watchlist()
    yield


app = FastAPI(title="GeoPulse API", version=config.APP_VERSION, lifespan=lifespan,
              description="Inteligência geoeconómica e apoio à decisão para todas as indústrias e áreas de gestão.")
app.add_middleware(CORSMiddleware, allow_origins=os.getenv("CORS_ORIGINS", "*").split(","), allow_methods=["*"],
                   allow_headers=["*"])


def auth(authorization: str = Header(default="")):
    if not API_TOKEN:
        raise HTTPException(503, "Defina GEOPULSE_API_TOKEN no servidor para ativar a API.")
    token = authorization.removeprefix("Bearer ").strip()
    if not hmac.compare_digest(token, API_TOKEN):
        raise HTTPException(401, "Token inválido.")


# ----------------------------------------------------------------------------- modelos
class DecisionIn(BaseModel):
    descricao: str = Field(..., description="Decisão a avaliar (produto, rota, contraparte, quotas…)")
    industria: str = ""
    atividades: list[str] = []
    operacao: str = "outra"
    sede: str = "PRT"
    contrapartes: list[str] = Field(default_factory=list, description="ISO3")
    nomes_contrapartes: list[str] = []
    urgencia: str = "tatica"
    valor_eur: Optional[float] = None
    omega: Optional[float] = Field(None, ge=0, le=1)
    sigma: Optional[float] = Field(None, gt=1)
    codigos_hs: str = ""
    pesquisa_web: bool = True
    watchlist_id: Optional[int] = None


class StressIn(BaseModel):
    receita: float = 10_000_000
    margem_ebit: float = 0.10
    materiais_pct: float = 0.45
    margem_contribuicao: float = 0.35
    quota_input_pais: float = 0.60
    quota_vendas_pais: float = 0.20
    repasse_import: float = 0.30
    repasse_export: float = 0.50
    elasticidade_procura: float = 1.5
    sigma: float = 2.0
    custo_capital: float = 0.08


class ScreenIn(BaseModel):
    nomes: list[str]
    limiar: int = 88


def _save(rep: dict, wid: int | None) -> int:
    return db.save_analysis("decisao", f"{rep['id']} · {rep['nivel_alerta']} · {rep['pedido']['descricao'][:120]}",
                            report_render.to_markdown(rep), rep, wid)


# ----------------------------------------------------------------------------- endpoints
@app.get("/health")
def health():
    return {"status": "online", "versao": config.APP_VERSION, "ia": config.ai_enabled(), "bd": db.db_kind()}


@app.get("/api/v1/meta", dependencies=[Depends(auth)])
def meta():
    return {"industrias": {k: v["label"] for k, v in INDUSTRIES.items()},
            "atividades": {k: v["label"] for k, v in ACTIVITIES.items()},
            "operacoes": {k: v["label"] for k, v in OPERATION_TYPES.items()},
            "urgencias": URGENCY, "dimensoes_risco": {k: v["label"] for k, v in RISK_DIMENSIONS.items()},
            "grupos_paises": GROUPS, "paises": {c: name(c) for c in options()}}


@app.post("/api/v1/decision", dependencies=[Depends(auth)])
def analyze_decision(body: DecisionIn):
    req = decision.DecisionRequest(**body.model_dump())
    rep = decision.analyze(req)
    rep["analysis_id"] = _save(rep, body.watchlist_id)
    return rep


@app.post("/api/v1/audit", dependencies=[Depends(auth)])
async def audit_document(ficheiro: UploadFile = File(...), descricao: str = Form("Auditoria geoeconómica do documento"),
                         industria: str = Form(""), operacao: str = Form("outra"), sede: str = Form("PRT"),
                         nomes_contrapartes: str = Form(""), pesquisa_web: bool = Form(True),
                         watchlist_id: Optional[int] = Form(None)):
    data = await ficheiro.read()
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, "Ficheiro demasiado grande.")
    doc = doc_parser.parse(data, ficheiro.filename or "ficheiro")
    req = decision.DecisionRequest(descricao=descricao, industria=industria, operacao=operacao, sede=sede,
                                   nomes_contrapartes=[n.strip() for n in nomes_contrapartes.split(";") if n.strip()],
                                   pesquisa_web=pesquisa_web, watchlist_id=watchlist_id)
    rep = decision.analyze(req, doc)
    rep["analysis_id"] = _save(rep, watchlist_id)
    return rep


@app.get("/api/v1/reports/{aid}", dependencies=[Depends(auth)])
def get_report(aid: int):
    a = db.get_analysis(aid)
    if not a or a.kind != "decisao":
        raise HTTPException(404, "Relatório não encontrado.")
    return a.payload


@app.get("/api/v1/reports/{aid}/pdf", dependencies=[Depends(auth)])
def get_report_pdf(aid: int):
    a = db.get_analysis(aid)
    if not a or a.kind != "decisao":
        raise HTTPException(404, "Relatório não encontrado.")
    return Response(build_pdf(a.payload), media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{a.payload.get("id", aid)}.pdf"'})


@app.post("/api/v1/stress-test", dependencies=[Depends(auth)])
def stress_test(body: StressIn):
    inp = stress.StressInput(**body.model_dump())
    return decision.jsonable({"cenarios": stress.run(inp).round(4).to_dict("records"),
                              "sensibilidade": stress.tornado(inp).round(2).to_dict("records")})


@app.get("/api/v1/chokepoint", dependencies=[Depends(auth)])
def chokepoint(omega: float, sigma: float):
    inc = chokepoint_cost_increase(omega, sigma)
    return {"omega": omega, "sigma": sigma, "aumento_custo_pct": None if inc == float("inf") else 100 * inc,
            "diversifyeu_50": omega > 0.5}


@app.post("/api/v1/screening", dependencies=[Depends(auth)])
def screening(body: ScreenIn):
    hits = sanctions.screen(body.nomes, db.sanctions_df(), body.limiar)
    os_hits = sanctions.opensanctions_match(body.nomes)
    return {"listas": db.sanctions_meta(), "correspondencias": decision.jsonable(hits.to_dict("records") + os_hits.to_dict("records")),
            "aviso": "Triagem indicativa por semelhança de nomes; verificação manual obrigatória."}


@app.get("/api/v1/watchlists", dependencies=[Depends(auth)])
def watchlists():
    return [{"id": w.id, "nome": w.name, "paises": w.countries, "industria": w.industry, "atividades": w.activities}
            for w in db.list_watchlists()]


@app.get("/api/v1/watchlists/{wid}/risk", dependencies=[Depends(auth)])
def watchlist_risk(wid: int):
    wl = db.get_watchlist(wid)
    if not wl:
        raise HTTPException(404, "Watchlist não encontrada.")
    return decision.jsonable(collector.compute_risk(wl).to_dict("records"))


@app.get("/api/v1/watchlists/{wid}/events", dependencies=[Depends(auth)])
def watchlist_events(wid: int, days: int = 14, min_severity: int = 1):
    wl = db.get_watchlist(wid)
    if not wl:
        raise HTTPException(404, "Watchlist não encontrada.")
    a = db.articles_df(wl.countries, days=days)
    a = a[a["severity"].fillna(1) >= min_severity]
    return decision.jsonable(a.drop(columns=["collected_at"]).to_dict("records"))


@app.get("/api/v1/alerts", dependencies=[Depends(auth)])
def list_alerts(watchlist_id: Optional[int] = None):
    df = alerts.alerts_df(watchlist_id)
    df["criado"] = df["criado"].astype(str)
    return df.to_dict("records")


@app.get("/api/v1/sources", dependencies=[Depends(auth)])
def sources():
    return DIRECTORY
