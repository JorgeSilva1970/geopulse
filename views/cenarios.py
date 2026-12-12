import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from core import config, context, db
from core.ai import agent
from core.analytics import scenarios as sc
from core.analytics.power import STRATEGIES
from views.common import note, watchlist_selector
from core.help_texts import HELP

wl = watchlist_selector()
st.title("🧩 Cenários & opções estratégicas")
note("Matriz 2×2 de cenários geoeconómicos (por omissão, os futuros do slide 86 de H. Sander), com probabilidades, "
     "impacto na empresa e indicadores de alerta. Depois, avalie as <b>opções</b> em cada cenário e escolha a mais "
     "<b>robusta</b> (valor esperado, pior caso e arrependimento mínimo).")

c1, c2 = st.columns(2)
xa = c1.text_input("Eixo X", sc.DEFAULT_AXES["x"][0], help=HELP["cen_x"])
ya = c2.text_input("Eixo Y", sc.DEFAULT_AXES["y"][0], help=HELP["cen_y"])

st.caption("ℹ️ " + HELP["cen_editor"])
key = f"scen_{wl.id}"
if key not in st.session_state:
    st.session_state[key] = pd.DataFrame([{"quadrante": f"X {'alto' if x else 'baixo'} / Y {'alto' if y else 'baixo'}",
                                           "nome": v["nome"], "descricao": v["descricao"], "prob": v["prob"],
                                           "impacto": v["impacto"]} for (x, y), v in sc.DEFAULT_SCENARIOS.items()])
scen = st.data_editor(st.session_state[key], width="stretch", hide_index=True, key=f"ed_{key}",
                      column_config={"prob": st.column_config.NumberColumn("Probabilidade", min_value=0.0, max_value=1.0, step=0.05, help="0–1; as probabilidades são normalizadas para somar 1."),
                                     "impacto": st.column_config.NumberColumn("Impacto na empresa (−10…+10)", min_value=-10, max_value=10, help="−10 muito negativo … +10 muito positivo."),
                                     "descricao": st.column_config.TextColumn("Descrição", width="large")})
st.session_state[key] = scen
ev, sd = sc.expected_impact(scen)
m1, m2, m3 = st.columns(3)
m1.metric("Impacto esperado", f"{ev:+.1f}")
m2.metric("Dispersão (desvio-padrão)", f"{sd:.1f}")
m3.metric("Soma das probabilidades", f"{scen['prob'].sum():.2f}", help="É renormalizada para 1 no cálculo.")

pos = {"X alto / Y baixo": (1, -1), "X alto / Y alto": (1, 1), "X baixo / Y baixo": (-1, -1), "X baixo / Y alto": (-1, 1)}
fig = go.Figure()
for r in scen.itertuples():
    x, y = pos.get(r.quadrante, (0, 0))
    fig.add_scatter(x=[x * 0.5], y=[y * 0.5], mode="markers+text", text=[f"<b>{r.nome}</b><br>p={r.prob:.0%} · impacto {r.impacto:+}"],
                    textposition="middle center", marker=dict(size=40 + 160 * r.prob, opacity=0.35,
                                                              color="#e76f51" if r.impacto < 0 else "#2a9d8f"), showlegend=False)
fig.add_hline(y=0, line_color="#888")
fig.add_vline(x=0, line_color="#888")
fig.update_layout(height=480, xaxis=dict(range=[-1, 1], title=xa, showticklabels=False),
                  yaxis=dict(range=[-1, 1], title=ya, showticklabels=False))
st.plotly_chart(fig, width="stretch")

with st.expander("🚦 Indicadores de alerta precoce sugeridos"):
    for r in scen.itertuples():
        st.markdown(f"**{r.nome}**: " + "; ".join(sc.EARLY_WARNINGS.get(r.nome, ["defina indicadores próprios"])))

st.subheader("Opções × cenários (−10…+10)", help=HELP["cen_opts"])
okey = f"opts_{wl.id}"
names = list(scen["nome"])
if okey not in st.session_state or list(st.session_state[okey].columns[1:]) != names:
    st.session_state[okey] = pd.DataFrame([{"opcao": v[0], **{n: 0 for n in names}} for v in STRATEGIES.values()])
mat = st.data_editor(st.session_state[okey], num_rows="dynamic", width="stretch", hide_index=True, key=f"ed_{okey}")
st.session_state[okey] = mat
mat = mat.dropna(subset=["opcao"])
if not mat.empty:
    scores = {(r["opcao"], n): float(r[n] or 0) for _, r in mat.iterrows() for n in names}
    rob = sc.robustness_matrix(list(mat["opcao"]), names, scores, dict(zip(scen["nome"], scen["prob"])))
    st.dataframe(rob.round(2), width="stretch")
    st.plotly_chart(px.imshow(rob[names], text_auto=True, color_continuous_scale="RdYlGn", zmin=-10, zmax=10,
                              aspect="auto", title="Desempenho das opções por cenário"), width="stretch")
    st.success(f"Opção mais robusta (menor arrependimento máximo): **{rob.index[0]}**")

    content = ("### Cenários\n" + scen.to_markdown(index=False) + f"\n\nImpacto esperado {ev:+.1f} (dp {sd:.1f})\n\n"
               "### Robustez das opções\n" + rob.round(2).to_markdown())
    b1, b2 = st.columns(2)
    if b1.button("💾 Guardar cenários"):
        db.save_analysis("cenarios", "Cenários & opções", content, {"cenarios": scen.to_dict("records")}, wl.id)
        st.success("Guardado.")
    if b2.button("🤖 Pedir ao agente narrativas e opções", disabled=not config.ai_enabled()):
        with st.spinner("O agente está a construir as narrativas…"):
            try:
                out = agent.complete(
                    "CONTEXTO:\n" + context.build(wl, max_articles=30) + "\n\nANÁLISE DE CENÁRIOS:\n" + content +
                    "\n\nPara cada cenário escreve: narrativa (5–7 frases) aplicada a estes países e a esta empresa; "
                    "sinais que indicariam que estamos a entrar nele; impacto em custos, receitas e cadeia de "
                    "abastecimento; resposta recomendada. Depois critica as pontuações da matriz opções × cenários, "
                    "propõe opções adicionais e recomenda uma estratégia robusta com 'no-regret moves'.", max_tokens=6000)
                st.session_state["scen_ai"] = out
            except Exception as exc:  # noqa: BLE001
                st.error(str(exc))
    if st.session_state.get("scen_ai"):
        st.markdown(st.session_state["scen_ai"])
        if st.button("💾 Guardar narrativas"):
            db.save_analysis("cenarios", "Narrativas de cenários (IA)", st.session_state["scen_ai"], wid=wl.id)
            st.success("Guardado.")
