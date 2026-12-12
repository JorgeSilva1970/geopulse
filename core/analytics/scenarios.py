"""Cenários geoeconómicos 2×2 e valor esperado do impacto (slide 86 de H. Sander).

Eixos por omissão:
  X: Uso do poder pelas grandes potências (contido ↔ coercivo)
  Y: Cooperação entre os restantes (fragmentação ↔ coligações / multilateralismo)
"""
from __future__ import annotations

import pandas as pd

DEFAULT_AXES = {
    "x": ("Uso do poder pelas grandes potências", "Contido", "Coercivo"),
    "y": ("Cooperação entre países", "Fragmentação", "Coligações / multilateralismo"),
}

# (x alto?, y alto?) -> cenário
DEFAULT_SCENARIOS = {
    (True, False): {"nome": "Tempo dos monstros",
                    "descricao": "Poder coercivo + fragmentação: guerras comerciais ao estilo anos 30, "
                                 "redes próprias ineficientes, máxima perda para economias pequenas.",
                    "prob": 0.20, "impacto": -8},
    (True, True): {"nome": "Caça ao veado das potências médias",
                   "descricao": "Coercão das grandes potências, mas coligações plurilaterais abertas "
                                "(UE-Mercosul, UE-Índia, CPTPP, 'rede 2') reduzem dependências.",
                   "prob": 0.35, "impacto": -2},
    (False, False): {"nome": "Guardrails mínimos / muddling through",
                     "descricao": "Poder contido por 'guardrails' e corredores seguros, mas sem nova "
                                  "arquitetura; comércio robusto mas incerteza elevada.",
                     "prob": 0.30, "impacto": -1},
    (False, True): {"nome": "Renascimento multilateral sem hegemon",
                    "descricao": "Grandes potências reconhecem o 'interesse próprio esclarecido' e voltam a "
                                 "regras comuns; OMC/NMF revitalizados; bens públicos globais.",
                    "prob": 0.15, "impacto": 5},
}

EARLY_WARNINGS = {
    "Tempo dos monstros": ["Retaliações em cadeia (tit-for-tat)", "Novos controlos à exportação de minerais críticos",
                           "Exclusões de redes de pagamento", "Queda da % comércio sob regra NMF"],
    "Caça ao veado das potências médias": ["Assinatura/ratificação de acordos plurilaterais",
                                          "Instrumentos UE: DiversifyEU / ReadyEU ativados",
                                          "Adesões ao CPTPP", "Sistemas de pagamento alternativos"],
    "Guardrails mínimos / muddling through": ["Tarifas efetivas < anunciadas (exceções)", "Recuos ('TACO')",
                                              "Comércio desviado mas estável", "Índice EPU elevado mas estável"],
    "Renascimento multilateral sem hegemon": ["Reforma do mecanismo de resolução de litígios da OMC",
                                             "Acordos abertos a terceiros", "Descida do GPR global"],
}


def expected_impact(df: pd.DataFrame) -> tuple[float, float]:
    """df: colunas prob, impacto. Devolve (valor esperado, desvio-padrão), probabilidades renormalizadas."""
    p = df["prob"].clip(lower=0)
    if p.sum() == 0:
        return 0.0, 0.0
    p = p / p.sum()
    ev = float((p * df["impacto"]).sum())
    sd = float(((p * (df["impacto"] - ev) ** 2).sum()) ** 0.5)
    return ev, sd


def robustness_matrix(options: list[str], scen_names: list[str], scores: dict[tuple[str, str], float],
                      probs: dict[str, float]) -> pd.DataFrame:
    """Matriz opção × cenário (−10…+10): valor esperado, pior caso e arrependimento máximo (minimax regret)."""
    m = pd.DataFrame(index=options, columns=scen_names, dtype=float)
    for o in options:
        for s in scen_names:
            m.loc[o, s] = scores.get((o, s), 0.0)
    p = pd.Series(probs).reindex(scen_names).fillna(0)
    p = p / p.sum() if p.sum() else p
    best = m.max(axis=0)
    out = m.copy()
    out["Valor esperado"] = (m * p).sum(axis=1)
    out["Pior caso"] = m.min(axis=1)
    out["Arrependimento máx."] = (best - m).max(axis=1)
    return out.sort_values(["Arrependimento máx.", "Valor esperado"], ascending=[True, False])
