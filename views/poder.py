import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from core import db
from core.analytics import power
from core.countries import label, options
from views.common import ai_panel, note, watchlist_selector
from core.help_texts import HELP

wl = watchlist_selector()
st.title("⚖️ Poder geoeconómico: ameaça vs. incentivo")
note("Para cada ator (país/bloco), avalie de 0 a 10 o que a empresa <b>perde se recusar</b> (ameaça) e o que "
     "<b>ganha ou mantém se cumprir</b> (incentivo) em cada dimensão. O poder do ator é a diferença que consegue "
     "criar entre ambos (Clayton, Maggiori & Schreger). A resiliência (alternativas, coligações) reduz-no.")

default_actors = [c for c in ("USA", "CHN") if c in options()] + [c for c in wl.countries if c not in ("USA", "CHN")][:2]
actors = st.multiselect("Atores a avaliar", options() + ["EU_BLOCK"], default=default_actors,
                        format_func=lambda c: "União Europeia (bloco)" if c == "EU_BLOCK" else label(c), help=HELP["pod_atores"])

st.markdown("##### Pesos das dimensões para a empresa")
cols = st.columns(len(power.DIMENSIONS))
weights = {d: cols[i].number_input(lbl.split(" (")[0], 0.0, 5.0, 1.0, 0.5, key=f"w_{d}", help=HELP["pod_peso"] + "\n\n" + lbl)
           for i, (d, lbl) in enumerate(power.DIMENSIONS.items())}

key = f"power_{wl.id}"
template = pd.DataFrame(0, index=actors, columns=[f"{d}_{t}" for d in power.DIMENSIONS for t in ("ameaca", "incentivo")])
if key in st.session_state:
    template.update(st.session_state[key].reindex(index=actors))
st.markdown("##### Avaliação (0–10)", help=HELP["pod_editor"])
scores = st.data_editor(template, width="stretch", key=f"ed_{key}",
                        column_config={c: st.column_config.NumberColumn(c.replace("_", " "), min_value=0, max_value=10, step=1,
                                                                       help=("Perda se RECUSAR (0–10)" if c.endswith("ameaca") else "Ganho/manutenção se CUMPRIR (0–10)"))
                                       for c in template.columns})
st.session_state[key] = scores

st.markdown("##### Resiliência (0 = nenhuma alternativa, 1 = totalmente neutralizado)")
rc = st.columns(max(1, len(actors)))
res = {a: rc[i].slider(label(a) if a != "EU_BLOCK" else "UE", 0.0, 1.0, 0.2, 0.05, key=f"r_{a}", help=HELP["pod_res"])
       for i, a in enumerate(actors)}

if actors:
    tab = power.leverage_table(scores, weights, res)
    tab["ator"] = tab["ator"].map(lambda a: "UE" if a == "EU_BLOCK" else label(a))
    st.dataframe(tab.round(2), hide_index=True, width="stretch")
    fig = go.Figure()
    fig.add_bar(name="Ameaça (perda se recusa)", x=tab["ator"], y=tab["ameaca"], marker_color="#e76f51")
    fig.add_bar(name="Incentivo (ganho se cumpre)", x=tab["ator"], y=tab["incentivo"], marker_color="#2a9d8f")
    fig.add_scatter(name="Alavancagem efetiva", x=tab["ator"], y=tab["alavancagem_efetiva"], mode="markers+lines",
                    marker=dict(size=14, color="#0f2a44"))
    fig.update_layout(barmode="stack", title="Alavancagem de cada ator sobre a empresa")
    st.plotly_chart(fig, width="stretch")

    st.subheader("Estratégia de reação sugerida")
    top = tab.iloc[0]
    st.caption(f"Ator com maior alavancagem: **{top['ator']}** ({top['alavancagem_efetiva']:.1f}/20)")
    c1, c2, c3 = st.columns(3)
    ret = c1.slider("Capacidade de retaliação / poder negocial", 0, 10, 3, help=HELP["pod_ret"])
    coal = c2.slider("Parceiros disponíveis para cooperar", 0, 10, 5, help=HELP["pod_coal"])
    perm = c3.slider("Choque percebido como permanente", 0, 10, 6, help=HELP["pod_perm"])
    sugg = power.suggest_strategy(top["alavancagem_efetiva"], ret, coal, perm)
    st.dataframe(pd.DataFrame(sugg, columns=["Estratégia", "Pontuação (0–10)", "Porquê"]), hide_index=True,
                 width="stretch")
    for k, (t, d) in power.STRATEGIES.items():
        st.markdown(f"- **{t}** — {d}")
    if st.button("💾 Guardar análise de poder"):
        db.save_analysis("poder", "Poder: ameaça vs incentivo", tab.round(2).to_markdown(index=False) +
                         "\n\nEstratégias:\n" + "\n".join(f"- {s[0]}: {s[1]} ({s[2]})" for s in sugg),
                         {"tabela": tab.to_dict("records"), "sugestoes": sugg}, wl.id)
        st.success("Guardado.")
    ai_panel("Poder geoeconómico (ameaça vs. incentivo)", tab.round(2).to_markdown(index=False) +
             "\n\nEstratégias heurísticas: " + str(sugg), wl, "poder")
