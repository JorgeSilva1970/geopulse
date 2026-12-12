import pandas as pd
import streamlit as st

from core import db
from core.analytics import game_theory as gt
from views.common import ai_panel, note, watchlist_selector
from core.help_texts import HELP

wl = watchlist_selector()
st.title("♟️ Teoria dos jogos: cooperar ou ceder?")
note("Do <b>Dilema do Prisioneiro</b> (aceitar é dominante → apaziguamento) à <b>Caça ao Veado</b> (cooperar é "
     "superior se houver confiança). Use os exemplos do webinar ou modele a sua própria situação "
     "(ex.: consórcio com concorrentes para um 2.º fornecedor, resposta conjunta de associação setorial).")

preset = st.selectbox("Exemplo", list(gt.PRESETS), help=HELP["jogo_preset"])
g0 = gt.PRESETS[preset]
c1, c2 = st.columns(2)
rp = c1.text_input("Jogador linha", g0.row_player, help=HELP["jogo_jog"])
cp = c2.text_input("Jogador coluna", g0.col_player, help=HELP["jogo_jog"])
s1 = c1.text_input("Estratégia 1 (cooperar)", g0.row_strats[0], help=HELP["jogo_s1"])
s2 = c2.text_input("Estratégia 2 (não cooperar)", g0.row_strats[1], help=HELP["jogo_s2"])

st.markdown(f"##### Ganhos (linha = **{rp}**, coluna = **{cp}**)")
cells = {}
grid = st.columns(2)
for i, si in enumerate((s1, s2)):
    for j, sj in enumerate((s1, s2)):
        with grid[j]:
            a, b = g0.payoffs[(i, j)]
            cc = st.columns(2)
            x = cc[0].number_input(f"{rp}: {si} / {cp}: {sj} → {rp}", value=float(a), key=f"{preset}{i}{j}a", help=HELP["jogo_payoff"])
            y = cc[1].number_input(f"→ {cp}", value=float(b), key=f"{preset}{i}{j}b", help=HELP["jogo_payoff"])
            cells[(i, j)] = (x, y)

g = gt.Game(rp, cp, [s1, s2], [s1, s2], cells)
ne = gt.nash_equilibria(g)
dom = gt.dominant(g)
par = gt.pareto_optimal(g)
mix = gt.mixed_equilibrium(g)

tab = pd.DataFrame([[f"{cells[(i, j)][0]:g} , {cells[(i, j)][1]:g}" + (" ⭐NE" if (i, j) in ne else "") +
                     (" ◆Pareto" if (i, j) in par else "") for j in (0, 1)] for i in (0, 1)],
                   index=[f"{rp}: {s1}", f"{rp}: {s2}"], columns=[f"{cp}: {s1}", f"{cp}: {s2}"])
st.table(tab)

st.markdown(f"**Tipo de jogo:** {gt.classify(g)}")
st.markdown("**Equilíbrios de Nash (estratégias puras):** " +
            (", ".join(f"({[s1, s2][i]}, {[s1, s2][j]})" for i, j in ne) or "nenhum"))
st.markdown(f"**Estratégia dominante:** {rp} → {[s1, s2][dom[0]] if dom[0] is not None else 'nenhuma'}; "
            f"{cp} → {[s1, s2][dom[1]] if dom[1] is not None else 'nenhuma'}")
if mix:
    st.markdown(f"**Equilíbrio misto:** {rp} joga '{s1}' com p = {mix[0]:.2f}; {cp} joga '{s1}' com q = {mix[1]:.2f} "
                "— limiar de confiança necessário para a cooperação.")
if g0.note:
    st.info(g0.note)

st.markdown("""
**Como organizar uma caça ao veado bem-sucedida** (Vines & Llewellyn, citados por Sander):
interação repetida para criar confiança · regras do jogo acordadas com monitorização independente e regras executáveis ·
compensação aos participantes se outros não cumprirem · acordos abertos que dão incentivos a terceiros para aderir.
""")
summary = tab.to_markdown() + f"\n\nTipo: {gt.classify(g)}\nNE: {ne}\nDominantes: {dom}\nMisto: {mix}"
if st.button("💾 Guardar jogo"):
    db.save_analysis("jogo", f"Jogo: {rp} vs {cp}", summary, wid=wl.id)
    st.success("Guardado.")
ai_panel("Teoria dos jogos (cooperação vs. aceitação)", summary, wl, "jogos")
