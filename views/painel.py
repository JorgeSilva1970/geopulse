import pandas as pd
import plotly.express as px
import streamlit as st

from core import db
from core.analytics.risk_index import band
from core.countries import name
from core.sources.topics import EVENT_CATEGORIES
from core import alerts as alerts_mod
from views.common import kpi, note, watchlist_selector

wl = watchlist_selector()
st.title("📊 Painel executivo")
st.caption(f"Watchlist: **{wl.name}** · {len(wl.countries)} países · atualizada {wl.updated_at:%d/%m/%Y}")

# --- barra de indicadores globais (FRED GEPU, GPR global)
glob = db.indicators_df(["WLD"])
if not glob.empty:
    tk = st.columns(4)
    for i, (code, lbl) in enumerate((("gepucurrent", "Incerteza política global (GEPU)"), ("gpr", "Risco geopolítico global (GPR)"))):
        g = glob[glob["code"] == code].sort_values("period")
        if len(g) >= 2:
            last, prev = g["value"].iloc[-1], g["value"].iloc[-2]
            tk[i].metric(f"{lbl} · {g['period'].iloc[-1]}", f"{last:,.0f}", f"{100 * (last / prev - 1):+.1f}%", delta_color="inverse")
    al = alerts_mod.alerts_df(wl.id)
    tk[2].metric("Alertas novos", int((al["estado"] == "novo").sum()) if not al.empty else 0)
    dec = db.list_analyses(wl.id, "decisao", limit=50)
    tk[3].metric("Decisões analisadas", len(dec))

arts = db.articles_df(wl.countries, days=30)
hist = db.risk_history(wl.id)
last = hist[hist["taken_at"] == hist["taken_at"].max()] if not hist.empty else pd.DataFrame()

c1, c2, c3, c4 = st.columns(4)
with c1:
    kpi("Países vigiados", str(len(wl.countries)))
with c2:
    kpi("Itens recolhidos (30 d)", f"{len(arts):,}".replace(",", " "))
with c3:
    crit = int((arts["severity"] >= 4).sum()) if not arts.empty else 0
    kpi("Eventos críticos (sev ≥ 4)", str(crit))
with c4:
    kpi("Risco médio GeoPulse", f"{last['score'].mean():.0f}" if not last.empty else "—")

if arts.empty and last.empty:
    note("Primeiros passos: <b>1)</b> configure países e exposição em <i>Watchlist & exposição</i>; "
         "<b>2)</b> recolha informação em <i>Radar</i>; <b>3)</b> atualize <i>Indicadores país</i>; "
         "<b>4)</b> calcule o <i>Índice GeoPulse</i>; <b>5)</b> peça um briefing ao <i>Agente GeoPulse</i>.")

st.markdown("")
left, right = st.columns([1, 1])
with left:
    st.subheader("Mapa de risco")
    if not last.empty:
        m = last.copy()
        m["país"] = m["iso3"].map(name)
        fig = px.choropleth(m, locations="iso3", color="score", hover_name="país", range_color=(0, 100),
                            color_continuous_scale=["#2a9d8f", "#e9c46a", "#f4a261", "#e76f51", "#9b2226"],
                            labels={"score": "Risco"})
        fig.update_layout(margin=dict(l=0, r=0, t=0, b=0), height=380,
                          geo=dict(showframe=False, projection_type="natural earth"))
        st.plotly_chart(fig, width="stretch")
    else:
        st.info("Calcule o Índice GeoPulse para ver o mapa.")
with right:
    st.subheader("Ranking")
    if not last.empty:
        t = last.sort_values("company_risk" if last["company_risk"].notna().any() else "score", ascending=False)
        st.dataframe(pd.DataFrame({"País": t["iso3"].map(name), "Risco país": pd.to_numeric(t["score"], errors="coerce").round(0),
                                   "Risco empresa": pd.to_numeric(t["company_risk"], errors="coerce").round(0), "Nível": t["score"].map(band)}),
                     hide_index=True, width="stretch", height=380,
                     column_config={"Risco país": st.column_config.NumberColumn(width="small"),
                                    "Risco empresa": st.column_config.NumberColumn(width="small")})

st.subheader("🚨 Eventos mais críticos (últimos 30 dias)")
if not arts.empty:
    top = arts.dropna(subset=["severity"]).sort_values(["severity", "relevance", "published"], ascending=False).head(15)
    for r in top.itertuples():
        dt = pd.to_datetime(r.published).strftime("%d/%m") if pd.notna(r.published) else ""
        st.markdown(f"**{'🔴' if r.severity >= 4 else '🟠' if r.severity == 3 else '🟡'} {name(r.iso3) if r.iso3 else ''}"
                    f" · {EVENT_CATEGORIES.get(r.category, '—')}** · {dt} — [{r.title}]({r.url}) "
                    f"<span style='color:#6b7785'>({r.source})</span>" +
                    (f"<br><span style='color:#445'>{r.summary}</span>" if r.summary else ""), unsafe_allow_html=True)
    c = arts.dropna(subset=["category"]).groupby(["iso3", "category"]).size().reset_index(name="n")
    if not c.empty:
        c["categoria"] = c["category"].map(EVENT_CATEGORIES)
        c["país"] = c["iso3"].map(name)
        st.plotly_chart(px.bar(c, x="país", y="n", color="categoria", title="Eventos por país e categoria"),
                        width="stretch")
else:
    st.info("Sem eventos recolhidos. Vá ao Radar de informação.")

if not hist.empty and hist["taken_at"].nunique() > 1:
    st.subheader("Evolução do risco")
    h = hist.copy()
    h["país"] = h["iso3"].map(name)
    st.plotly_chart(px.line(h, x="taken_at", y="score", color="país", markers=True), width="stretch")

st.subheader("🎯 Últimas decisões analisadas")
dec = db.list_analyses(wl.id, "decisao", limit=8)
if dec:
    st.dataframe(pd.DataFrame([{"Data": a.created_at.strftime("%Y-%m-%d %H:%M"), "Relatório": a.title,
                                "Decisão": (a.payload or {}).get("decisao_recomendada"),
                                "Score": (a.payload or {}).get("score_final")} for a in dec]), hide_index=True, width="stretch")
else:
    st.caption("Ainda não há decisões. Use o Simulador de decisão.")
