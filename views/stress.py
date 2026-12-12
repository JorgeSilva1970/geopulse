import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from core import db
from core.engine import stress
from core.industries import INDUSTRIES, default_sigma
from views.common import guide, ai_panel, note, watchlist_selector
from core.help_texts import HELP

wl = watchlist_selector()
st.title("🧪 Stress-test de decisão (advogado do diabo)")
note("Antes de aprovar uma compra, venda ou investimento, compare <b>Base</b>, <b>Choque moderado</b> e <b>Rutura severa</b> "
     "e veja o impacto no EBIT. Os choques são editáveis; o corte de abastecimento usa a curva não-linear de chokepoint "
     "(e assume que a empresa para a produção dependente se substituir for mais caro).")
guide("stress")

c1, c2, c3 = st.columns(3)
with c1:
    st.markdown("**Empresa**")
    receita = st.number_input("Receita anual (€)", 0.0, value=10_000_000.0, step=500_000.0, help=HELP["receita"])
    margem = st.slider("Margem EBIT", 0.0, 0.5, 0.10, 0.01, help=HELP["margem_ebit"])
    mat = st.slider("Materiais / receita", 0.0, 0.9, 0.45, 0.01, help=HELP["materiais"])
    cm = st.slider("Margem de contribuição", 0.0, 0.9, 0.35, 0.01, help=HELP["margem_contrib"])
with c2:
    st.markdown("**Exposição**")
    s_in = st.slider("Quota dos inputs do país/bloco afetado", 0.0, 1.0, 0.60, 0.01, help=HELP["s_in"])
    s_out = st.slider("Quota das vendas para o mercado afetado", 0.0, 1.0, 0.20, 0.01, help=HELP["s_out"])
    ik = list(INDUSTRIES)
    ind = st.selectbox("Indústria (σ por omissão)", ik, index=ik.index(wl.industry) if getattr(wl, "industry", "") in ik else 0,
                       format_func=lambda k: INDUSTRIES[k]["label"], help=HELP["stress_ind"])
    sigma = st.slider("σ — substituibilidade", 1.05, 10.0, default_sigma(ind), 0.05, help=HELP["sigma"])
with c3:
    st.markdown("**Comportamento**")
    rp_in = st.slider("Repasse de custos ao cliente", 0.0, 1.0, 0.30, 0.05, help=HELP["repasse_in"])
    rp_out = st.slider("Repasse da tarifa de exportação ao preço", 0.0, 1.0, 0.50, 0.05, help=HELP["repasse_out"])
    eps = st.slider("Elasticidade da procura", 0.0, 5.0, 1.5, 0.1, help=HELP["elasticidade"])
    kc = st.slider("Custo de capital", 0.0, 0.25, 0.08, 0.01, help=HELP["custo_capital"])

st.markdown("**Choques (editáveis)**", help=HELP["choques"])
base = pd.DataFrame([s.__dict__ for s in stress.default_shocks()])
sh = st.data_editor(base, hide_index=True, num_rows="dynamic", width="stretch", column_config={
    "tarifa_import": st.column_config.NumberColumn(format="%.2f", help="Tarifa sobre as importações do país afetado (0,25 = 25%)."),
    "tarifa_export": st.column_config.NumberColumn(format="%.2f", help="Tarifa sobre as suas exportações para o mercado afetado."),
    "atraso_dias": st.column_config.NumberColumn(help="Atraso logístico médio em dias (stock adicional a financiar)."),
    "perda_vendas_pct": st.column_config.NumberColumn(format="%.2f", help="Vendas perdidas por rutura (0,04 = 4% da receita)."),
    "pagamentos_bloqueados": st.column_config.NumberColumn(format="%.2f", help="Fração das vendas ao mercado com pagamentos retidos."),
    "meses_bloqueio": st.column_config.NumberColumn(help="Duração do bloqueio de pagamentos, em meses."),
    "corte_abastecimento": st.column_config.CheckboxColumn(help="Corte total pelo país afetado (curva não-linear de chokepoint).")})
shocks = [stress.Shock(**{k: (bool(v) if k == "corte_abastecimento" else v) for k, v in r.items()})
          for r in sh.dropna(subset=["nome"]).to_dict("records")]
inp = stress.StressInput(receita=receita, margem_ebit=margem, materiais_pct=mat, margem_contribuicao=cm, quota_input_pais=s_in,
                         quota_vendas_pais=s_out, repasse_import=rp_in, repasse_export=rp_out, elasticidade_procura=eps,
                         sigma=sigma, custo_capital=kc, choques=shocks)
res = stress.run(inp)

st.dataframe(res.style.format({c: "{:,.0f}" for c in res.columns if c not in ("cenario", "margem_ebit", "variacao_ebit_pct")}
                              | {"margem_ebit": "{:.1%}", "variacao_ebit_pct": "{:.0%}"}), hide_index=True, width="stretch")
comp = ["tarifas_import", "corte_abastecimento", "tarifas_export_preco", "tarifas_export_volume", "stock_atraso", "vendas_perdidas", "custo_financeiro"]
fig = go.Figure()
for ccol in comp:
    fig.add_bar(name=ccol.replace("_", " "), x=res["cenario"], y=res[ccol])
fig.update_layout(barmode="stack", title="Decomposição do impacto no EBIT (€)", height=380)
a, b = st.columns(2)
a.plotly_chart(fig, width="stretch")
scen = b.selectbox("Sensibilidade do cenário", list(res["cenario"]), index=min(1, len(res) - 1), help=HELP["tornado_cen"])
tor = stress.tornado(inp, scen)
f2 = go.Figure()
f2.add_bar(y=tor["parametro"], x=tor["baixo"], orientation="h", name="−25%", marker_color="#2a9d8f")
f2.add_bar(y=tor["parametro"], x=tor["alto"], orientation="h", name="+25%", marker_color="#e76f51")
f2.update_layout(barmode="overlay", title=f"Tornado — Δ EBIT ({scen})", height=380)
b.plotly_chart(f2, width="stretch")

if st.button("💾 Guardar stress-test"):
    db.save_analysis("stress", "Stress-test de decisão", res.round(2).to_markdown(index=False), res.to_dict("records"), wl.id)
    st.success("Guardado.")
ai_panel("Stress-test de decisão", res.round(0), wl, "stress")
