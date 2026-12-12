"""Conversão do relatório estruturado em Markdown (para guardar, exportar e dar contexto ao agente)."""
from __future__ import annotations

from ..countries import name
from ..industries import INDUSTRIES, OPERATION_TYPES, URGENCY


def refs(ids, fontes_by_id) -> str:
    ids = [i for i in (ids or []) if i in fontes_by_id]
    return " " + " ".join(f"[{i}]" for i in ids) if ids else ""


def to_markdown(r: dict) -> str:
    p = r.get("pedido", {})
    fb = {s["id"]: s for s in r.get("catalogo", [])}
    ch = r.get("chokepoint", {}) or {}
    L = [f"# Relatório de Alerta, Sugestão e Decisão Justificada — {r.get('id')}",
         f"**Gerado:** {r.get('gerado_em')} · **Modo:** {r.get('modo')}",
         f"**Contexto:** {INDUSTRIES.get(p.get('industria'), {}).get('label', p.get('industria') or '—')} · "
         f"{OPERATION_TYPES.get(p.get('operacao'), {}).get('label', '')} · Contrapartes: "
         f"{', '.join(name(c) for c in p.get('contrapartes', [])) or '—'} · {URGENCY.get(p.get('urgencia'), '')}",
         "", f"## Nível de alerta: **{r.get('nivel_alerta')}** · score {r.get('score_final')}/100 · Decisão: **{r.get('decisao_recomendada')}**",
         "", "## 1. Síntese executiva", r.get("sintese_executiva", ""), "", "## 2. Factos-chave"]
    for f in r.get("factos_chave", []):
        L.append(f"- *({f.get('natureza', '')})* {f.get('facto')}{refs(f.get('fontes'), fb)}")
    L += ["", "## 3. Chokepoints e dependência estrutural",
          f"- Quota dominante ω: {ch.get('omega_pct', '—')}% · substituibilidade σ: {ch.get('sigma', '—')}",
          f"- Avaliação: {ch.get('avaliacao', '')}",
          f"- Critérios GeoDep: {'; '.join(ch.get('criterios_geodep', []) or ['—'])}",
          f"- Mecanismos UE: {ch.get('estado_mecanismos_ue', '')}"]
    pch = (r.get("pre_analise") or {}).get("chokepoint")
    if pch and pch.get("aumento_custo_corte_pct") is not None:
        L.append(f"- Aumento do custo efetivo num corte: **{pch['aumento_custo_corte_pct']:,.0f}%** ({pch.get('leitura', '')}); "
                 f"reduzir ω em 10 p.p. corta {pch.get('efeito_diversificar_10pp_pct')}% desse dano.")
    L += ["", "## 4. Matriz de impacto", "| Dimensão | Prob. | Impacto | Análise |", "|---|---|---|---|"]
    for m in r.get("matriz_impacto", []):
        L.append(f"| {m.get('dimensao')} | {m.get('probabilidade')} | {m.get('impacto')} | {m.get('analise', '').replace('|', '/')}{refs(m.get('fontes'), fb)} |")
    st = (r.get("pre_analise") or {}).get("stress_test")
    if st:
        L += ["", "## 5. Stress-test (EBIT)", "| Cenário | Impacto | EBIT | Margem | Δ EBIT |", "|---|---|---|---|---|"]
        for s in st:
            L.append(f"| {s['cenario']} | {s['impacto_total']:,.0f} € | {s['ebit']:,.0f} € | {100 * s['margem_ebit']:.1f}% | {100 * s['variacao_ebit_pct']:.0f}% |")
    tri = (r.get("pre_analise") or {}).get("triagem_sancoes")
    if tri:
        hits = tri.get("correspondencias") or []
        L += ["", "## Triagem de sanções", f"Consultados: {', '.join(tri.get('consultados', []))} — "
              + (f"**{len(hits)} possíveis correspondências** (verificação manual obrigatória)" if hits else "sem correspondências acima do limiar")]
        for h in hits[:8]:
            L.append(f"- {h['consulta']} ↔ {h['nome_lista']} ({h['lista']}, {h['programa']}) · score {h['score']}")
    L += ["", "## 6. Alternativas de decisão", "| Opção | Arquétipo | Prós | Contras | Custo | Reversib. | Horizonte | Nota |",
          "|---|---|---|---|---|---|---|---|"]
    for a in sorted(r.get("alternativas", []), key=lambda x: -float(x.get("pontuacao") or 0)):
        L.append("| " + " | ".join(str(a.get(k, "")).replace("|", "/") for k in
                                   ("opcao", "arquetipo", "pros", "contras", "custo", "reversibilidade", "horizonte", "pontuacao")) + " |")
    e = r.get("estrategia", {})
    L += ["", "## 7. Decisão justificada (teoria dos jogos)", f"**{e.get('arquetipo')}** · jogo: {e.get('tipo_jogo')} · choque: {e.get('natureza_choque')}",
          "", e.get("justificacao", ""), "", "## 8. Plano de ação"]
    for k, lbl in (("imediato_0_30d", "Imediato (0–30 dias)"), ("tatico_3_6m", "Tático (3–6 meses)"), ("estrutural_12m", "Estrutural (12+ meses)")):
        L.append(f"**{lbl}**")
        L += [f"- {x.get('acao')} — *{x.get('responsavel')}*" for x in (r.get("plano_acao", {}) or {}).get(k, [])]
    L += ["", "## 9. Alertas precoces e gatilhos", "| Indicador | Gatilho | Ação |", "|---|---|---|"]
    L += [f"| {a.get('indicador')} | {a.get('gatilho')} | {a.get('acao')} |" for a in r.get("alertas_precoces", [])]
    L += ["", "## 10. Incertezas"] + [f"- {u}" for u in r.get("incertezas", [])]
    L += ["", "## 11. Fontes e referências (rastreabilidade)"]
    for s in r.get("fontes", []):
        L.append(f"- [{s.get('id') or '—'}] **{s.get('nivel_label')}** · {s.get('titulo')} — {s.get('url')}"
                 + ("" if s.get("verificada") else " ⚠️ *não verificada*"))
    L += ["", "*Documento de apoio à decisão. Não substitui aconselhamento jurídico, de compliance de sanções ou financeiro.*"]
    return "\n".join(L)
