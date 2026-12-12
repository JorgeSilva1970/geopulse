"""Componentes partilhados da interface."""
from __future__ import annotations

import hmac

import pandas as pd
import streamlit as st

from core import config, db
from core.ai import agent
from core.help_texts import HELP

CSS = """
<style>
.block-container{padding-top:1.6rem}
.gp-kpi{background:linear-gradient(135deg,#0f2a44,#1d4a73);color:#fff;border-radius:14px;padding:14px 18px}
.gp-kpi h3{margin:0;font-size:.82rem;font-weight:500;opacity:.85}
.gp-kpi p{margin:2px 0 0;font-size:1.7rem;font-weight:700}
.gp-note{background:#f4f7fb;border-left:4px solid #e4572e;padding:10px 14px;border-radius:6px;font-size:.92rem}
</style>
"""


def setup():
    st.markdown(CSS, unsafe_allow_html=True)


def check_password() -> bool:
    if not config.APP_PASSWORD:
        return True
    if st.session_state.get("auth_ok"):
        return True
    st.title("🔒 GeoPulse")
    pwd = st.text_input("Palavra-passe", type="password", help=HELP["password"])
    if pwd and hmac.compare_digest(pwd, config.APP_PASSWORD):
        st.session_state["auth_ok"] = True
        st.rerun()
    elif pwd:
        st.error("Palavra-passe incorreta.")
    return False


def watchlist_selector():
    """Seletor de watchlist na barra lateral; devolve a watchlist ativa."""
    wls = db.list_watchlists()
    if not wls:
        db.ensure_demo_watchlist()
        wls = db.list_watchlists()
    ids = [w.id for w in wls]
    current = st.session_state.get("wl_id", ids[0])
    if current not in ids:
        current = ids[0]
    with st.sidebar:
        st.markdown("### 🌐 Watchlist ativa")
        wid = st.selectbox("Conjunto de países", ids, index=ids.index(current),
                           format_func=lambda i: next(w.name for w in wls if w.id == i), label_visibility="collapsed", help=HELP["watchlist_sel"])
        st.session_state["wl_id"] = wid
        st.caption(f"BD: {db.db_kind()} · IA: {'✅ Claude' if config.ai_enabled() else '⚠️ sem chave'}")
    return db.get_watchlist(wid)


def kpi(label: str, value: str):
    st.markdown(f"<div class='gp-kpi'><h3>{label}</h3><p>{value}</p></div>", unsafe_allow_html=True)


def note(text: str):
    st.markdown(f"<div class='gp-note'>{text}</div>", unsafe_allow_html=True)


def ai_panel(module: str, data, wl, key: str):
    """Caixa 'Interpretação IA' presente em cada módulo."""
    with st.expander("🤖 Interpretação pelo agente GeoPulse", expanded=False):
        if not config.ai_enabled():
            st.info("Defina ANTHROPIC_API_KEY para obter interpretação automática.")
            return
        if st.button("Interpretar resultados", key=f"ai_{key}"):
            text = data.to_markdown(index=False) if isinstance(data, pd.DataFrame) else str(data)
            with st.spinner("A analisar…"):
                try:
                    st.session_state[f"ai_out_{key}"] = agent.interpret(module, text, wl.company_profile)
                except Exception as exc:  # noqa: BLE001
                    st.error(f"Erro na API: {exc}")
        out = st.session_state.get(f"ai_out_{key}")
        if out:
            st.markdown(out)
            if st.button("💾 Guardar interpretação", key=f"save_{key}"):
                db.save_analysis(key, f"Interpretação — {module}", out, wid=wl.id)
                st.success("Guardado em Relatórios.")


def guide(page: str):
    """Caixa 'ℹ️ Como preencher esta página' (textos em core/help_texts.GUIDES)."""

    from core.help_texts import GUIDES

    if page in GUIDES:
        with st.expander("ℹ️ Como preencher esta página", expanded=False):
            st.markdown(GUIDES[page])
            st.caption("Passe o rato sobre o ícone ❓ ao lado de cada campo para ver a legenda detalhada.")
