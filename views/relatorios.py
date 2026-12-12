import plotly.express as px
import streamlit as st

from core import db, reports
from core.countries import name
from views.common import watchlist_selector
from core.help_texts import HELP

wl = watchlist_selector()
st.title("📑 Relatórios & histórico")

kinds = {"": "Todos", "decisao": "Relatórios de decisão", "briefing": "Briefings", "stress": "Stress-tests", "triagem": "Triagens", "cenarios": "Cenários", "dependencias": "Dependências", "poder": "Poder",
         "jogo": "Teoria dos jogos", "chat": "Conversas"}
k = st.selectbox("Tipo", list(kinds), format_func=kinds.get, help=HELP["rel_tipo"])
items = db.list_analyses(wl.id, k or None)
if not items:
    st.info("Ainda não há análises guardadas para esta watchlist.")
for a in items:
    with st.expander(f"{a.created_at:%Y-%m-%d %H:%M} · {kinds.get(a.kind, a.kind)} · {a.title}"):
        st.markdown(a.content)
        c1, c2, c3 = st.columns(3)
        if a.kind == "decisao" and a.payload:
            from core.pdf_report import build as build_pdf

            c3.download_button("⬇️ PDF", build_pdf(a.payload), f"{a.title[:40]}.pdf", "application/pdf", key=f"p{a.id}")
        c1.download_button("⬇️ HTML", reports.to_html(a.content, a.title), f"{a.title}.html", "text/html", key=f"h{a.id}")
        c2.download_button("⬇️ Markdown", a.content, f"{a.title}.md", key=f"m{a.id}")
        if st.button("🗑️ Apagar", key=f"d{a.id}"):
            db.delete_analysis(a.id)
            st.rerun()

st.subheader("Evolução do Índice GeoPulse")
hist = db.risk_history(wl.id)
if hist.empty:
    st.caption("Guarde snapshots na página Índice GeoPulse (ou ative o cron job diário).")
else:
    hist["país"] = hist["iso3"].map(name)
    metric = st.radio("Métrica", ["score", "company_risk"], horizontal=True,
                      format_func={"score": "Risco país", "company_risk": "Risco para a empresa"}.get, help=HELP["rel_metric"])
    st.plotly_chart(px.line(hist, x="taken_at", y=metric, color="país", markers=True), width="stretch")
    st.download_button("⬇️ Histórico CSV", hist.to_csv(index=False).encode("utf-8-sig"), "geopulse_historico.csv")
