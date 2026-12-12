import pandas as pd
import streamlit as st

from core import collector, db
from core.sources import sanctions
from views.common import guide, note, watchlist_selector
from core.help_texts import HELP

wl = watchlist_selector()
st.title("🛡️ Triagem de contrapartes (sanções)")
note("Triagem <b>indicativa</b> de fornecedores, clientes, bancos, navios ou pessoas contra as listas públicas: "
     "<b>OFAC SDN</b> e não-SDN (EUA) e <b>UK Sanctions List</b> (fonte única do Reino Unido desde 28/01/2026). "
     "Com <code>OPENSANCTIONS_API_KEY</code> inclui UE, ONU e dezenas de outras listas. "
     "Uma correspondência exige verificação manual — não substitui o processo de compliance.")
guide("triagem")

meta = db.sanctions_meta()
c1, c2 = st.columns([3, 1])
c1.write(meta or "Listas ainda não carregadas.")
if c2.button("🔄 Atualizar listas"):
    with st.spinner("A descarregar listas oficiais…"):
        n, errs = collector.refresh_sanctions()
    st.success(f"{n} registos carregados.")
    for e in errs:
        st.warning(e)
    st.rerun()

names_txt = st.text_area("Entidades (uma por linha)", height=140, placeholder="Fornecedor X Ltd\nBanco Y\nNavio Z", help=HELP["tri_nomes"])
up = st.file_uploader("…ou carregar lista (CSV/XLSX com coluna de nomes)", type=["csv", "xlsx"], help=HELP["tri_file"])
names = [n.strip() for n in names_txt.splitlines() if n.strip()]
if up is not None:
    df = pd.read_excel(up) if up.name.endswith("xlsx") else pd.read_csv(up, sep=None, engine="python")
    col = st.selectbox("Coluna com os nomes", list(df.columns), help=HELP["tri_col"])
    names += df[col].dropna().astype(str).tolist()
thr = st.slider("Limiar de semelhança", 70, 100, 88, help=HELP["tri_thr"])
if st.button("Triar", type="primary", disabled=not names):
    hits = sanctions.screen(names, db.sanctions_df(), thr)
    try:
        hits = pd.concat([hits, sanctions.opensanctions_match(names)], ignore_index=True)
    except Exception as exc:  # noqa: BLE001
        st.warning(f"OpenSanctions: {exc}")
    st.metric("Entidades triadas", len(names))
    if hits.empty:
        st.success("Sem correspondências acima do limiar nas listas carregadas.")
    else:
        st.error(f"{hits['consulta'].nunique()} entidades com possíveis correspondências.")
        st.dataframe(hits, hide_index=True, width="stretch",
                     column_config={"score": st.column_config.ProgressColumn("Semelhança", min_value=0, max_value=100)})
    out = pd.DataFrame({"entidade": names}).merge(hits.groupby("consulta")["score"].max().rename("melhor_score"),
                                                   left_on="entidade", right_index=True, how="left")
    out["resultado"] = out["melhor_score"].map(lambda v: "⚠️ verificar" if pd.notna(v) else "sem correspondência")
    st.download_button("⬇️ Relatório de triagem (CSV)", out.to_csv(index=False).encode("utf-8-sig"), "triagem_sancoes.csv")
    db.save_analysis("triagem", f"Triagem de {len(names)} entidades", out.to_markdown(index=False),
                     {"listas": meta, "resultado": out.astype(str).to_dict("records")}, wl.id)
