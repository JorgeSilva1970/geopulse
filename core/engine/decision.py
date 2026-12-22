"""Agente de decisão estratégica — "Relatório de Alerta, Sugestão e Decisão Justificada".

Pipeline (cada etapa é auditável e guardada no relatório):
  1. Pré-análise determinística — chokepoint (ω, σ), GeoDep/DiversifyEU, risco-país do GeoPulse, eventos do Radar,
     triagem de sanções das contrapartes, stress-test de margem, factos do documento carregado.
  2. Pesquisa (Claude + pesquisa web, opcional) — factos atuais com URL.
  3. Catálogo de fontes numerado (pesquisa web + Radar + diretório verificado), cada uma com nível de credibilidade
     calculado no servidor (N1 oficial … N4 não verificada).
  4. Estruturação (Claude com saída forçada em JSON Schema) — só pode citar IDs do catálogo; URLs fora do catálogo
     ficam marcados como "não verificados".
  5. Pós-processamento — reconciliação de scores, verificação de fontes, carimbo temporal e ID.
Sem chave de API, um motor analítico local produz o mesmo formato de relatório (modo determinístico).
"""
from __future__ import annotations

import json
import random
import re
from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Callable

import pandas as pd

from .. import config, db
from ..ai import agent, prompts
from ..analytics.dependencies import chokepoint_cost_increase
from ..countries import name
from ..credibility import domain, tier, tier_label
from ..directory import DIRECTORY
from ..industries import (ACTIVITIES, INDUSTRIES, OPERATION_TYPES, RISK_DIMENSIONS, URGENCY, default_sigma,
                          industry_context)
from ..sources import sanctions
from ..sources.topics import EVENT_CATEGORIES
from . import doc_parser, stress
from .schema import REPORT_SCHEMA

Progress = Callable[[str], None]

# Regimes de sanções abrangentes/setoriais relevantes (UE e/ou EUA) — sinal de alerta, verificar sempre no Sanctions Map
SANCTIONED_REGIMES = {"RUS": "UE/EUA/UK — regime setorial alargado", "BLR": "UE/EUA/UK — regime setorial",
                      "IRN": "UE/EUA/UK — regime alargado", "PRK": "ONU/UE/EUA — embargo abrangente",
                      "CUB": "EUA — embargo", "VEN": "EUA/UE — setorial", "MMR": "UE/EUA — setorial",
                      "SYR": "regime em revisão — verificar", "AFG": "ONU — setorial (talibãs)"}


@dataclass
class DecisionRequest:
    descricao: str
    industria: str = ""
    atividades: list[str] = field(default_factory=list)
    operacao: str = "outra"
    sede: str = "PRT"
    contrapartes: list[str] = field(default_factory=list)      # ISO3
    nomes_contrapartes: list[str] = field(default_factory=list)  # empresas/pessoas a triar
    urgencia: str = "tatica"
    valor_eur: float | None = None
    omega: float | None = None      # quota controlada pelo país/fornecedor dominante (0–1)
    sigma: float | None = None
    codigos_hs: str = ""
    pesquisa_web: bool = True
    watchlist_id: int | None = None
    stress_input: dict | None = None


# ----------------------------------------------------------------------------- 1. pré-análise
def pre_analysis(req: DecisionRequest, doc: doc_parser.ParsedDoc | None = None) -> dict:
    pa: dict = {}
    omega, sigma = req.omega, req.sigma or default_sigma(req.industria)
    conc = None
    if doc is not None and doc.supply is not None:
        conc = doc_parser.concentration(doc.supply)
        if omega is None and not conc.empty:
            omega = float(conc["quota_principal"].max())
    if doc is not None and not req.contrapartes:
        req.contrapartes = list(doc.facts.get("paises", {}))[:6]
    if omega is not None:
        inc = chokepoint_cost_increase(omega, sigma)
        inc10 = chokepoint_cost_increase(max(omega - 0.10, 0), sigma)
        pa["chokepoint"] = {
            "omega_pct": round(100 * omega, 1), "sigma": round(sigma, 2),
            "aumento_custo_corte_pct": None if inc == float("inf") else round(100 * inc, 1),
            "efeito_diversificar_10pp_pct": None if inc in (0, float("inf")) else round(100 * (inc - inc10) / inc, 1),
            "leitura": ("input praticamente insubstituível no curto prazo (corte = paragem)" if inc == float("inf") or inc > 5
                        else "choque severo de custos" if inc > 1 else "choque gerível" if inc > 0.2 else "baixo poder coercivo"),
            "diversifyeu_50": omega > 0.5, "c1_hhi_minimo": round(omega ** 2, 3),
            "c1_garantido": omega ** 2 > 0.4,
        }
    if conc is not None and not conc.empty:
        pa["concentracao_documento"] = conc.head(25).to_dict("records")

    # risco-país e eventos do GeoPulse
    if req.contrapartes:
        pa["risco_pais"] = db.latest_country_risk(req.contrapartes)
        arts = db.articles_df(req.contrapartes, days=30)
        if not arts.empty:
            a = arts.sort_values(["severity", "relevance"], ascending=False, na_position="last").head(25)
            pa["eventos_radar"] = [{"pais": r.iso3, "data": str(r.published)[:10], "categoria": EVENT_CATEGORIES.get(r.category or "", ""),
                                    "severidade": r.severity, "titulo": r.title, "fonte": r.source, "url": r.url,
                                    "nivel": int(r.tier) if pd.notna(r.tier) else tier(r.url)} for r in a.itertuples()]
        regs = {c: SANCTIONED_REGIMES[c] for c in req.contrapartes if c in SANCTIONED_REGIMES}
        if regs:
            pa["regimes_sancoes"] = regs

    # triagem de sanções
    if req.nomes_contrapartes:
        try:
            hits = sanctions.screen(req.nomes_contrapartes, db.sanctions_df())
            os_hits = sanctions.opensanctions_match(req.nomes_contrapartes)
            allh = pd.concat([hits, os_hits], ignore_index=True)
            pa["triagem_sancoes"] = {"consultados": req.nomes_contrapartes, "listas_carregadas": db.sanctions_meta(),
                                     "correspondencias": allh.head(20).to_dict("records")}
        except Exception as exc:  # noqa: BLE001
            pa["triagem_sancoes"] = {"erro": str(exc)}

    # stress-test de margem
    si = stress.StressInput(**(req.stress_input or {}))
    supply_ops = ("compra_importacao", "contrato_fornecimento", "reconfiguracao_cadeia", "logistica_rota", "outra")
    if req.stress_input is None:
        if req.valor_eur:
            si.receita = float(req.valor_eur) / max(si.materiais_pct, 0.05) if req.operacao == "compra_importacao" else float(req.valor_eur)
        si.quota_input_pais = omega if omega is not None else 0.3
        si.sigma = sigma
        if req.operacao in ("venda_exportacao", "entrada_mercado"):
            si.quota_vendas_pais, si.quota_input_pais = 0.6, 0.1
        shocks = stress.default_shocks()
        if req.operacao not in supply_ops:
            shocks[2].corte_abastecimento = False
        si.choques = shocks
        pa["stress_pressupostos_omissao"] = True
    st = stress.run(si)
    pa["stress_test"] = st[["cenario", "impacto_total", "ebit", "margem_ebit", "variacao_ebit_pct"]].round(4).to_dict("records")
    pa["stress_pressupostos"] = {k: v for k, v in asdict(si).items() if k != "choques"}

    if doc is not None:
        pa["documento"] = {"ficheiro": doc.filename, "factos": doc.facts, "avisos": doc.warnings}
    pa["score_deterministico"] = deterministic_score(pa)
    return pa


def deterministic_score(pa: dict) -> float:
    parts, w = [], []
    ch = pa.get("chokepoint")
    if ch:
        import math

        inc = ch["aumento_custo_corte_pct"]
        parts.append(100 if inc is None else min(100, 25 * math.log10(1 + max(inc, 0))))
        w.append(0.35)
    rp = pa.get("risco_pais") or {}
    vals = [v["score"] for v in rp.values() if v.get("score") is not None]
    if vals:
        parts.append(max(vals))
        w.append(0.30)
    ev = pa.get("eventos_radar") or []
    if ev:
        sev = [e["severidade"] or 1 for e in ev]
        parts.append(min(100, 20 * (sum(s >= 4 for s in sev)) + 5 * len(sev) / 5))
        w.append(0.15)
    if pa.get("regimes_sancoes"):
        parts.append(90)
        w.append(0.20)
    hits = (pa.get("triagem_sancoes") or {}).get("correspondencias") or []
    if hits:
        parts.append(95)
        w.append(0.30)
    if not parts:
        return 50.0
    return round(sum(p * x for p, x in zip(parts, w)) / sum(w), 1)


# ----------------------------------------------------------------------------- 2/3. pesquisa e catálogo
def _request_text(req: DecisionRequest) -> str:
    return "\n".join([
        f"Sede da organização: {name(req.sede) if len(req.sede) == 3 else req.sede}",
        f"Indústria: {INDUSTRIES.get(req.industria, {}).get('label', req.industria or '—')}",
        f"Áreas de gestão: {', '.join(ACTIVITIES[a]['label'] for a in req.atividades if a in ACTIVITIES) or '—'}",
        f"Tipo de operação: {OPERATION_TYPES.get(req.operacao, {}).get('label', req.operacao)}",
        f"Países/blocos contraparte: {', '.join(f'{name(c)} ({c})' for c in req.contrapartes) or '—'}",
        f"Contrapartes (entidades): {', '.join(req.nomes_contrapartes) or '—'}",
        f"Urgência/horizonte: {URGENCY.get(req.urgencia, req.urgencia)}",
        f"Valor da operação: {req.valor_eur:,.0f} €" if req.valor_eur else "Valor da operação: não indicado",
        f"Códigos HS: {req.codigos_hs or '—'}",
        f"Descrição da decisão: {req.descricao}",
    ])


def research(req: DecisionRequest, pa: dict, doc=None) -> tuple[str, list[dict]]:
    """Pesquisa com Claude + web search. Devolve (notas, resultados web [{titulo,url,data}])."""
    client = agent.client()
    user_text = (
        "Vais preparar a base factual para uma decisão empresarial. Pesquisa na web informação ATUAL e verificável sobre: "
        "tarifas e direitos aplicáveis, sanções e controlos de exportação, regulação relevante (UE, EUA, país contraparte), "
        "riscos logísticos/rotas, situação política e económica dos países envolvidos e notícias recentes do setor. "
        "Prioriza fontes oficiais (UE, governos, OMC, bancos centrais, OFAC/BIS), depois institucionais/académicas, depois media "
        "de referência. Para cada facto indica data e fonte (URL). Sê conciso: no máximo 25 factos.\n\n"
        f"{_request_text(req)}\n\n{industry_context(req.industria, req.atividades, req.operacao)}\n\n"
        f"PRÉ-ANÁLISE (dados internos): {json.dumps({k: v for k, v in pa.items() if k in ('chokepoint', 'regimes_sancoes', 'risco_pais')}, ensure_ascii=False, default=str)[:3000]}"
    )
    content: list = list(doc.attachments) if doc is not None else []
    if doc is not None:
        user_text += "\n\nDOCUMENTO DA EMPRESA:\n" + doc_parser.summary_for_ai(doc, 20000)
    content.append({"type": "text", "text": user_text})
    kwargs = dict(model=config.ANTHROPIC_MODEL, max_tokens=6000, system=prompts.SYSTEM,
                  messages=[{"role": "user", "content": content}])
    if req.pesquisa_web:
        kwargs["tools"] = agent._tools(True)
    resp = client.messages.create(**kwargs)
    msgs = kwargs["messages"]
    guard = 0
    while getattr(resp, "stop_reason", "") == "pause_turn" and guard < 3:
        msgs = msgs + [{"role": "assistant", "content": resp.content}]
        resp = client.messages.create(**{**kwargs, "messages": msgs})
        guard += 1
    notes, results = [], []
    for b in resp.content:
        t = getattr(b, "type", "")
        if t == "text":
            notes.append(b.text)
            for c in getattr(b, "citations", None) or []:
                if getattr(c, "url", None):
                    results.append({"titulo": getattr(c, "title", "") or c.url, "url": c.url, "data": ""})
        elif t == "web_search_tool_result":
            items = getattr(b, "content", None)
            if isinstance(items, list):
                for it in items:
                    if getattr(it, "url", None):
                        results.append({"titulo": getattr(it, "title", "") or it.url, "url": it.url,
                                        "data": getattr(it, "page_age", "") or ""})
    return "\n".join(notes), results


def build_catalog(pa: dict, web: list[dict], req: DecisionRequest) -> list[dict]:
    cat, seen = [], set()

    def add(titulo, url, origem, data=""):
        if not url or url in seen:
            return
        seen.add(url)
        t = tier(url)
        cat.append({"id": len(cat) + 1, "titulo": (titulo or url)[:200], "url": url, "editor": domain(url),
                    "nivel": t, "nivel_label": tier_label(t), "origem": origem, "data": data})

    for r in web:
        add(r["titulo"], r["url"], "pesquisa web", r.get("data", ""))
    for e in pa.get("eventos_radar", []):
        add(e["titulo"], e["url"], "Radar GeoPulse", e.get("data", ""))
    dims = set(OPERATION_TYPES.get(req.operacao, {}).get("dims", []))
    for d in DIRECTORY:
        relevant = ("Triagem" in d["uso"] and ("sancoes_conformidade" in dims or pa.get("regimes_sancoes"))) or \
                   ("Chokepoints" in d["uso"] or "Dependências" in d["uso"]) or ("Decisão" in d["uso"])
        if relevant:
            add(d["nome"], d["url"], "diretório verificado")
    cat.sort(key=lambda s: (s["nivel"], s["origem"] != "pesquisa web"))
    for i, s in enumerate(cat, 1):
        s["id"] = i
    return cat[:70]


# ----------------------------------------------------------------------------- 4. estruturação
def structure(req: DecisionRequest, pa: dict, notes: str, catalog: list[dict], doc=None) -> dict:
    cat_txt = "\n".join(f"[{s['id']}] {s['nivel_label']} · {s['titulo']} · {s['url']}" for s in catalog)
    dims = OPERATION_TYPES.get(req.operacao, {}).get("dims", list(RISK_DIMENSIONS))
    user = (
        "Emite o RELATÓRIO DE ALERTA, SUGESTÃO E DECISÃO JUSTIFICADA chamando a ferramenta `emitir_relatorio`.\n\n"
        f"DECISÃO EM ANÁLISE:\n{_request_text(req)}\n\n{industry_context(req.industria, req.atividades, req.operacao)}\n\n"
        f"PRÉ-ANÁLISE DETERMINÍSTICA (usa estes números; não os contradigas):\n{json.dumps(pa, ensure_ascii=False, default=str)[:12000]}\n\n"
        f"NOTAS DE PESQUISA:\n{notes[:15000] or '(sem pesquisa web)'}\n\n"
        f"CATÁLOGO DE FONTES (cita APENAS por ID; prefere N1 e N2; um facto só é 'facto verificado' se tiver fonte N1–N3):\n{cat_txt}\n\n"
        "REGRAS:\n"
        f"- matriz_impacto: avalia pelo menos estas dimensões: {', '.join(RISK_DIMENSIONS[d]['label'] for d in dims)} "
        "(podes acrescentar outras relevantes).\n"
        "- alternativas: no mínimo 4, cobrindo aceitação, adaptação isolada, cooperação (caça ao veado) e, se fizer sentido, "
        "resistência ou não avançar; pontua 0–10 considerando o stress-test e a reversibilidade.\n"
        "- estrategia.natureza_choque: distingue temporário (ex.: recuos tarifários 'TACO') de permanente — só choques "
        "permanentes justificam custos afundados de reestruturação (Antràs).\n"
        "- Se houver correspondências na triagem de sanções ou regimes de sanções, o nível de alerta é no mínimo ELEVADO e "
        "o plano imediato inclui verificação de compliance.\n"
        "- fontes_adicionais apenas se indispensável (serão marcadas como não verificadas)."
    )
    content: list = list(doc.attachments) if (doc is not None and not notes) else []
    content.append({"type": "text", "text": user})
    tool = {"name": "emitir_relatorio", "description": "Emite o relatório executivo estruturado do GeoPulse.",
            "input_schema": REPORT_SCHEMA}
    base = dict(model=config.ANTHROPIC_MODEL, max_tokens=16000, system=prompts.SYSTEM,
                messages=[{"role": "user", "content": content}], tools=[tool])
    try:  # modelos que aceitam escolha forçada de ferramenta
        resp = agent.client().messages.create(**base, tool_choice={"type": "tool", "name": "emitir_relatorio"})
    except Exception as exc:  # noqa: BLE001 — alguns modelos só aceitam tool_choice "auto"
        if "tool_choice" not in str(exc):
            raise
        content[-1]["text"] += ("\n\nIMPORTANTE: responde EXCLUSIVAMENTE chamando a ferramenta `emitir_relatorio` "
                                "com todos os campos obrigatórios. Não escrevas texto fora da ferramenta.")
        resp = agent.client().messages.create(**base, tool_choice={"type": "auto"})
    for b in resp.content:
        if getattr(b, "type", "") == "tool_use" and getattr(b, "name", "") == "emitir_relatorio":
            return dict(b.input)
    # último recurso: JSON no texto
    text = "".join(getattr(b, "text", "") for b in resp.content)
    m = re.search(r"\{.*\}", text, re.S)
    if m:
        try:
            data = json.loads(m.group(0))
            if "nivel_alerta" in data:
                return data
        except json.JSONDecodeError:
            pass
    raise RuntimeError("O modelo não devolveu o relatório estruturado.")


# ----------------------------------------------------------------------------- 5. fallback local
def local_report(req: DecisionRequest, pa: dict, catalog: list[dict]) -> dict:
    score = pa["score_deterministico"]
    lvl = "CRÍTICO" if score >= 75 else "ELEVADO" if score >= 55 else "MODERADO" if score >= 35 else "CONTROLADO"
    ch = pa.get("chokepoint") or {}
    hits = (pa.get("triagem_sancoes") or {}).get("correspondencias") or []
    regs = pa.get("regimes_sancoes") or {}
    if hits or regs:
        lvl = "CRÍTICO" if hits else max(lvl, "ELEVADO", key=["CONTROLADO", "MODERADO", "ELEVADO", "CRÍTICO"].index)
    dec = {"CRÍTICO": "NÃO AVANÇAR" if hits else "ADIAR / REAVALIAR", "ELEVADO": "AVANÇAR COM CONDIÇÕES",
           "MODERADO": "AVANÇAR COM CONDIÇÕES", "CONTROLADO": "AVANÇAR"}[lvl]
    st = {r["cenario"]: r for r in pa["stress_test"]}
    sev = st.get("Rutura severa", {})
    ids = [s["id"] for s in catalog[:8]]
    dims = OPERATION_TYPES.get(req.operacao, {}).get("dims", list(RISK_DIMENSIONS))
    cps = ", ".join(name(c) for c in req.contrapartes) or "as contrapartes indicadas"
    matriz = []
    for d in dims:
        p = 4 if (d == "sancoes_conformidade" and (hits or regs)) or (d == "cadeia_chokepoints" and ch.get("diversifyeu_50")) else 3
        matriz.append({"dimensao": RISK_DIMENSIONS[d]["label"], "probabilidade": p, "impacto": 4 if p >= 4 else 3,
                       "analise": RISK_DIMENSIONS[d]["desc"], "fontes": ids[:2]})
    omega_txt = f"ω = {ch.get('omega_pct')}%, σ = {ch.get('sigma')}" if ch else "quota não indicada"
    return {
        "nivel_alerta": lvl, "score_risco": score, "decisao_recomendada": dec,
        "sintese_executiva": (f"A operação ({OPERATION_TYPES.get(req.operacao, {}).get('label', req.operacao)}) com {cps} apresenta "
                              f"risco {lvl.lower()} (score {score}/100). Concentração: {omega_txt}"
                              + (f"; um corte encareceria o input em {ch.get('aumento_custo_corte_pct')}%" if ch.get("aumento_custo_corte_pct") is not None else "")
                              + f". No cenário de rutura severa, a variação do EBIT estimada é {100 * (sev.get('variacao_ebit_pct') or 0):.0f}%"
                              + (" (pressupostos por omissão — afinar no Stress-test). " if pa.get("stress_pressupostos_omissao") else ". ")
                              + ("Foram encontradas possíveis correspondências em listas de sanções — verificação obrigatória. " if hits else "")
                              + "Análise gerada pelo motor local (sem IA): validar com pesquisa atual."),
        "factos_chave": [{"facto": f"{e['pais']}: {e['titulo']} ({e['data']})", "fontes": [s['id'] for s in catalog if s['url'] == e['url']][:1],
                          "natureza": "sinal dos media"} for e in (pa.get("eventos_radar") or [])[:6]],
        "matriz_impacto": matriz,
        "chokepoint": {"omega_pct": ch.get("omega_pct"), "sigma": ch.get("sigma"),
                       "avaliacao": "Dependência acima do limiar DiversifyEU (50%)." if ch.get("diversifyeu_50") else "Sem quota indicada ou abaixo de 50%.",
                       "criterios_geodep": (["C1 (HHI ≥ ω² > 0,4)"] if ch.get("c1_garantido") else []) + ["C2/C3 a confirmar com dados CEPII/GeoDep"],
                       "estado_mecanismos_ue": "DiversifyEU aplicável (>50%)" if ch.get("diversifyeu_50") else "Monitorização"},
        "alternativas": [
            {"opcao": "Avançar e aceitar o risco com cláusulas e seguro", "arquetipo": "Aceitação tática", "pros": "Rapidez, sem custos afundados",
             "contras": "Exposição total a choques", "custo": "Baixo", "reversibilidade": "Alta", "horizonte": "0–6 meses", "pontuacao": 5},
            {"opcao": "Avançar com diversificação (2.º fornecedor/mercado, China+1)", "arquetipo": ARCH[2], "pros": "Reduz ω e o poder coercivo de forma não-linear",
             "contras": "Custos de qualificação e escala", "custo": "Médio", "reversibilidade": "Média", "horizonte": "3–12 meses", "pontuacao": 7},
            {"opcao": "Consórcio setorial / acordo plurilateral / incentivos UE", "arquetipo": ARCH[3], "pros": "Partilha custos; acesso a DiversifyEU/CRMA",
             "contras": "Exige coordenação e confiança", "custo": "Médio", "reversibilidade": "Média", "horizonte": "6–24 meses", "pontuacao": 6},
            {"opcao": "Adiar até clarificação regulatória/sanções", "arquetipo": "Combinação faseada", "pros": "Evita compromissos irreversíveis",
             "contras": "Custo de oportunidade", "custo": "Baixo", "reversibilidade": "Alta", "horizonte": "0–3 meses", "pontuacao": 6 if lvl in ("CRÍTICO", "ELEVADO") else 3},
        ],
        "estrategia": {"arquetipo": ARCH[2] if ch.get("diversifyeu_50") else "Aceitação tática", "tipo_jogo": "Dilema do Prisioneiro → Caça ao Veado",
                       "natureza_choque": "Incerto", "justificacao": "Sem IA: recomendação heurística baseada na concentração, no risco-país e no stress-test."},
        "plano_acao": {
            "imediato_0_30d": [{"acao": "Triagem completa de contrapartes e beneficiários efetivos", "responsavel": "Compliance"},
                               {"acao": "Rever força maior, hardship e lei aplicável nos contratos", "responsavel": "Jurídico"},
                               {"acao": "Definir stock de segurança para inputs com ω > 50%", "responsavel": "Supply chain"}],
            "tatico_3_6m": [{"acao": "Qualificar fornecedor/mercado alternativo", "responsavel": "Compras / Comercial"},
                            {"acao": "Cobertura cambial e de crédito à exportação", "responsavel": "Tesouraria"}],
            "estrutural_12m": [{"acao": "Redesenhar produto/cadeia para aumentar σ", "responsavel": "Engenharia / Operações"}]},
        "alertas_precoces": [{"indicador": "Novas medidas comerciais (Global Trade Alert) nos países contraparte", "gatilho": "Medida que afete os códigos HS", "acao": "Reavaliar a decisão"},
                             {"indicador": "Índice GeoPulse do país", "gatilho": "> 70", "acao": "Ativar plano de contingência"}],
        "incertezas": ["Relatório sem pesquisa em tempo real (modo local).", "Critérios C2/C3 requerem dados de comércio mundial."],
        "fontes_usadas": ids, "fontes_adicionais": [],
    }


ARCH = ["Resistência / retaliação", "Aceitação tática", "Adaptação isolada (diversificar, China+1, nearshoring)",
        "Adaptação em cooperação (caça ao veado)"]


def jsonable(o):
    """Converte numpy/NaN/inf em tipos JSON válidos (necessário para a API e para a BD)."""
    import math

    import numpy as np

    if isinstance(o, dict):
        return {str(k): jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [jsonable(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        f = float(o)
        return None if math.isnan(f) or math.isinf(f) else f
    if isinstance(o, np.bool_):
        return bool(o)
    if isinstance(o, (pd.Timestamp, datetime)):
        return o.isoformat()
    return o


def normalize_report(rep: dict) -> dict:
    """Garante a forma do relatório devolvido pelo modelo (o LLM pode devolver texto onde se esperam objetos,
    números como texto ou secções em falta). Depois disto, ecrã, Markdown, PDF e API recebem sempre o mesmo formato."""
    rep = dict(rep or {})

    def num(v, default=0.0):
        try:
            return float(str(v).replace(",", "."))
        except (TypeError, ValueError):
            return default

    def ids(v):
        out = []
        for x in v if isinstance(v, list) else ([v] if v not in (None, "") else []):
            try:
                out.append(int(x))
            except (TypeError, ValueError):
                continue
        return out

    def objs(v, text_key, defaults):
        items = v if isinstance(v, list) else ([v] if v else [])
        out = []
        for it in items:
            if isinstance(it, dict):
                out.append({**defaults, **it})
            elif it not in (None, ""):
                out.append({**defaults, text_key: str(it)})
        return out

    rep["factos_chave"] = objs(rep.get("factos_chave"), "facto", {"facto": "", "fontes": [], "natureza": "inferência"})
    rep["matriz_impacto"] = objs(rep.get("matriz_impacto"), "dimensao",
                                 {"dimensao": "", "probabilidade": 3, "impacto": 3, "analise": "", "fontes": []})
    for m in rep["matriz_impacto"]:
        m["probabilidade"] = int(min(5, max(1, num(m.get("probabilidade"), 3))))
        m["impacto"] = int(min(5, max(1, num(m.get("impacto"), 3))))
    for sec in ("factos_chave", "matriz_impacto"):
        for it in rep[sec]:
            it["fontes"] = ids(it.get("fontes"))
    rep["alternativas"] = objs(rep.get("alternativas"), "opcao", {k: "" for k in (
        "opcao", "arquetipo", "pros", "contras", "custo", "reversibilidade", "horizonte")} | {"pontuacao": 0})
    for a in rep["alternativas"]:
        a["pontuacao"] = num(a.get("pontuacao"))
    rep["alertas_precoces"] = objs(rep.get("alertas_precoces"), "indicador", {"indicador": "", "gatilho": "", "acao": ""})
    rep["fontes_adicionais"] = [x for x in objs(rep.get("fontes_adicionais"), "url", {"titulo": "", "url": ""}) if x.get("url")]
    rep["fontes_usadas"] = ids(rep.get("fontes_usadas"))
    inc = rep.get("incertezas")
    rep["incertezas"] = [str(x) for x in inc] if isinstance(inc, list) else ([str(inc)] if inc else [])
    pa = rep.get("plano_acao") if isinstance(rep.get("plano_acao"), dict) else {}
    rep["plano_acao"] = {k: objs(pa.get(k), "acao", {"acao": "", "responsavel": "—"})
                         for k in ("imediato_0_30d", "tatico_3_6m", "estrutural_12m")}
    ch = rep.get("chokepoint") if isinstance(rep.get("chokepoint"), dict) else {"avaliacao": str(rep.get("chokepoint") or "")}
    crit = ch.get("criterios_geodep")
    ch["criterios_geodep"] = [str(x) for x in crit] if isinstance(crit, list) else ([str(crit)] if crit else [])
    ch.setdefault("avaliacao", "")
    ch.setdefault("estado_mecanismos_ue", "")
    rep["chokepoint"] = ch
    e = rep.get("estrategia") if isinstance(rep.get("estrategia"), dict) else {"justificacao": str(rep.get("estrategia") or "")}
    rep["estrategia"] = {"arquetipo": "", "tipo_jogo": "", "natureza_choque": "Incerto", "justificacao": "", **e}
    if rep.get("nivel_alerta") not in ("CRÍTICO", "ELEVADO", "MODERADO", "CONTROLADO"):
        rep["nivel_alerta"] = "ELEVADO"
    rep["score_risco"] = min(100.0, max(0.0, num(rep.get("score_risco"), 50.0)))
    rep["sintese_executiva"] = str(rep.get("sintese_executiva") or "")
    rep["decisao_recomendada"] = str(rep.get("decisao_recomendada") or "ADIAR / REAVALIAR")
    return rep


# ----------------------------------------------------------------------------- orquestração
def analyze(req: DecisionRequest, doc: doc_parser.ParsedDoc | None = None, progress: Progress | None = None) -> dict:
    say = progress or (lambda m: None)
    say("Pré-análise: chokepoints, risco-país, sanções, stress-test…")
    pa = pre_analysis(req, doc)
    web, notes, modo, erro = [], "", "local", None
    if config.ai_enabled():
        try:
            if req.pesquisa_web or (doc is not None and doc.attachments):
                say("Pesquisa em fontes atuais (web)…" if req.pesquisa_web else "Leitura do documento…")
                notes, web = research(req, pa, doc)
            catalog = build_catalog(pa, web, req)
            say("A estruturar o relatório e a verificar fontes…")
            rep = structure(req, pa, notes, catalog, doc)
            modo = "IA (Claude)" + (" + pesquisa web" if req.pesquisa_web else "")
        except Exception as exc:  # noqa: BLE001
            erro = str(exc)
            catalog = build_catalog(pa, web, req)
            rep = local_report(req, pa, catalog)
    else:
        catalog = build_catalog(pa, web, req)
        rep = local_report(req, pa, catalog)

    rep = normalize_report(rep)

    # pós-processamento: fontes verificadas, scores
    by_id = {s["id"]: s for s in catalog}
    fontes_usadas = rep.get("fontes_usadas", [])
    used = [i for i in (fontes_usadas if isinstance(fontes_usadas, list) else []) if i in by_id]
    for sec in ("factos_chave", "matriz_impacto"):
        for item in rep.get(sec, []):
            if not isinstance(item, dict):
                continue
            used += [i for i in item.get("fontes", []) or [] if i in by_id]
    fontes = [{**by_id[i], "verificada": True} for i in dict.fromkeys(used)]
    for extra in rep.get("fontes_adicionais", []) or []:
        if not isinstance(extra, dict):
            continue
        t = tier(extra.get("url", ""))
        fontes.append({"id": None, "titulo": extra.get("titulo"), "url": extra.get("url"), "editor": domain(extra.get("url", "")),
                       "nivel": t, "nivel_label": tier_label(t), "origem": "indicada pelo modelo", "verificada": False})
    fontes.sort(key=lambda s: (not s["verificada"], s["nivel"]))
    model_score = float(rep.get("score_risco") or pa["score_deterministico"])
    final = round(0.6 * model_score + 0.4 * pa["score_deterministico"], 1) if modo != "local" else pa["score_deterministico"]
    rep.update({
        "id": f"GP-{datetime.now():%Y%m%d}-{random.randint(1000, 9999)}",
        "gerado_em": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "modo": modo, "erro_ia": erro, "score_modelo": model_score, "score_final": final,
        "pedido": {**asdict(req), "stress_input": None}, "pre_analise": pa, "catalogo": catalog, "fontes": fontes,
        "notas_pesquisa": notes[:20000],
    })
    if pa.get("chokepoint"):  # números determinísticos prevalecem
        rep.setdefault("chokepoint", {}).update({"omega_pct": pa["chokepoint"]["omega_pct"], "sigma": pa["chokepoint"]["sigma"]})
    return jsonable(rep)
