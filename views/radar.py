import pandas as pd
import plotly.express as px
import streamlit as st

from core import collector, config, db
from core.countries import name
from core.sources import reliefweb
from core.sources.rss import SOURCE_GROUPS
from core.sources.topics import EVENT_CATEGORIES
from views.common import ai_panel, note, watchlist_selector
from core.help_texts import HELP

wl = watchlist_selector()
st.title("📡 Radar de informação (OSINT)")
note("Recolhe, para os países da watchlist, notícias dos <b>media globais</b> (GDELT, Google News), publicações de "
     "<b>governos</b>, <b>organizações multilaterais</b>, <b>think tanks</b> e <b>ONG</b>. Cada item é classificado "
     "por categoria geoeconómica, severidade e relevância para a empresa (IA Claude ou, sem chave, palavras-chave).")

with st.expander("⚙️ Recolha", expanded=True):
    c1, c2, c3 = st.columns(3)
    days = c1.slider("Janela (dias)", 1, 30, 7, help=HELP["rad_dias"])
    gd = c1.checkbox("GDELT (media globais, 65+ línguas)", True, help=HELP["rad_gdelt"])
    tone = c1.checkbox("Tom médio GDELT por país", True, help=HELP["rad_tone"])
    gen = c2.checkbox("Google News (EN)", True, help=HELP["rad_gen"])
    gpt = c2.checkbox("Google News (PT)", False, help=HELP["rad_gpt"])
    feeds = c2.checkbox("Feeds diretos (UN News, OMC)", True, help=HELP["rad_feeds"])
    rw = c2.checkbox("ReliefWeb (ONU/ONG)", reliefweb.enabled(), disabled=not reliefweb.enabled(),
                     help=HELP["rad_rw"])
    groups = c3.multiselect("Fontes institucionais", list(SOURCE_GROUPS), default=list(SOURCE_GROUPS),
                            format_func=lambda g: SOURCE_GROUPS[g]["label"], help=HELP["rad_grupos"])
    sel = st.multiselect("Países a recolher agora", wl.countries, default=wl.countries, format_func=name, help=HELP["rad_sel"])
    st.caption(f"Temas: {', '.join(wl.topics) or 'genéricos'} · ≈ {len(sel) * (6 + len(groups)) } pedidos; "
               "o GDELT limita a 1 pedido / 5 s, pelo que muitos países demoram alguns minutos.")
    b1, b2 = st.columns(2)
    if b1.button("🚀 Recolher agora", type="primary", disabled=not sel):
        bar = st.progress(0.0, "A iniciar…")
        opts = collector.CollectOptions(days=days, gdelt=gd, google_en=gen, google_pt=gpt, groups=groups,
                                        direct_feeds=feeds, reliefweb=rw, tone=tone)
        rep = collector.collect_news(sel, wl.topics, opts, lambda p, m: bar.progress(min(p, 1.0), m))
        with st.spinner("A classificar itens novos…"):
            n = collector.classify_pending(wl.countries, wl.company_profile)
        st.success(f"{rep['novos']} itens novos · {n} classificados.")
        if rep["erros"]:
            with st.expander(f"⚠️ {len(rep['erros'])} avisos de fontes"):
                st.write("\n".join(f"- {e}" for e in rep["erros"]))
    if b2.button("🏷️ Classificar pendentes"):
        with st.spinner("A classificar…"):
            st.success(f"{collector.classify_pending(wl.countries, wl.company_profile)} itens classificados "
                       f"({'Claude' if config.ai_enabled() else 'palavras-chave'}).")

arts = db.articles_df(wl.countries, days=60)
if arts.empty:
    st.info("Ainda sem itens. Execute a recolha.")
    st.stop()

f1, f2, f3, f4, f5 = st.columns(5)
fd = f1.slider("Últimos dias", 1, 60, 30, help=HELP["rad_fd"])
fs = f2.slider("Severidade mínima", 1, 5, 1, help=HELP["rad_fs"])
fc = f3.multiselect("Categorias", list(EVENT_CATEGORIES), format_func=EVENT_CATEGORIES.get, help=HELP["rad_fc"])
ft = f4.multiselect("Tipo de fonte", sorted(arts["source_type"].dropna().unique()), help=HELP["rad_ft"])
fn = f5.select_slider("Credibilidade mínima", options=[4, 3, 2, 1], value=4, format_func=lambda t: f"N{t}", help=HELP["rad_fn"])
q = st.text_input("🔎 Pesquisar no título/resumo", help=HELP["rad_q"])

d = arts.copy()
d["published"] = pd.to_datetime(d["published"])
cut = pd.Timestamp.now("UTC").tz_localize(None) - pd.Timedelta(days=fd)
d = d[(d["published"].isna()) | (d["published"] >= cut)]
d = d[d["severity"].fillna(1) >= fs]
if fc:
    d = d[d["category"].isin(fc)]
if ft:
    d = d[d["source_type"].isin(ft)]
d = d[d["tier"].fillna(4) <= fn]
if q:
    d = d[d["title"].str.contains(q, case=False, na=False) | d["summary"].str.contains(q, case=False, na=False)]

st.caption(f"{len(d)} itens")
show = pd.DataFrame({"Data": d["published"].dt.strftime("%Y-%m-%d"), "País": d["iso3"].map(name),
                     "Categoria": d["category"].map(EVENT_CATEGORIES), "Sev.": d["severity"], "Rel.": d["relevance"],
                     "Título": d["title"], "Resumo": d["summary"], "Fonte": d["source"],
                     "Nível": d["tier"].fillna(4).astype(int).map(lambda t: f"N{t}"), "Tipo": d["source_type"],
                     "Link": d["url"]})
st.dataframe(show, hide_index=True, width="stretch", height=460,
             column_config={"Link": st.column_config.LinkColumn("Link", display_text="abrir"),
                            "Sev.": st.column_config.ProgressColumn("Sev.", min_value=0, max_value=5, format="%d")})
st.download_button("⬇️ Exportar CSV", show.to_csv(index=False).encode("utf-8-sig"), "geopulse_radar.csv", "text/csv")

g1, g2 = st.columns(2)
if d["category"].notna().any():
    g1.plotly_chart(px.histogram(d.assign(cat=d["category"].map(EVENT_CATEGORIES)), y="cat",
                                 title="Itens por categoria").update_layout(yaxis_title=""), width="stretch")
g2.plotly_chart(px.histogram(d, x="source_type", color=d["iso3"].map(name), title="Itens por tipo de fonte"),
                width="stretch")

ai_panel("Radar de informação", show.head(60)[["Data", "País", "Categoria", "Sev.", "Título", "Fonte"]], wl, "radar")

with st.expander("🔗 Fontes complementares (consulta manual)"):
    st.markdown(f"""
- **InSnaps – Geopolitics & Conflict Monitor** — conflitos, sanções, diplomacia e comércio num mapa em tempo real: [{config.INSNAPS_URL}]({config.INSNAPS_URL}) *(sem API pública; consulta manual)*
- **ACLED** — dados de conflito e protestos geolocalizados (requer conta): https://acleddata.com
- **Crisis Group – CrisisWatch** — monitor mensal de conflitos: https://www.crisisgroup.org/crisiswatch
- **Índice GPR (Caldara & Iacoviello)**: https://www.matteoiacoviello.com/gpr.htm
- **Economic Policy Uncertainty**: https://www.policyuncertainty.com
- **Global Trade Alert** (medidas comerciais): https://www.globaltradealert.org
- **CEPII / IFE GeoDep** (dependências comerciais): https://ife.eco
- **OFAC / Mapa de sanções da UE**: https://sanctionssearch.ofac.treas.gov · https://www.sanctionsmap.eu
""")
