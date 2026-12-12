import pandas as pd
import plotly.express as px
import streamlit as st

from core import config, db
from core.countries import name
from core.engine import decision, doc_parser, report_render
from core.industries import INDUSTRIES, OPERATION_TYPES
from views import report_view
from views.common import guide, note, watchlist_selector
from core.help_texts import HELP

wl = watchlist_selector()
st.title("🗂️ Auditoria documental")
note("Carregue <b>qualquer ficheiro</b> — BOM, lista de fornecedores ou clientes, faturas, extratos de ERP, contratos, propostas, "
     "cadernos de encargos, fotografias de guias aduaneiras. O GeoPulse extrai países, códigos HS, moedas, Incoterms e cláusulas "
     "sensíveis, calcula concentrações (HHI, gatilho DiversifyEU > 50%), tria entidades em listas de sanções e o agente emite o relatório.")
guide("auditoria")

SAMPLES = {
    "BOM eletrónica (CSV)": ("BOM_unidade_iberica.csv", (
        "componente,hs,pais,fornecedor,valor\n"
        "PCB multicamada,8534.00,China,Shenzhen Circuit Tech,2460000\nPCB multicamada,8534.00,Taiwan,TW Circuits,540000\n"
        "Imanes NdFeB,8505.11,China,Baotou Rare Earth Co,1880000\nImanes NdFeB,8505.11,Japão,Shin-Etsu,120000\n"
        "Microcontroladores 28nm,8542.31,Taiwan,Foundry Taiwan,1300000\nMicrocontroladores 28nm,8542.31,Estados Unidos,US Semi,700000\n"
        "Conectores blindados,8536.69,Alemanha,Connect GmbH,840000\nConectores blindados,8536.69,Vietname,VN Connect,360000\n").encode()),
    "Contrato de exportação de duplo uso (TXT)": ("Minuta_exportacao_dual_use.txt", (
        "MINUTA CONTRATUAL DE FORNECIMENTO E LICENCIAMENTO TECNOLÓGICO\nPartes: Vendedor (sede UE, Portugal) e Comprador (consórcio industrial, Singapura e Emirados Árabes Unidos)\n"
        "Objeto: sistemas de ótica de precisão e software de calibração (duplo uso, Anexo I do Reg. (UE) 2021/821).\n"
        "4.2 Origem: o equipamento incorpora sensores e propriedade intelectual licenciados por subsidiária norte-americana, sujeitos à Foreign Direct Product Rule (FDPR).\n"
        "7.1 Pagamentos: em USD através de banco correspondente em Nova Iorque, 90 dias após embarque, Incoterm FCA Lisboa.\n"
        "9.4 Força maior: exclui alterações tarifárias unilaterais, embargos ou revogação de licenças como motivo de resolução sem penalização.\n"
        "12.1 Lei aplicável: lei inglesa; arbitragem em Singapura.\n").encode()),
}

c1, c2 = st.columns([2, 1])
up = c1.file_uploader("Ficheiro", type=["csv", "xlsx", "xls", "pdf", "docx", "txt", "md", "json", "xml", "png", "jpg", "jpeg", "webp"], help=HELP["aud_file"])
sample = c2.selectbox("…ou documento de exemplo", ["—"] + list(SAMPLES), help=HELP["aud_sample"])
pasted = st.text_area("…ou cole texto (contrato, e-mail, lista)", height=110, help=HELP["aud_paste"])

doc = None
if up is not None:
    doc = doc_parser.parse(up.getvalue(), up.name)
elif sample != "—":
    fn, data = SAMPLES[sample]
    doc = doc_parser.parse(data, fn)
elif pasted.strip():
    doc = doc_parser.parse(pasted.encode(), "texto_colado.txt")

if doc is None:
    st.stop()

st.subheader("Pré-análise automática")
f = doc.facts
m = st.columns(4)
m[0].metric("Países detetados", len(f["paises"]))
m[1].metric("Códigos HS", len(f["codigos_hs"]))
m[2].metric("Cláusulas sensíveis", len(f["clausulas"]))
m[3].metric("Tabelas lidas", len(doc.tables))
for w in doc.warnings:
    st.info(w)
c1, c2 = st.columns(2)
with c1:
    if f["paises"]:
        st.dataframe(pd.DataFrame([{"País": name(k), "ISO3": k, "Menções": v} for k, v in f["paises"].items()]),
                     hide_index=True, width="stretch")
    st.markdown(f"**HS:** {', '.join(f['codigos_hs']) or '—'}  \n**Moedas:** {', '.join(f['moedas']) or '—'}  \n"
                f"**Incoterms:** {', '.join(f['incoterms']) or '—'}  \n**Cláusulas:** {', '.join(f['clausulas']) or '—'}")
with c2:
    if doc.supply is not None:
        conc = doc_parser.concentration(doc.supply)
        st.dataframe(conc.assign(pais_principal=conc["pais_principal"].map(name)), hide_index=True, width="stretch",
                     column_config={"quota_principal": st.column_config.ProgressColumn("Quota principal", min_value=0, max_value=1, format="%.0f%%")})
        st.plotly_chart(px.bar(doc.supply.assign(país=doc.supply["pais"].map(name)), x="produto", y="valor", color="país",
                               title="Origem por produto"), width="stretch")
with st.expander("Conteúdo extraído"):
    st.text(doc.text[:8000] or "(conteúdo multimodal — será lido pelo Claude)")

st.subheader("Auditoria pelo agente")
with st.form("aud"):
    a1, a2 = st.columns(2)
    ik = list(INDUSTRIES)
    industria = a1.selectbox("Indústria", ik, index=ik.index(wl.industry) if getattr(wl, "industry", "") in ik else 0,
                             format_func=lambda k: INDUSTRIES[k]["label"], help=HELP["aud_industria"])
    ok = list(OPERATION_TYPES)
    operacao = a2.selectbox("Contexto da operação", ok, index=ok.index("contrato_fornecimento"), format_func=lambda k: OPERATION_TYPES[k]["label"], help=HELP["aud_operacao"])
    pergunta = st.text_input("Pergunta ou foco", "Identificar chokepoints, riscos de sanções/controlo de exportação, vulnerabilidades contratuais e plano de mitigação.", help=HELP["aud_pergunta"])
    nomes = st.text_input("Entidades a triar (separadas por ;)",
                          "; ".join(sorted(set(doc.supply["fornecedor"].dropna().astype(str)) - {""}))[:500] if doc.supply is not None else "", help=HELP["aud_nomes"])
    web = st.toggle("Pesquisa web", value=config.ai_enabled(), disabled=not config.ai_enabled(), help=HELP["web"])
    run = st.form_submit_button("🔬 Executar auditoria geoeconómica", type="primary")
if run:
    req = decision.DecisionRequest(descricao=f"Auditoria do documento '{doc.filename}': {pergunta}", industria=industria,
                                   operacao=operacao, sede=getattr(wl, "hq", "PRT") or "PRT",
                                   nomes_contrapartes=[n.strip() for n in nomes.split(";") if n.strip()],
                                   pesquisa_web=web, watchlist_id=wl.id)
    with st.status("A auditar…", expanded=True) as s:
        rep = decision.analyze(req, doc, lambda msg: st.write(msg))
        s.update(label=f"Relatório {rep['id']} pronto", state="complete")
    aid = db.save_analysis("decisao", f"{rep['id']} · {rep['nivel_alerta']} · auditoria {doc.filename}", report_render.to_markdown(rep), rep, wl.id)
    st.session_state["last_audit"] = (rep, aid)
if st.session_state.get("last_audit"):
    rep, aid = st.session_state["last_audit"]
    report_view.show(rep, wl.id, key="aud", saved_id=aid)
