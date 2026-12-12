import pandas as pd
import plotly.express as px
import streamlit as st

from core import db, templates
from core.countries import GROUPS, SECTORS, TOPICS, label, name, options, to_iso3
from core.industries import ACTIVITIES, INDUSTRIES
from views.common import guide, note, watchlist_selector
from core.help_texts import HELP

wl = watchlist_selector()
st.title("🌍 Watchlist & exposição da empresa")
note("A watchlist é o <b>conjunto de países previamente selecionado</b> sobre o qual o GeoPulse recolhe informação "
     "(media, governos, organizações multilaterais, ONG e think tanks) e que o agente IA analisa. "
     "A exposição da empresa transforma o risco-país em <b>risco para a empresa</b>.")
guide("watchlist")

tab1, tab2, tab3 = st.tabs(["✏️ Editar watchlist", "➕ Nova watchlist", "💼 Exposição da empresa"])

def editor(prefix: str, base=None):  # noqa: C901
    nm = st.text_input("Nome", value=base.name if base else "", key=f"{prefix}_name", help=HELP["wl_nome"])
    grp = st.multiselect("Adicionar grupos pré-definidos", list(GROUPS), key=f"{prefix}_grp", help=HELP["wl_grupos"])
    pre = list(dict.fromkeys((base.countries if base else []) + [c for g in grp for c in GROUPS[g]]))
    ctr = st.multiselect("Países", options(), default=[c for c in pre if c in options()], format_func=label,
                         key=f"{prefix}_ctr_{len(pre)}", help=HELP["wl_paises"])
    c1, c2 = st.columns(2)
    sec = c1.multiselect("Setores da empresa", SECTORS, default=[s for s in (base.sectors if base else []) if s in SECTORS],
                         key=f"{prefix}_sec", help=HELP["wl_setores"])
    extra_t = [t for t in (base.topics if base else []) if t not in TOPICS]
    top = c2.multiselect("Temas a vigiar", TOPICS + extra_t, default=base.topics if base else [], key=f"{prefix}_top", help=HELP["wl_temas"])
    custom = c2.text_input("Temas adicionais (separados por vírgula, idealmente em inglês)", key=f"{prefix}_custom", help=HELP["wl_custom"])
    c3, c4, c5 = st.columns(3)
    ik = list(INDUSTRIES)
    ind = c3.selectbox("Indústria principal", ik, index=ik.index(base.industry) if base and base.industry in ik else 0,
                       format_func=lambda k: INDUSTRIES[k]["label"], key=f"{prefix}_ind", help=HELP["wl_ind"])
    hq = c4.selectbox("Sede", options(), index=options().index(base.hq if base and base.hq else "PRT"), format_func=label, key=f"{prefix}_hq", help=HELP["wl_hq"])
    acts = c5.multiselect("Áreas de gestão a apoiar", list(ACTIVITIES), default=[a for a in (base.activities if base else []) or [] if a in ACTIVITIES],
                          format_func=lambda k: ACTIVITIES[k]["label"], key=f"{prefix}_act", help=HELP["wl_acts"])
    c6, c7 = st.columns([3, 1])
    hs = c6.text_input("Códigos HS/TARIC críticos (separados por vírgula)", value=base.hs_codes if base else "", key=f"{prefix}_hs", help=HELP["wl_hs"])
    thr = c7.slider("Severidade mínima de alerta", 2, 5, int(base.alert_threshold or 4) if base else 4, key=f"{prefix}_thr", help=HELP["wl_thr"])
    prof = st.text_area("Perfil da empresa (atividade, mercados, fornecedores críticos, restrições)",
                        value=base.company_profile if base else "", height=110, key=f"{prefix}_prof", help=HELP["wl_perfil"])
    topics = top + [t.strip() for t in custom.split(",") if t.strip()]
    extra = {"industry": ind, "hq": hq, "activities": acts, "hs_codes": hs, "alert_threshold": thr}
    return nm, ctr, sec, topics, prof, extra

with tab1:
    nm, ctr, sec, top, prof, extra = editor("ed", wl)
    a, b = st.columns([1, 5])
    if a.button("💾 Guardar", type="primary"):
        if not nm or not ctr:
            st.error("Indique nome e pelo menos um país.")
        else:
            db.save_watchlist(nm, ctr, sec, top, prof, wid=wl.id, **extra)
            st.success("Watchlist atualizada.")
            st.rerun()
    if b.button("🗑️ Apagar watchlist"):
        db.delete_watchlist(wl.id)
        st.session_state.pop("wl_id", None)
        st.rerun()
    if ctr:
        st.plotly_chart(px.choropleth(pd.DataFrame({"iso3": ctr, "país": [name(c) for c in ctr], "v": 1}),
                                      locations="iso3", color="v", hover_name="país",
                                      color_continuous_scale=["#1d4a73", "#1d4a73"]).update_layout(
            coloraxis_showscale=False, height=330, margin=dict(l=0, r=0, t=0, b=0)), width="stretch")

with tab2:
    nm2, ctr2, sec2, top2, prof2, extra2 = editor("new")
    if st.button("Criar watchlist", type="primary"):
        if not nm2 or not ctr2:
            st.error("Indique nome e pelo menos um país.")
        else:
            st.session_state["wl_id"] = db.save_watchlist(nm2, ctr2, sec2, top2, prof2, **extra2)
            st.success("Criada.")
            st.rerun()

with tab3:
    st.markdown("Registe a exposição por país (fornecedores, clientes, ativos, pessoas, logística). "
                "Pode editar diretamente ou carregar o modelo Excel/CSV.")
    st.download_button("⬇️ Modelos em branco (ZIP, 1.ª folha = instruções)", templates.templates_zip(),
                       "GeoPulse_modelos.zip", "application/zip")
    up = st.file_uploader("Carregar Exposicao_Paises (xlsx/csv)", type=["xlsx", "csv"], help=HELP["exp_file"])
    exp = db.get_exposures(wl.id)
    if up is not None:
        try:
            d = templates.read_upload(up, "Exposicao_Paises").rename(columns={"pais": "iso3"})
            d["iso3"] = d["iso3"].map(lambda v: to_iso3(str(v)) or str(v))
            exp = d.reindex(columns=["iso3", "tipo", "valor", "nota"])
            st.success(f"{len(exp)} linhas lidas — reveja e guarde.")
        except Exception as exc:  # noqa: BLE001
            st.error(f"Erro a ler ficheiro: {exc}")
    if exp.empty:
        exp = pd.DataFrame({"iso3": wl.countries, "tipo": "fornecedores", "valor": 0.0, "nota": ""})
    edited = st.data_editor(exp, num_rows="dynamic", width="stretch", column_config={
        "iso3": st.column_config.SelectboxColumn("País (ISO3)", options=options(), help="País onde existe a exposição."),
        "tipo": st.column_config.SelectboxColumn("Tipo", options=["fornecedores", "clientes", "ativos", "pessoas", "logística"],
                                              help="fornecedores = compras · clientes = vendas · ativos = fábricas/filiais · pessoas = colaboradores · logística = rotas/armazéns"),
        "valor": st.column_config.NumberColumn("Valor (€)", min_value=0, format="%.0f", help=HELP["exp_editor"])})
    if st.button("💾 Guardar exposição", type="primary"):
        db.replace_exposures(wl.id, edited)
        st.success("Exposição guardada.")
    e = edited.dropna(subset=["iso3"])
    if not e.empty and e["valor"].sum() > 0:
        e = e.assign(país=e["iso3"].map(name))
        st.plotly_chart(px.treemap(e, path=["tipo", "país"], values="valor", title="Estrutura da exposição"),
                        width="stretch")
        outside = sorted(set(e["iso3"]) - set(wl.countries))
        if outside:
            st.warning("Países com exposição fora da watchlist: " + ", ".join(name(c) for c in outside))
