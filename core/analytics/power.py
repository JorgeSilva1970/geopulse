"""Poder geoeconómico: ameaça vs. incentivo (Clayton, Maggiori & Schreger; slide 47).

O poder de um país/bloco sobre a empresa (ou o país da empresa) é a maior diferença que consegue criar
entre o que se perde ao recusar (AMEAÇA) e o que se ganha/mantém ao cumprir (INCENTIVO):
    alavancagem = Σ_d  w_d · (ameaça_d + incentivo_d)
A resiliência (diversificação, alternativas, coligações) reduz a alavancagem efetiva.

As 4 estratégias de reação (slides 54–80): Resistência/retaliação, Aceitação, Adaptação isolada,
Adaptação em cooperação ("caça ao veado").
"""
from __future__ import annotations

import pandas as pd

DIMENSIONS = {
    "acesso_mercado": "Acesso ao mercado (vendas, tarifas)",
    "inputs_criticos": "Inputs críticos (minerais, chips, energia)",
    "tecnologia": "Tecnologia / licenças / dados / cloud",
    "financas_pagamentos": "Finanças e redes de pagamento (SWIFT, dólar, seguros)",
    "logistica": "Rotas logísticas e chokepoints",
    "seguranca": "Segurança / defesa / garantias",
    "regulacao": "Regulação e licenças de operação",
}

STRATEGIES = {
    "resistencia": ("Resistência / retaliação",
                    "Só funciona se o agressor recuar; exige capacidade de retaliação credível e baixo custo de "
                    "escalada. Risco de guerra comercial ao estilo anos 30."),
    "aceitacao": ("Aceitação",
                  "Apaziguamento de curto prazo (ex.: acordo UE-EUA de Turnberry). Útil para ganhar tempo, mas "
                  "perde valor se o poderoso reabrir os acordos repetidamente."),
    "adaptacao_isolada": ("Adaptação isolada",
                          "Diversificação, redesenho da cadeia de abastecimento, capacidade própria. Custos afundados: "
                          "justifica-se quando o choque é percebido como permanente (Antràs)."),
    "adaptacao_cooperacao": ("Adaptação em cooperação (caça ao veado)",
                             "Consórcios, acordos plurilaterais, 'rede 2'. Reduz a perda de eficiência da fragmentação; "
                             "exige confiança, regras e mecanismos de enforcement/compensação."),
}


def leverage_table(scores: pd.DataFrame, weights: dict[str, float], resilience: dict[str, float]) -> pd.DataFrame:
    """scores: linhas = país/bloco; colunas = <dim>_ameaca, <dim>_incentivo (0–10).
    resilience: país -> 0–1 (fração de alavancagem neutralizada por alternativas)."""
    rows = []
    tw = sum(weights.values()) or 1
    for actor, r in scores.iterrows():
        threat = sum(weights[d] * r.get(f"{d}_ameaca", 0) for d in DIMENSIONS) / tw
        induce = sum(weights[d] * r.get(f"{d}_incentivo", 0) for d in DIMENSIONS) / tw
        gross = threat + induce
        res = resilience.get(actor, 0.0)
        rows.append({"ator": actor, "ameaca": threat, "incentivo": induce, "alavancagem_bruta": gross,
                     "resiliencia": res, "alavancagem_efetiva": gross * (1 - res)})
    return pd.DataFrame(rows).sort_values("alavancagem_efetiva", ascending=False)


def suggest_strategy(leverage: float, retaliation_capacity: float, coalition_available: float,
                     shock_permanent: float) -> list[tuple[str, float, str]]:
    """Heurística transparente (0–10 nos inputs; alavancagem 0–20). Devolve [(estratégia, pontuação, porquê)]."""
    L = leverage / 2  # → 0–10
    s = {
        "resistencia": 0.5 * retaliation_capacity + 0.3 * (10 - L) + 0.2 * coalition_available,
        "aceitacao": 0.5 * L + 0.3 * (10 - shock_permanent) + 0.2 * (10 - retaliation_capacity),
        "adaptacao_isolada": 0.4 * shock_permanent + 0.4 * L + 0.2 * (10 - coalition_available),
        "adaptacao_cooperacao": 0.4 * coalition_available + 0.3 * shock_permanent + 0.3 * L,
    }
    why = {
        "resistencia": "capacidade de retaliação e alavancagem do adversário moderada",
        "aceitacao": "alavancagem elevada e choque possivelmente temporário",
        "adaptacao_isolada": "choque percebido como permanente e alavancagem relevante",
        "adaptacao_cooperacao": "existência de parceiros para 'caça ao veado' e choque permanente",
    }
    return sorted(((STRATEGIES[k][0], round(v, 1), why[k]) for k, v in s.items()), key=lambda x: -x[1])
