"""Componente de visualização do Relatório de Alerta, Sugestão e Decisão Justificada."""
from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from core import db, reports
from core.engine import report_render
from core.industries import RISK_DIMENSIONS
from core.pdf_report import build as build_pdf

LEVEL_COLOR = {"CRÍTICO": "#9b2226", "ELEVADO": "#e76f51", "MODERADO": "#e9c46a", "CONTROLADO": "#2a9d8f"}


def _refs(ids, by_id):
    ids = [i for i in (ids or []) if i in by_id]
    return " ".join(f"[[{i}]]({by_id[i]['url']})" for i in ids)


def show(rep: dict, wid: int | None = None, key: str = "rep", saved_id: int | None = None):
    by_id = {s["id"]: s for s in rep.get("catalogo", [])}
    lvl = rep.get("nivel_alerta", "ELEVADO")
    st.markdown(
        f"<div style='background:{LEVEL_COLOR.get(lvl, '#e76f51')};color:#fff;border-radius:12px;padding:14px 18px;"
        f"display:flex;justify-content:space-between;flex-wrap:wrap'><b style='font-size:1.15rem'>NÍVEL DE ALERTA: {lvl}</b>"
        f"<span>Score <b>{rep.get('score_final')}</b>/100 (modelo {rep.get('score_modelo')} · determinístico "
        f"{rep['pre_analise'].get('score_deterministico')})</span><b>DECISÃO: {rep.get('decisao_recomendada')}</b></div>",
        unsafe_allow_html=True)
    st.caption(f"{rep.get('id')} · {rep.get('gerado_em')} · modo: {rep.get('modo')}")
    if rep.get("erro_ia"):
        st.warning(f"A IA falhou e foi usado o motor local: {rep['erro_ia'][:300]}")

    st.markdown("#### 1. Síntese executiva")
    st.markdown(rep.get("sintese_executiva", ""))

    t1, t2, t3, t4, t5, t6 = st.tabs(["📌 Factos & impacto", "🔗 Chokepoints & stress", "🧭 Alternativas & decisão",
                                      "🗓️ Plano & alertas", "📚 Fontes", "🔍 Auditoria do raciocínio"])
    with t1:
        for f in rep.get("factos_chave", []):
            icon = {"facto verificado": "✅", "sinal dos media": "📰", "inferência": "💭"}.get(f.get("natureza"), "•")
            st.markdown(f"{icon} {f.get('facto')} {_refs(f.get('fontes'), by_id)}")
        mi = pd.DataFrame(rep.get("matriz_impacto", []))
        if not mi.empty:
            fig = go.Figure()
            seen: dict = {}
            for i, r in enumerate(mi.itertuples(), 1):
                k = (r.probabilidade, r.impacto)
                n = seen.get(k, 0)
                seen[k] = n + 1
                dx, dy = [(0, 0), (0.22, 0.18), (-0.22, 0.18), (0.22, -0.18), (-0.22, -0.18), (0, 0.3), (0, -0.3)][n % 7]
                fig.add_scatter(x=[r.probabilidade + dx], y=[r.impacto + dy], mode="markers+text", text=[f"D{i}"],
                                hovertext=[r.dimensao], hoverinfo="text",
                                textposition="middle center", textfont=dict(color="white", size=11),
                                marker=dict(size=30,
                                color=LEVEL_COLOR["CRÍTICO"] if r.probabilidade * r.impacto >= 16 else LEVEL_COLOR["ELEVADO"]
                                if r.probabilidade * r.impacto >= 9 else LEVEL_COLOR["CONTROLADO"]), showlegend=False)
            fig.update_layout(height=420, xaxis=dict(range=[0.5, 5.5], title="Probabilidade"),
                              yaxis=dict(range=[0.5, 5.6], title="Impacto"), title="Matriz de impacto")
            st.plotly_chart(fig, width="stretch")
            mi.insert(0, "#", [f"D{i}" for i in range(1, len(mi) + 1)])
            st.dataframe(mi.drop(columns=[c for c in ("fontes",) if c in mi]), hide_index=True, width="stretch")
    with t2:
        ch, pch = rep.get("chokepoint", {}) or {}, rep["pre_analise"].get("chokepoint") or {}
        c = st.columns(4)
        c[0].metric("Quota dominante ω", f"{ch.get('omega_pct', '—')}%")
        c[1].metric("Substituibilidade σ", ch.get("sigma", "—"))
        inc = pch.get("aumento_custo_corte_pct")
        c[2].metric("Aumento de custo num corte", "—" if not pch else (">500%" if inc is None or inc > 500 else f"{inc:.0f}%"))
        c[3].metric("Diversificar −10 p.p. reduz o dano", f"{pch.get('efeito_diversificar_10pp_pct', '—')}%")
        if pch.get("leitura"):
            st.caption(f"Leitura: {pch['leitura']}")
        st.markdown(f"**Avaliação:** {ch.get('avaliacao', '')}  \n**GeoDep:** {'; '.join(ch.get('criterios_geodep', []))}  \n"
                    f"**Mecanismos UE:** {ch.get('estado_mecanismos_ue', '')}")
        conc = rep["pre_analise"].get("concentracao_documento")
        if conc:
            st.markdown("**Concentração calculada a partir do documento**")
            st.dataframe(pd.DataFrame(conc), hide_index=True, width="stretch")
        stt = pd.DataFrame(rep["pre_analise"].get("stress_test", []))
        if not stt.empty:
            st.markdown("**Stress-test de margem (EBIT)**")
            st.plotly_chart(go.Figure(go.Bar(x=stt["cenario"], y=stt["ebit"], text=[f"{100 * v:.0f}%" for v in stt["variacao_ebit_pct"]],
                                             marker_color=["#2a9d8f", "#e9c46a", "#9b2226"][:len(stt)])).update_layout(
                height=320, yaxis_title="EBIT (€)"), width="stretch")
            st.caption("Pressupostos: " + ", ".join(f"{k}={v}" for k, v in rep["pre_analise"].get("stress_pressupostos", {}).items())
                       + " — afine-os na página Stress-test.")
        tri = rep["pre_analise"].get("triagem_sancoes")
        if tri:
            hits = pd.DataFrame(tri.get("correspondencias") or [])
            (st.error if not hits.empty else st.success)(
                f"Triagem de sanções: {len(hits)} possíveis correspondências" if not hits.empty else "Triagem de sanções: sem correspondências")
            if not hits.empty:
                st.dataframe(hits, hide_index=True, width="stretch")
        if rep["pre_analise"].get("regimes_sancoes"):
            st.warning("Países com regimes de sanções relevantes: " +
                       "; ".join(f"{k}: {v}" for k, v in rep["pre_analise"]["regimes_sancoes"].items()))
    with t3:
        alt = pd.DataFrame(rep.get("alternativas", []))
        if not alt.empty:
            alt = alt.sort_values("pontuacao", ascending=False)
            st.dataframe(alt, hide_index=True, width="stretch",
                         column_config={"pontuacao": st.column_config.ProgressColumn("Nota", min_value=0, max_value=10, format="%.1f")})
        e = rep.get("estrategia", {})
        st.success(f"**Estratégia: {e.get('arquetipo')}** · jogo: {e.get('tipo_jogo')} · choque: {e.get('natureza_choque')}")
        st.markdown(e.get("justificacao", ""))
    with t4:
        pa = rep.get("plano_acao", {}) or {}
        cols = st.columns(3)
        for col, (k, lbl) in zip(cols, (("imediato_0_30d", "🔴 0–30 dias"), ("tatico_3_6m", "🟠 3–6 meses"), ("estrutural_12m", "🟢 12+ meses"))):
            col.markdown(f"**{lbl}**")
            for x in pa.get(k, []):
                col.markdown(f"- {x.get('acao')}  \n  *{x.get('responsavel')}*")
        st.markdown("**Alertas precoces e gatilhos**")
        st.dataframe(pd.DataFrame(rep.get("alertas_precoces", [])), hide_index=True, width="stretch")
        st.markdown("**Incertezas**")
        for u in rep.get("incertezas", []):
            st.markdown(f"- {u}")
    with t5:
        fs = pd.DataFrame(rep.get("fontes", []))
        if not fs.empty:
            st.dataframe(fs[["id", "nivel_label", "titulo", "editor", "origem", "verificada", "url"]], hide_index=True, width="stretch",
                         column_config={"url": st.column_config.LinkColumn("URL", display_text="abrir")})
            st.caption("Nível calculado no servidor pelo domínio (N1 oficial · N2 institucional/académico · N3 media · N4 outra). "
                       "'Verificada' = fonte presente no catálogo (pesquisa web, Radar ou diretório).")
    with t6:
        st.markdown("**Pedido**")
        st.json(rep.get("pedido", {}), expanded=False)
        st.markdown("**Pré-análise determinística**")
        st.json({k: v for k, v in rep["pre_analise"].items() if k not in ("stress_test",)}, expanded=False)
        if rep.get("notas_pesquisa"):
            st.markdown("**Notas de pesquisa do agente**")
            st.markdown(rep["notas_pesquisa"])

    md = report_render.to_markdown(rep)
    c1, c2, c3, c4 = st.columns(4)
    c1.download_button("⬇️ PDF executivo", build_pdf(rep), f"{rep['id']}.pdf", "application/pdf", key=f"pdf_{key}")
    c2.download_button("⬇️ HTML", reports.to_html(md, rep["id"]), f"{rep['id']}.html", "text/html", key=f"html_{key}")
    c3.download_button("⬇️ Markdown", md, f"{rep['id']}.md", key=f"md_{key}")
    if saved_id:
        c4.caption(f"✅ Guardado no histórico (#{saved_id})")
    elif c4.button("💾 Guardar no histórico", key=f"save_{key}"):
        db.save_analysis("decisao", f"{rep['id']} · {lvl} · {rep['pedido']['descricao'][:120]}", md, rep, wid)
        st.success("Guardado em Relatórios & histórico.")


def dims_help():
    return "\n".join(f"- **{v['label']}** — {v['desc']}" for v in RISK_DIMENSIONS.values())
