"""Jogos 2×2 — Dilema do Prisioneiro vs. Caça ao Veado (slides 72–80 de H. Sander).

payoffs[(i, j)] = (ganho do jogador linha, ganho do jogador coluna), i,j ∈ {0, 1}
Convenção: estratégia 0 = cooperar (ex.: "Não confessar", "Veado", "Lutar em conjunto").
"""
from __future__ import annotations

from dataclasses import dataclass, field

Payoffs = dict[tuple[int, int], tuple[float, float]]


@dataclass
class Game:
    row_player: str
    col_player: str
    row_strats: list[str]
    col_strats: list[str]
    payoffs: Payoffs
    note: str = ""
    tags: list[str] = field(default_factory=list)


PRESETS: dict[str, Game] = {
    "Dilema do Prisioneiro — Laurel & Hardy (anos de prisão, negativos)": Game(
        "Hardy", "Laurel", ["Não confessar", "Confessar"], ["Não confessar", "Confessar"],
        {(0, 0): (-1, -1), (0, 1): (-12, 0), (1, 0): (0, -12), (1, 1): (-10, -10)},
        "Confessar é estratégia dominante → ambos acabam presos (equilíbrio de Nash ineficiente)."),
    "Caça ao Veado (Rousseau)": Game(
        "Hardy", "Laurel", ["Veado", "Lebre"], ["Veado", "Lebre"],
        {(0, 0): (10, 10), (0, 1): (0, 2), (1, 0): (2, 0), (1, 1): (5, 5)},
        "Dois equilíbrios: cooperar (veado) é superior, mas exige confiança mútua."),
    "Canadá vs. potências médias — curto prazo (aceitar tarifas)": Game(
        "Canadá", "Outras potências médias", ["Lutar", "Aceitar"], ["Lutar", "Aceitar"],
        {(0, 0): (1, 1), (0, 1): (-3, 2), (1, 0): (2, -3), (1, 1): (-1, -1)},
        "Aceitar é dominante → aceitação no curto prazo (Dilema do Prisioneiro)."),
    "Canadá vs. potências médias — reabertura permanente dos acordos": Game(
        "Canadá", "Outras potências médias", ["Lutar", "Aceitar"], ["Lutar", "Aceitar"],
        {(0, 0): (1, 1), (0, 1): (-3, 0), (1, 0): (0, -3), (1, 1): (-1, -1)},
        "Se aceitar deixa de compensar (novas tarifas após aceitação), o jogo torna-se Caça ao Veado: "
        "lutar em conjunto passa a ser um equilíbrio superior (T. Okubo, 'Mark Carney's stag hunt')."),
    "Empresa vs. concorrente — diversificar fornecedores": Game(
        "A minha empresa", "Concorrente", ["Co-investir 2.º fornecedor", "Ficar no fornecedor dominante"],
        ["Co-investir 2.º fornecedor", "Ficar no fornecedor dominante"],
        {(0, 0): (6, 6), (0, 1): (-2, 4), (1, 0): (4, -2), (1, 1): (3, 3)},
        "Consórcios de compra / fornecedores alternativos partilhados: rede 2 (slide 71) à escala empresarial."),
}


def best_responses(g: Game):
    p = g.payoffs
    br_row = {j: [i for i in (0, 1) if p[(i, j)][0] == max(p[(0, j)][0], p[(1, j)][0])] for j in (0, 1)}
    br_col = {i: [j for j in (0, 1) if p[(i, j)][1] == max(p[(i, 0)][1], p[(i, 1)][1])] for i in (0, 1)}
    return br_row, br_col


def nash_equilibria(g: Game) -> list[tuple[int, int]]:
    br_row, br_col = best_responses(g)
    return [(i, j) for i in (0, 1) for j in (0, 1) if i in br_row[j] and j in br_col[i]]


def dominant(g: Game) -> tuple[int | None, int | None]:
    p = g.payoffs
    row = None
    for i in (0, 1):
        k = 1 - i
        if all(p[(i, j)][0] > p[(k, j)][0] for j in (0, 1)):
            row = i
    col = None
    for j in (0, 1):
        k = 1 - j
        if all(p[(i, j)][1] > p[(i, k)][1] for i in (0, 1)):
            col = j
    return row, col


def pareto_optimal(g: Game) -> list[tuple[int, int]]:
    cells = list(g.payoffs)
    out = []
    for c in cells:
        a, b = g.payoffs[c]
        dominated = any((x >= a and y >= b) and (x > a or y > b) for d, (x, y) in g.payoffs.items() if d != c)
        if not dominated:
            out.append(c)
    return out


def mixed_equilibrium(g: Game) -> tuple[float, float] | None:
    """Probabilidades (p linha joga 0, q coluna joga 0) no equilíbrio misto, se existir no interior."""
    p = g.payoffs
    den_q = p[(0, 0)][0] - p[(0, 1)][0] - p[(1, 0)][0] + p[(1, 1)][0]
    den_p = p[(0, 0)][1] - p[(1, 0)][1] - p[(0, 1)][1] + p[(1, 1)][1]
    if den_q == 0 or den_p == 0:
        return None
    q = (p[(1, 1)][0] - p[(0, 1)][0]) / den_q
    pr = (p[(1, 1)][1] - p[(1, 0)][1]) / den_p
    if 0 < q < 1 and 0 < pr < 1:
        return pr, q
    return None


def classify(g: Game) -> str:
    """Classifica jogos simétricos pelos ganhos do jogador linha: R, S, T, P."""
    p = g.payoffs
    symmetric = all(p[(i, j)][0] == p[(j, i)][1] for i in (0, 1) for j in (0, 1))
    R, S, T, P = p[(0, 0)][0], p[(0, 1)][0], p[(1, 0)][0], p[(1, 1)][0]
    if not symmetric:
        return "Jogo assimétrico — analisar equilíbrios caso a caso"
    if T > R > P > S:
        return "Dilema do Prisioneiro (T > R > P > S): defeção dominante; cooperação exige mecanismo de enforcement"
    if R > T and P > S and R > P:
        return "Caça ao Veado (R > T, P > S): dois equilíbrios; coordenação e confiança decidem o resultado"
    if T > R > S > P:
        return "Jogo da Galinha / Chicken (T > R > S > P): risco de escalada; credibilidade dos compromissos é chave"
    if R >= T and S >= P:
        return "Harmonia: cooperar é dominante"
    if T > P > R > S:
        return "Impasse / Deadlock: nenhum incentivo a cooperar"
    return "Outro jogo simétrico"
