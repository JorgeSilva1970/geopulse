"""Agente GeoPulse — integração com a API Claude (Anthropic)."""
from __future__ import annotations

import json
import re
from datetime import date
from typing import Iterator

import pandas as pd

from .. import config
from ..sources.topics import EVENT_CATEGORIES
from . import prompts

_client = None


class AIUnavailable(RuntimeError):
    pass


def client():
    global _client
    if not config.ai_enabled():
        raise AIUnavailable("Defina ANTHROPIC_API_KEY para ativar o agente IA.")
    if _client is None:
        import anthropic

        _client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY, max_retries=3)
    return _client


def _tools(web_search: bool, allowed_domains: list[str] | None = None):
    if not web_search:
        return None
    tool = {"type": config.ANTHROPIC_WEB_SEARCH_TOOL, "name": "web_search",
            "max_uses": config.ANTHROPIC_WEB_SEARCH_MAX_USES}
    if allowed_domains:
        tool["allowed_domains"] = allowed_domains
    return [tool]


def _text(resp) -> str:
    parts = []
    for block in resp.content:
        if getattr(block, "type", "") == "text":
            parts.append(block.text)
            cites = getattr(block, "citations", None) or []
            urls = [c.url for c in cites if getattr(c, "url", None)]
            if urls:
                parts.append(" " + " ".join(f"[↗]({u})" for u in dict.fromkeys(urls)))
    return "".join(parts).strip()


def complete(user: str, system: str = prompts.SYSTEM, model: str | None = None, max_tokens: int = 4000,
             web_search: bool = False) -> str:
    kwargs = dict(model=model or config.ANTHROPIC_MODEL, max_tokens=max_tokens, system=system,
                  messages=[{"role": "user", "content": user}])
    tools = _tools(web_search)
    if tools:
        kwargs["tools"] = tools
    resp = client().messages.create(**kwargs)
    # pause_turn: a pesquisa web longa pode pausar a vez — continuamos até terminar
    msgs = kwargs["messages"]
    guard = 0
    while getattr(resp, "stop_reason", "") == "pause_turn" and guard < 3:
        msgs = msgs + [{"role": "assistant", "content": resp.content}]
        resp = client().messages.create(**{**kwargs, "messages": msgs})
        guard += 1
    return _text(resp)


def stream_chat(history: list[dict], context: str, web_search: bool = False) -> Iterator[str]:
    """history: [{'role': 'user'|'assistant', 'content': str}]. Gera texto incrementalmente."""
    system = prompts.SYSTEM + "\n\nCONTEXTO ATUAL DO GESTOR (dados recolhidos pelo GeoPulse):\n" + context
    kwargs = dict(model=config.ANTHROPIC_MODEL, max_tokens=4000, system=system, messages=history)
    tools = _tools(web_search)
    if tools:
        kwargs["tools"] = tools
    with client().messages.stream(**kwargs) as stream:
        for text in stream.text_stream:
            yield text


def briefing(context: str, title: str, scope: str, focus: str = "", web_search: bool = False) -> str:
    user = ("CONTEXTO (dados recolhidos pelo GeoPulse):\n" + context + "\n\n" +
            prompts.BRIEFING_TEMPLATE.format(title=title, date=date.today().strftime("%d/%m/%Y"), scope=scope,
                                             focus=focus or "—"))
    return complete(user, max_tokens=8000, web_search=web_search)


def interpret(module: str, data: str, profile: str = "") -> str:
    return complete(prompts.INTERPRET.format(module=module, data=data[:12000], profile=profile or "não indicado"),
                    max_tokens=1200)


def _extract_json_array(text: str) -> list:
    m = re.search(r"\[.*\]", text, re.S)
    if not m:
        return []
    try:
        return json.loads(m.group(0))
    except json.JSONDecodeError:
        return []


def classify_articles(df: pd.DataFrame, profile: str, batch: int = 30) -> list[dict]:
    """Classifica notícias (categoria, severidade, relevância, resumo) com o modelo rápido."""
    labels: list[dict] = []
    cats = ", ".join(f"{k} ({v})" for k, v in EVENT_CATEGORIES.items())
    for start in range(0, len(df), batch):
        chunk = df.iloc[start:start + batch]
        items = "\n".join(json.dumps({"id": r.id, "pais": r.iso3, "fonte": r.source, "titulo": r.title},
                                     ensure_ascii=False) for r in chunk.itertuples())
        text = complete(prompts.CLASSIFY.format(categories=cats, profile=profile or "não indicado", items=items),
                        system="Responde apenas com JSON válido.", model=config.ANTHROPIC_FAST_MODEL,
                        max_tokens=4000)
        for lb in _extract_json_array(text):
            if isinstance(lb, dict) and lb.get("id"):
                if lb.get("category") not in EVENT_CATEGORIES:
                    lb["category"] = "outro"
                labels.append(lb)
    return labels


def keyword_classify(df: pd.DataFrame) -> list[dict]:
    """Classificação de recurso (sem IA), por palavras-chave — garante que o painel funciona sem chave."""
    rules = [
        ("sancoes", 4, r"sanction|sanç|embargo|asset freeze|ofac"),
        ("controlos_exportacao", 4, r"export control|export ban|rare earth|terras raras|chip|semiconductor|gallium|germanium"),
        ("tarifas", 3, r"tariff|tarif|duties|trade war|guerra comercial|anti-dumping"),
        ("conflito_seguranca", 4, r"attack|strike|missile|war\b|guerra|invasion|military|troops|drone"),
        ("cadeias_abastecimento", 3, r"supply chain|shipping|port|freight|suez|hormuz|red sea|logist"),
        ("energia_materias", 3, r"oil|gas|lng|energy|energia|lithium|cobalt|copper|mineral"),
        ("politica_interna", 3, r"election|elei|coup|protest|unrest|impeach|government collapse"),
        ("financeiro_moeda", 3, r"currency|swift|default|central bank|rate|dollar|yuan|moeda"),
        ("regulacao", 2, r"regulat|regula|antitrust|data|fdi screening|investment screening|ai act"),
        ("acordos_cooperacao", 2, r"agreement|acordo|deal|partnership|summit|cimeira|mercosur|cptpp"),
        ("macroeconomia", 2, r"gdp|inflation|inflaç|recession|growth|pib"),
    ]
    out = []
    for r in df.itertuples():
        t = (r.title or "").lower()
        for cat, sev, pat in rules:
            if re.search(pat, t):
                out.append({"id": r.id, "category": cat, "severity": sev})
                break
        else:
            out.append({"id": r.id, "category": "outro", "severity": 1})
    return out
