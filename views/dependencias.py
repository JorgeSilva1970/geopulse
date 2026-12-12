
import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

from core import db, templates
from core.analytics import dependencies as dep
from core.countries import GROUPS, label, name, options
from views.common import guide, ai_panel, note, watchlist_selector
from core.help_texts import HELP

wl = watchlist_selector()
st.title("🔗 Dependências & chokepoints")
note("Aplica os critérios <b>GeoDep</b> (C1 concentração dos fornecedores, C2 concentração mundial, "
     "C3 não-substituibilidade, C4 persistência) e simula o <b>poder de estrangulamento</b>: a perda cresce de forma "
     "<b>não-linear</b> com a quota controlada e a falta de substitutos (elasticidade σ).")
guide("dependencias")

with st.sidebar:
    sigma = st.slider("Elasticidade de substituição σ", 1.1, 10.0, 3.0, 0.1,
                      help=HELP["dep_sigma"])

tab_i, tab_e, tab_c = st.tabs(["📥 Dependências de importação", "📤 Dependências de exportação", "✂️ Simular corte"])

def load(sheet: str, key: str) -> pd.DataFrame:
    up = st.file_uploader(f"Carregar {sheet} (xlsx/csv)", type=["xlsx", "csv"], key=f"up_{key}", help=HELP["dep_file"])
    if up is not None:
        try:
            st.session_state[key] = templates.read_upload(up, sheet)
        except Exception as exc:  # noqa: BLE001
            st.error(f"Erro: {exc}")
    if key not in st.session_state:
        st.session_state[key] = pd.DataFrame(templates.SHEETS[sheet]["example"], columns=templates.SHEETS[sheet]["cols"])
    st.caption("ℹ️ " + HELP["dep_editor"].split("\n")[0])
    return st.data_editor(st.session_state[key], num_rows="dynamic", width="stretch", key=f"ed_{key}",
                          column_config={"pais": st.column_config.SelectboxColumn("país (ISO3)", options=options(), help="Código ISO3 do país (PRT, CHN, USA…)."),
                                         "valor": st.column_config.NumberColumn("valor", help="Valor anual em €."),
                                         "hhi_mundial": st.column_config.NumberColumn("hhi_mundial", help="C2: concentração das exportações mundiais do produto (0–1). >0,4 = concentrado."),
                                         "racio_imp_exp": st.column_config.NumberColumn("racio_imp_exp", help="C3: importações ÷ exportações do produto pelo seu país. >1 = não substituível internamente."),
                                         "produto": st.column_config.TextColumn("produto", help="Produto ou componente (idealmente com código HS).")})

with tab_i:
    st.download_button("⬇️ Modelos (ZIP)", templates.templates_zip(), "GeoPulse_modelos.zip", "application/zip", key="zip1")
    imp = load("Dependencias_Import", "dep_imp")
    res = dep.import_dependencies(imp) if not imp.empty else pd.DataFrame()
    if not res.empty:
        show = res.assign(principal_fornecedor=res["principal_fornecedor"].map(name))
        st.dataframe(show.style.format({"valor_total": "{:,.0f}", "quota_principal": "{:.0%}", "hhi_fornecedores": "{:.2f}",
                                        "hhi_mundial": "{:.2f}", "racio_imp_exp": "{:.2f}"}, na_rep="n.d."),
                     hide_index=True, width="stretch")
        fig = px.scatter(res, x="hhi_fornecedores", y="quota_principal", size="valor_total", color="estado", text="produto",
                         labels={"hhi_fornecedores": "HHI fornecedores (C1)", "quota_principal": "Quota do principal fornecedor"},
                         title="Mapa de concentração")
        fig.add_vline(x=0.4, line_dash="dot", annotation_text="limiar 0,4")
        st.plotly_chart(fig, width="stretch")
        cc = dep.country_concentration(imp.assign(valor=pd.to_numeric(imp["valor"], errors="coerce")))
        st.plotly_chart(px.choropleth(cc, locations="pais", color="quota", hover_name=cc["pais"].map(name),
                                      color_continuous_scale="Reds", title="Origem das importações (quota)")
                        .update_layout(height=350, margin=dict(l=0, r=0, t=40, b=0)), width="stretch")
        if st.button("💾 Guardar análise de dependências"):
            db.save_analysis("dependencias", "Dependências de importação", show.to_markdown(index=False),
                             res.to_dict("records"), wl.id)
            st.success("Guardado — o agente IA passa a considerar esta análise.")
        ai_panel("Dependências de importação (GeoDep)", show, wl, "dep_imp")

with tab_e:
    exp = load("Dependencias_Export", "dep_exp")
    rese = dep.export_dependencies(exp) if not exp.empty else pd.DataFrame()
    if not rese.empty:
        st.dataframe(rese.assign(principal_destino=rese["principal_destino"].map(name))
                     .style.format({"valor_total": "{:,.0f}", "quota_principal": "{:.0%}", "hhi_destinos": "{:.2f}"}),
                     hide_index=True, width="stretch")
        st.caption("Dependências de exportação tornam a empresa vulnerável a boicotes e tarifas no mercado de destino.")

with tab_c:
    st.markdown("#### Calculadora de chokepoint (ω, σ)")
    PRE = {"Terras raras (China)": (0.90, 1.4), "Litografia EUV (ASML)": (0.95, 1.3), "Rede financeira USD": (0.82, 2.2),
           "Petróleo bruto": (0.25, 8.5)}
    pcols = st.columns(len(PRE))
    for i, (k, (w0, s0)) in enumerate(PRE.items()):
        if pcols[i].button(f"{k}\nω={w0:.0%} · σ={s0}", key=f"pre{i}"):
            st.session_state["ck_w"], st.session_state["ck_s"] = w0, s0
    st.caption("Calibrações ilustrativas — ajuste aos seus dados.")
    k1, k2 = st.columns(2)
    st.session_state.setdefault("ck_w", 0.85)
    st.session_state.setdefault("ck_s", 1.8)
    w = k1.slider("ω — quota controlada pelo país/fornecedor dominante", 0.05, 0.98, step=0.01, key="ck_w", help=HELP["ck_w"])
    sg = k2.slider("σ — substituibilidade", 1.1, 10.0, step=0.1, key="ck_s", help=HELP["ck_s"])
    inc = dep.chokepoint_cost_increase(w, sg)
    inc10 = dep.chokepoint_cost_increase(max(w - 0.10, 0), sg)
    m1, m2, m3 = st.columns(3)
    m1.metric("Aumento do custo num corte", ">1000%" if inc > 10 else f"{100 * inc:.0f}%")
    m2.metric("Diversificar −10 p.p. reduz o dano em", f"{100 * (inc - inc10) / inc:.0f}%" if inc > 0 else "—")
    m3.metric("Gatilho DiversifyEU (>50%)", "ATIVO" if w > 0.5 else "abaixo do limiar")
    st.markdown("#### Curva de perda não-linear")
    st.plotly_chart(px.line(dep.loss_curve((1.5, sg, 8)), x="quota_controlada", y="aumento_custo_pct", color="sigma",
                            labels={"quota_controlada": "Quota controlada pelo país que corta", "aumento_custo_pct":
                                    "Aumento do custo efetivo do input (%)"}).update_yaxes(range=[0, 500])
                    .add_vline(x=0.5, line_dash="dot", annotation_text="DiversifyEU 50%")
                    .add_scatter(x=[w], y=[min(100 * inc, 500)], mode="markers", marker=dict(size=14, color="#e4572e"), name="posição atual"),
                    width="stretch")
    grp = st.selectbox("Corte por coligação pré-definida (opcional)", ["—"] + list(GROUPS), help=HELP["cut_grp"])
    pre = GROUPS.get(grp, ["CHN"])
    who = st.multiselect("Países que cortam o abastecimento", options(), default=pre, format_func=label, help=HELP["cut_who"])
    if "dep_imp" in st.session_state and who:
        base = st.session_state["dep_imp"].copy()
        base["valor"] = pd.to_numeric(base["valor"], errors="coerce").fillna(0)
        cut = dep.country_cutoff(base, who, sigma)
        cut["aumento_custo_pct"] = cut["aumento_custo_pct"].replace(np.inf, np.nan)
        st.dataframe(cut.style.format({"quota_perdida": "{:.0%}", "valor_exposto": "{:,.0f}",
                                       "aumento_custo_pct": "{:.0f}%"}, na_rep="∞ (sem substitutos)"),
                     hide_index=True, width="stretch")
        tot = base["valor"].sum()
        exposed = cut["valor_exposto"].sum()
        st.metric("Valor de compras exposto", f"{exposed:,.0f} €", f"{exposed / tot:.0%} do total" if tot else None,
                  delta_color="inverse")
        ai_panel("Simulação de corte de abastecimento (chokepoint)",
                 cut.assign(paises=", ".join(who), sigma=sigma), wl, "dep_cut")
