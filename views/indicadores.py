import pandas as pd
import plotly.express as px
import streamlit as st

from core import collector, db
from core.countries import name
from core.sources import gpr, worldbank
from views.common import ai_panel, note, watchlist_selector
from core.help_texts import HELP

wl = watchlist_selector()
st.title("📈 Indicadores país")
note("Indicadores estruturais do <b>Banco Mundial</b> (macro e Worldwide Governance Indicators) e o "
     "<b>Índice de Risco Geopolítico</b> por país de Caldara & Iacoviello. Guardados na base de dados (cache).")

age = db.indicators_age_hours(wl.countries)
c1, c2 = st.columns([1, 3])
if c1.button("🔄 Atualizar indicadores", type="primary"):
    with st.spinner("A obter dados do Banco Mundial e GPR…"):
        errs = collector.refresh_indicators(wl.countries)
    st.success("Indicadores atualizados.")
    if errs:
        with st.expander("Avisos"):
            st.write("\n".join(f"- {e}" for e in errs))
    age = 0
c2.caption("Última atualização: " + ("nunca" if age is None else f"há {age:.0f} h"))

ind = db.indicators_df(wl.countries)
if ind.empty:
    st.info("Sem indicadores. Clique em Atualizar.")
    st.stop()

wb = ind[ind["code"].isin(worldbank.INDICATORS)]
wide = worldbank.latest(wb)
if not wide.empty:
    st.subheader("Último valor disponível")
    t = wide.copy()
    t.index = t.index.map(name)
    t.columns = [worldbank.INDICATORS[c][0] for c in t.columns]
    st.dataframe(t.round(2), width="stretch")

    st.subheader("Comparação")
    code = st.selectbox("Indicador", list(worldbank.INDICATORS), format_func=lambda c: worldbank.INDICATORS[c][0], help=HELP["ind_code"])
    s = wb[wb["code"] == code].copy()
    if not s.empty:
        s["ano"] = pd.to_numeric(s["period"])
        s["país"] = s["iso3"].map(name)
        st.plotly_chart(px.line(s.sort_values("ano"), x="ano", y="value", color="país", markers=True,
                                labels={"value": worldbank.INDICATORS[code][0]}), width="stretch")

    wgi = [c for c in ("wgi_pv", "wgi_rl", "wgi_rq", "wgi_cc", "wgi_ge", "wgi_va") if c in wide]
    if wgi:
        st.subheader("Perfil de governação (WGI, −2,5 a +2,5)")
        r = wide[wgi].reset_index().melt(id_vars="iso3", var_name="dim", value_name="v")
        r["dim"] = r["dim"].map(lambda c: worldbank.INDICATORS[c][0].replace(" (WGI)", ""))
        r["país"] = r["iso3"].map(name)
        fig = px.line_polar(r, r="v", theta="dim", color="país", line_close=True, range_r=[-2.5, 2.5])
        st.plotly_chart(fig, width="stretch")

g = ind[ind["code"] == "gpr"].copy()
if not g.empty:
    st.subheader("Risco geopolítico (GPR) por país")
    g["data"] = pd.to_datetime(g["period"])
    g["país"] = g["iso3"].map(name)
    st.plotly_chart(px.line(g.sort_values("data"), x="data", y="value", color="país"), width="stretch")
    pct = gpr.percentile_latest(ind)
    st.caption("Percentil do último valor face à história do país: " +
               ", ".join(f"{name(k)} {v:.0f}" for k, v in pct.sort_values(ascending=False).items()))
else:
    st.caption("GPR disponível para ~44 países (inclui PRT, ESP, DEU, CHN, USA, RUS, TWN, BRA, IND, TUR…).")

ai_panel("Indicadores país", wide.round(2).reset_index() if not wide.empty else "sem dados", wl, "indicadores")
