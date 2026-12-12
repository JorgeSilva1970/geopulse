import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from core import collector, db
from core.analytics.risk_index import DEFAULT_WEIGHTS, LABELS, band
from core.help_texts import HELP
from core.countries import name
from views.common import ai_panel, note, watchlist_selector

wl = watchlist_selector()
st.title("🧭 Índice GeoPulse de risco")
note("Índice composto 0–100 por país, com pesos ajustáveis. O <b>risco para a empresa</b> combina o risco-país "
     "com a exposição registada (√(risco × exposição)). Cada cálculo fica guardado para análise temporal.")

with st.sidebar:
    st.markdown("### Pesos do índice")
    w = {k: st.slider(LABELS[k], 0.0, 1.0, v, 0.05, help=HELP["risk_w"]) for k, v in DEFAULT_WEIGHTS.items()}

df = collector.compute_risk(wl, w)
df["país"] = df["iso3"].map(name)
df["nível"] = df["score"].map(band)

if df["score"].isna().all():
    st.warning("Sem dados suficientes. Atualize os Indicadores e recolha notícias no Radar.")
    st.stop()

c1, c2 = st.columns([1, 4])
if c1.button("💾 Guardar snapshot", type="primary"):
    db.save_risk_snapshot(wl.id, df.dropna(subset=["score"]))
    st.success("Snapshot guardado (Relatórios & histórico).")
c2.caption("Cobertura = fração de componentes com dados disponíveis para o país.")

comps = [c for c in DEFAULT_WEIGHTS if c in df]
show = df[["país", "score", "nível", "company_risk", "exposicao_pct", "cobertura"] + comps].sort_values("score", ascending=False)
st.dataframe(show.rename(columns={"score": "Risco país", "company_risk": "Risco p/ empresa", "exposicao_pct": "Exposição %",
                                  **LABELS}).round(1), hide_index=True, width="stretch")

a, b = st.columns(2)
long = df.melt(id_vars="país", value_vars=comps, var_name="componente", value_name="valor")
long["componente"] = long["componente"].map(LABELS)
a.plotly_chart(px.bar(long, x="valor", y="país", color="componente", orientation="h", barmode="group",
                      title="Decomposição por componente"), width="stretch")

if df["company_risk"].notna().any():
    fig = px.scatter(df, x="exposicao_pct", y="score", size=df["company_risk"].fillna(1).clip(lower=1), text="país",
                     color="company_risk", color_continuous_scale="OrRd", range_y=[0, 100],
                     labels={"exposicao_pct": "Exposição da empresa (%)", "score": "Risco país"},
                     title="Matriz risco-país × exposição")
    fig.add_hline(y=55, line_dash="dot")
    fig.update_traces(textposition="top center")
    b.plotly_chart(fig, width="stretch")
else:
    b.info("Registe a exposição da empresa (Watchlist) para obter o risco para a empresa.")

hist = db.risk_history(wl.id)
if not hist.empty and hist["taken_at"].nunique() > 1:
    st.subheader("Passado vs. atual")
    first, lastt = hist["taken_at"].min(), hist["taken_at"].max()
    p = hist[hist["taken_at"] == first].set_index("iso3")["score"]
    c = hist[hist["taken_at"] == lastt].set_index("iso3")["score"]
    delta = (c - p).dropna().sort_values()
    fig = go.Figure(go.Bar(x=delta.values, y=[name(i) for i in delta.index], orientation="h",
                           marker_color=["#2a9d8f" if v < 0 else "#e76f51" for v in delta.values]))
    fig.update_layout(title=f"Variação do risco {first:%d/%m/%Y} → {lastt:%d/%m/%Y}")
    st.plotly_chart(fig, width="stretch")

ai_panel("Índice GeoPulse de risco", show.round(1), wl, "risco")
