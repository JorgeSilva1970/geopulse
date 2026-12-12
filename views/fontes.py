import pandas as pd
import plotly.express as px
import streamlit as st

from core import db
from core.credibility import TIER_LABELS
from core.directory import DIRECTORY
from views.common import note, watchlist_selector
from core.help_texts import HELP

wl = watchlist_selector()
st.title("📚 Fontes credíveis & rastreabilidade")
note("Todas as afirmações dos relatórios são ligadas a fontes classificadas pelo <b>motor de credibilidade</b>: "
     "N1 oficial/regulatório · N2 institucional/académico · N3 media de referência · N4 outra (só como sinal). "
     "A classificação é feita pelo domínio, no servidor — não pelo modelo de IA.")

d = pd.DataFrame(DIRECTORY)
d["nivel_label"] = d["nivel"].map(TIER_LABELS)
c1, c2, c3 = st.columns(3)
fj = c1.multiselect("Jurisdição", sorted(d["jurisdicao"].unique()), help=HELP["fon_jur"])
fc = c2.multiselect("Categoria", sorted(d["categoria"].unique()), help=HELP["fon_cat"])
fn = c3.multiselect("Nível", sorted(d["nivel"].unique()), format_func=TIER_LABELS.get, help=HELP["fon_niv"])
if fj:
    d = d[d["jurisdicao"].isin(fj)]
if fc:
    d = d[d["categoria"].isin(fc)]
if fn:
    d = d[d["nivel"].isin(fn)]
st.dataframe(d[["nome", "nivel_label", "categoria", "jurisdicao", "frequencia", "descricao", "uso", "url"]], hide_index=True,
             width="stretch", height=520, column_config={"url": st.column_config.LinkColumn("URL", display_text="aceder")})

st.subheader("Credibilidade do Radar desta watchlist (60 dias)")
a = db.articles_df(wl.countries, days=60)
if not a.empty:
    a["nível"] = a["tier"].fillna(4).astype(int).map(TIER_LABELS)
    st.plotly_chart(px.histogram(a, x="nível", color="source_type", title="Itens por nível de credibilidade"), width="stretch")
    top = a.groupby(["source", "nível"]).size().reset_index(name="itens").sort_values("itens", ascending=False).head(25)
    st.dataframe(top, hide_index=True, width="stretch")
else:
    st.caption("Sem itens recolhidos.")
