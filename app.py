"""GeoPulse — inteligência geoeconómica para decisões de gestão.

Executar localmente:  streamlit run app.py
"""
import streamlit as st

from core import config, db

st.set_page_config(page_title=f"{config.APP_NAME} · Geoeconomia", page_icon="🌐", layout="wide",
                   initial_sidebar_state="expanded")

from views.common import check_password, setup  # noqa: E402

setup()
if not check_password():
    st.stop()

db.engine()
db.ensure_demo_watchlist()

pages = {
    "Visão geral": [
        st.Page("views/painel.py", title="Painel executivo", icon="📊", default=True),
        st.Page("views/watchlist.py", title="Watchlist, perfil & exposição", icon="🌍"),
        st.Page("views/alertas.py", title="Alertas executivos", icon="🚨"),
    ],
    "Decisão (agente IA)": [
        st.Page("views/decisao.py", title="Simulador de decisão", icon="🎯"),
        st.Page("views/auditoria.py", title="Auditoria documental", icon="🗂️"),
        st.Page("views/stress.py", title="Stress-test de margem", icon="🧪"),
        st.Page("views/triagem.py", title="Triagem de sanções", icon="🛡️"),
    ],
    "Inteligência": [
        st.Page("views/radar.py", title="Radar de informação", icon="📡"),
        st.Page("views/indicadores.py", title="Indicadores país", icon="📈"),
        st.Page("views/risco.py", title="Índice GeoPulse", icon="🧭"),
    ],
    "Análise estratégica": [
        st.Page("views/dependencias.py", title="Dependências & chokepoints", icon="🔗"),
        st.Page("views/poder.py", title="Poder: ameaça vs incentivo", icon="⚖️"),
        st.Page("views/cenarios.py", title="Cenários & opções", icon="🧩"),
        st.Page("views/jogos.py", title="Teoria dos jogos", icon="♟️"),
    ],
    "Briefings & conhecimento": [
        st.Page("views/agente.py", title="Briefing & conversa (IA)", icon="🤖"),
        st.Page("views/relatorios.py", title="Relatórios & histórico", icon="📑"),
        st.Page("views/fontes.py", title="Fontes credíveis", icon="🔎"),
        st.Page("views/metodologia.py", title="Metodologia", icon="📚"),
    ],
}

with st.sidebar:
    st.markdown(f"## 🌐 {config.APP_NAME}")
    st.caption(config.APP_TAGLINE)

st.navigation(pages).run()
