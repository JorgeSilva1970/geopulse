from datetime import date

import streamlit as st

from core import config, context, db, reports
from core.ai import agent
from core.countries import name
from views.common import note, watchlist_selector
from core.help_texts import HELP

wl = watchlist_selector()
st.title("🤖 Agente GeoPulse")
note("O agente (Claude) recebe o contexto da watchlist — eventos classificados, índice de risco, exposição, "
     "dependências, poder e cenários guardados — e produz <b>briefings estratégicos</b> com riscos críticos, "
     "<b>alternativas de decisão</b>, recomendação e indicadores de alerta. Pode ainda pesquisar na web em tempo real.")

if not config.ai_enabled():
    st.error("Defina a variável de ambiente ANTHROPIC_API_KEY (no Render: Environment) para ativar o agente.")
    st.stop()

with st.sidebar:
    st.markdown("### Opções do agente")
    web = st.toggle("Pesquisa web em tempo real", value=True,
                    help=HELP["ag_web"])
    days = st.slider("Janela de eventos (dias)", 3, 60, 21, help=HELP["ag_days"])
    focus_c = st.multiselect("Focar países", wl.countries, format_func=name, help=HELP["ag_focus_c"])

tab_b, tab_c = st.tabs(["📋 Briefing estratégico", "💬 Conversa com o agente"])

def ctx():
    extra = {"FOCO EM PAÍSES": ", ".join(name(c) for c in focus_c)} if focus_c else None
    return context.build(wl, extra=extra, days=days)

with tab_b:
    focus = st.text_area("Pergunta de decisão / foco", placeholder="Ex.: Devemos transferir 30% das compras de ímanes "
                         "de terras raras da China para o Japão/Vietname nos próximos 12 meses? Qual o impacto das "
                         "novas medidas DiversifyEU/ReadyEU?", help=HELP["ag_focus"])
    with st.expander("Ver contexto enviado ao agente"):
        st.text(ctx()[:15000])
    if st.button("🧠 Gerar briefing", type="primary"):
        with st.spinner("O agente está a analisar (pode demorar 1–2 min com pesquisa web)…"):
            try:
                scope = ", ".join(name(c) for c in (focus_c or wl.countries))
                st.session_state["briefing"] = agent.briefing(ctx(), wl.name, scope, focus, web_search=web)
            except Exception as exc:  # noqa: BLE001
                st.error(f"Erro na API: {exc}")
    b = st.session_state.get("briefing")
    if b:
        st.markdown(b)
        title = f"Briefing GeoPulse — {wl.name} — {date.today():%Y-%m-%d}"
        c1, c2, c3 = st.columns(3)
        if c1.button("💾 Guardar briefing"):
            db.save_analysis("briefing", title, b, {"foco": focus, "web": web}, wl.id)
            st.success("Guardado em Relatórios.")
        c2.download_button("⬇️ HTML (imprimir → PDF)", reports.to_html(b, title), f"{title}.html", "text/html")
        c3.download_button("⬇️ Markdown", b, f"{title}.md", "text/markdown")

with tab_c:
    hk = f"chat_{wl.id}"
    st.session_state.setdefault(hk, [])
    for m in st.session_state[hk]:
        with st.chat_message(m["role"]):
            st.markdown(m["content"])
    if prompt := st.chat_input("Pergunte ao GeoPulse (ex.: 'Que alternativas temos se os EUA subirem as tarifas para 25%?')"):
        st.session_state[hk].append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)
        with st.chat_message("assistant"):
            try:
                answer = st.write_stream(agent.stream_chat(st.session_state[hk][-12:], ctx(), web))
            except Exception as exc:  # noqa: BLE001
                answer = f"⚠️ Erro na API: {exc}"
                st.error(answer)
        st.session_state[hk].append({"role": "assistant", "content": answer if isinstance(answer, str) else str(answer)})
    c1, c2 = st.columns(2)
    if st.session_state[hk] and c1.button("💾 Guardar conversa"):
        txt = "\n\n".join(f"**{'Gestor' if m['role'] == 'user' else 'GeoPulse'}:** {m['content']}" for m in st.session_state[hk])
        db.save_analysis("chat", f"Conversa — {wl.name} — {date.today():%Y-%m-%d}", txt, wid=wl.id)
        st.success("Guardada.")
    if st.session_state[hk] and c2.button("🧹 Limpar conversa"):
        st.session_state[hk] = []
        st.rerun()
