import streamlit as st

from core import config, db
from core.countries import GROUPS, label, options
from core.engine import decision, doc_parser, report_render
from core.industries import ACTIVITIES, INDUSTRIES, OPERATION_TYPES, URGENCY, default_sigma
from views import report_view
from views.common import guide, note, watchlist_selector
from core.help_texts import HELP

wl = watchlist_selector()
st.title("🎯 Simulador de decisão — Agente GeoPulse")
note("Descreva uma decisão — <b>compra, venda, investimento, contrato, rota, pagamento, parceria, contratação…</b> — "
     "em qualquer indústria e área de gestão. O agente cruza chokepoints, risco-país, eventos do Radar, sanções, "
     "stress-test de margem e pesquisa atual, e emite um <b>Relatório de Alerta, Sugestão e Decisão Justificada</b> "
     "com fontes referenciadas por nível de credibilidade.")
guide("decisao")

PRESETS = {
    "Terras raras da China (automóvel)": dict(industria="automovel", atividades=["compras", "supply_chain"], operacao="compra_importacao",
        contrapartes=["CHN"], urgencia="critica", omega=0.85, valor=2_500_000, hs="8505.11, 2846.90",
        desc="Renovar o contrato anual de importação de ímanes permanentes NdFeB e óxidos de terras raras da China, que representam 85% do consumo da nossa linha europeia. Há sinais de restrições chinesas à exportação em retaliação a tarifas ocidentais."),
    "Exportar maquinaria para os EUA (secção 301/232)": dict(industria="metalomecanica", atividades=["comercial", "compliance"], operacao="venda_exportacao",
        contrapartes=["USA"], urgencia="tatica", omega=None, valor=6_000_000, hs="8479.89",
        desc="Exportar maquinaria industrial fabricada na UE que incorpora 22% de PCBs de origem chinesa. Risco de tarifas, escrutínio de regras de origem e revisão do acordo UE-EUA."),
    "Nearshoring no México (IDE)": dict(industria="automovel", atividades=["estrategia", "producao"], operacao="ide_expansao",
        contrapartes=["MEX", "USA"], urgencia="estrutural", omega=None, valor=45_000_000, hs="",
        desc="Investir 45 M€ numa unidade de montagem no norte do México para abastecer os EUA via USMCA, com fornecedores asiáticos Tier-2. Avaliar revisão do USMCA, regras de origem e custos afundados."),
    "Pagamentos fora do USD na Ásia (finanças)": dict(industria="banca_seguros", atividades=["financas", "compliance"], operacao="pagamentos_financas",
        contrapartes=["IND", "VNM", "SGP"], urgencia="tatica", omega=None, valor=None, hs="",
        desc="Liquidar transações industriais na Ásia em EUR e moedas locais fora da compensação em USD para reduzir a exposição a sanções secundárias."),
    "APIs farmacêuticos da Índia (saúde)": dict(industria="farmaceutico", atividades=["compras", "compliance"], operacao="contrato_fornecimento",
        contrapartes=["IND", "CHN"], urgencia="tatica", omega=0.7, valor=3_000_000, hs="2941.10",
        desc="Contrato plurianual de fornecimento de princípios ativos (antibióticos) de um fabricante indiano que depende de intermediários chineses."),
    "Alojar dados de clientes numa cloud dos EUA (software)": dict(industria="software_ia", atividades=["tecnologia", "juridico"], operacao="dados_cloud_id",
        contrapartes=["USA"], urgencia="tatica", omega=0.9, valor=None, hs="",
        desc="Migrar dados de clientes europeus e workloads de IA para um hyperscaler norte-americano; avaliar AI Act, GDPR, Data Act e risco de controlos à exportação de computação."),
    "Fertilizantes para a campanha agrícola (agroalimentar)": dict(industria="agroalimentar", atividades=["compras"], operacao="compra_importacao",
        contrapartes=["MAR", "RUS", "EGY"], urgencia="critica", omega=0.55, valor=1_200_000, hs="3102, 3104",
        desc="Comprar fertilizantes azotados e potássicos para a próxima campanha; avaliar sanções, tarifas UE sobre fertilizantes russos e alternativas."),
    "Entrada no mercado da Índia (retalho/consumo)": dict(industria="retalho_consumo", atividades=["comercial", "estrategia"], operacao="entrada_mercado",
        contrapartes=["IND"], urgencia="estrutural", omega=None, valor=5_000_000, hs="",
        desc="Abrir operação comercial na Índia aproveitando o acordo UE-Índia; avaliar tarifas, regras de IDE no retalho e risco cambial."),
}

pc = st.columns([3, 1])
preset = pc[0].selectbox("Cenário rápido (opcional)", ["—"] + list(PRESETS), help=HELP["preset"])
if pc[1].button("Carregar cenário", disabled=preset == "—"):
    st.session_state["dec_preset"] = PRESETS[preset]
    st.rerun()
P = st.session_state.get("dec_preset", {})

with st.form("decisao"):
    c1, c2, c3 = st.columns(3)
    ind_keys = list(INDUSTRIES)
    ind_default = P.get("industria") or (wl.industry if getattr(wl, "industry", "") in INDUSTRIES else ind_keys[0])
    industria = c1.selectbox("Indústria", ind_keys, index=ind_keys.index(ind_default), format_func=lambda k: INDUSTRIES[k]["label"], help=HELP["industria"])
    atividades = c2.multiselect("Áreas de gestão envolvidas", list(ACTIVITIES), default=P.get("atividades") or (wl.activities or [])[:3],
                                format_func=lambda k: ACTIVITIES[k]["label"], help=HELP["atividades"])
    op_keys = list(OPERATION_TYPES)
    operacao = c3.selectbox("Tipo de operação", op_keys, index=op_keys.index(P.get("operacao", "compra_importacao")),
                            format_func=lambda k: OPERATION_TYPES[k]["label"], help=HELP["operacao"])
    c4, c5, c6 = st.columns(3)
    sede = c4.selectbox("Sede da organização", options(), index=options().index(getattr(wl, "hq", None) or "PRT"), format_func=label, help=HELP["sede"])
    grp = c5.selectbox("Bloco contraparte (opcional)", ["—"] + list(GROUPS), help=HELP["bloco"])
    contrapartes = c5.multiselect("Países contraparte (origem/destino/trânsito)", options(),
                                  default=P.get("contrapartes", []) + (GROUPS.get(grp, []) if grp != "—" else []), format_func=label, help=HELP["contrapartes"])
    urg_keys = list(URGENCY)
    urgencia = c6.selectbox("Horizonte / urgência", urg_keys, index=urg_keys.index(P.get("urgencia", "tatica")), format_func=URGENCY.get, help=HELP["urgencia"])
    descricao = st.text_area("Descrição da decisão (produto, códigos HS, quotas, rota, contraparte, tecnologia, montantes…)",
                             value=P.get("desc", ""), height=120, help=HELP["descricao"])
    c7, c8, c9, c10 = st.columns(4)
    valor = c7.number_input("Valor da operação (€)", min_value=0.0, value=float(P.get("valor") or 0), step=100_000.0, help=HELP["valor"])
    omega_on = c8.checkbox("Conheço a quota dominante (ω)", value=P.get("omega") is not None, help=HELP["omega_on"])
    omega = c8.slider("ω — quota do país/fornecedor dominante", 0.0, 1.0, float(P.get("omega") or 0.5), 0.01, disabled=not omega_on, help=HELP["omega"])
    sigma = c9.slider("σ — substituibilidade", 1.1, 10.0, float(default_sigma(industria)), 0.1,
                      help=HELP["sigma"])
    hs = c10.text_input("Códigos HS/TARIC", value=P.get("hs", getattr(wl, "hs_codes", "") or ""), help=HELP["hs"])
    nomes = st.text_input("Entidades a triar em listas de sanções (separadas por ;)", placeholder="Ex.: Fornecedor X Ltd; Banco Y", help=HELP["nomes"])
    ficheiro = st.file_uploader("Anexar documento (opcional): contrato, BOM, faturas, proposta, fotografia de guia…",
                                type=["csv", "xlsx", "xls", "pdf", "docx", "txt", "md", "json", "xml", "png", "jpg", "jpeg", "webp"], help=HELP["anexo"])
    web = st.toggle("Pesquisa web em tempo real", value=config.ai_enabled(), disabled=not config.ai_enabled(), help=HELP["web"])
    go_btn = st.form_submit_button("⚡ Analisar com o agente GeoPulse", type="primary")

if not config.ai_enabled():
    st.info("Sem ANTHROPIC_API_KEY: o relatório é produzido pelo motor analítico local (sem pesquisa web).")

if go_btn:
    if not descricao.strip():
        st.error("Descreva a decisão.")
        st.stop()
    doc = doc_parser.parse(ficheiro.getvalue(), ficheiro.name) if ficheiro else None
    req = decision.DecisionRequest(descricao=descricao, industria=industria, atividades=atividades, operacao=operacao, sede=sede,
                                   contrapartes=contrapartes, nomes_contrapartes=[n.strip() for n in nomes.split(";") if n.strip()],
                                   urgencia=urgencia, valor_eur=valor or None, omega=omega if omega_on else None, sigma=sigma,
                                   codigos_hs=hs, pesquisa_web=web, watchlist_id=wl.id)
    with st.status("O agente está a analisar…", expanded=True) as status:
        rep = decision.analyze(req, doc, lambda m: st.write(m))
        status.update(label=f"Relatório {rep['id']} pronto", state="complete")
    aid = db.save_analysis("decisao", f"{rep['id']} · {rep['nivel_alerta']} · {descricao[:120]}", report_render.to_markdown(rep), rep, wl.id)
    st.session_state["last_decision"] = (rep, aid)

if st.session_state.get("last_decision"):
    rep, aid = st.session_state["last_decision"]
    st.divider()
    report_view.show(rep, wl.id, key="dec", saved_id=aid)
