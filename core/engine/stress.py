"""Stress-test de decisão ("advogado do diabo"): Base · Choque moderado · Rutura severa.

Modelo transparente de impacto no EBIT (resultado operacional), por ano:

  Importação (inputs de um país/bloco afetado, quota s_in dos materiais M):
    custo tarifário         = M · s_in · t_in · (1 − repasse_in)
    rutura (corte total)    = min( M · [(1 − s_in)^(−1/(σ−1)) − 1] ,  R · s_in · cm )
                              custo de substituir (CES, poder não-linear) vs. parar a produção dependente
                              (perda da margem de contribuição) — a empresa escolhe o menor dos dois
  Exportação (quota s_out das vendas R para o mercado afetado, margem de contribuição cm):
    preço absorvido         = R · s_out · t_out · (1 − repasse_out)
    volume perdido          = R · s_out · ε · t_out · repasse_out · cm
  Logística (atraso de d dias):
    custo de stock extra    = M · s_in · d/365 · custo_capital
    vendas perdidas         = R · perda_vendas_pct · cm
  Financeiro (pagamentos bloqueados/atrasados p meses para uma fração f das vendas ao mercado):
    custo financeiro        = R · s_out · f · p/12 · custo_capital
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field

import pandas as pd

from ..analytics.dependencies import chokepoint_cost_increase


@dataclass
class Shock:
    nome: str
    tarifa_import: float = 0.0      # 0.25 = 25 %
    tarifa_export: float = 0.0
    atraso_dias: float = 0.0
    perda_vendas_pct: float = 0.0   # vendas perdidas por rutura logística (fração de R)
    corte_abastecimento: bool = False
    pagamentos_bloqueados: float = 0.0  # fração das vendas ao mercado afetado
    meses_bloqueio: float = 0.0


@dataclass
class StressInput:
    receita: float = 10_000_000
    margem_ebit: float = 0.10
    materiais_pct: float = 0.45       # materiais / receita
    margem_contribuicao: float = 0.35
    quota_input_pais: float = 0.60    # s_in
    quota_vendas_pais: float = 0.20   # s_out
    repasse_import: float = 0.30
    repasse_export: float = 0.50
    elasticidade_procura: float = 1.5
    sigma: float = 2.0
    custo_capital: float = 0.08
    choques: list[Shock] = field(default_factory=list)


def default_shocks() -> list[Shock]:
    return [
        Shock("Base"),
        Shock("Choque moderado", tarifa_import=0.15, tarifa_export=0.15, atraso_dias=30, perda_vendas_pct=0.01),
        Shock("Rutura severa", tarifa_import=0.25, tarifa_export=0.25, atraso_dias=60, perda_vendas_pct=0.04,
              corte_abastecimento=True, pagamentos_bloqueados=0.5, meses_bloqueio=3),
    ]


def run(inp: StressInput) -> pd.DataFrame:
    R, M = inp.receita, inp.receita * inp.materiais_pct
    ebit0 = R * inp.margem_ebit
    rows = []
    for sh in inp.choques or default_shocks():
        tar_in = M * inp.quota_input_pais * sh.tarifa_import * (1 - inp.repasse_import)
        corte = 0.0
        if sh.corte_abastecimento:
            inc = chokepoint_cost_increase(inp.quota_input_pais, inp.sigma)
            parar = R * inp.quota_input_pais * inp.margem_contribuicao
            corte = parar if math.isinf(inc) else min(M * inc, parar)
            tar_in = 0.0  # com corte, o custo relevante é o da substituição
        exp_price = R * inp.quota_vendas_pais * sh.tarifa_export * (1 - inp.repasse_export)
        exp_vol = R * inp.quota_vendas_pais * inp.elasticidade_procura * sh.tarifa_export * inp.repasse_export * inp.margem_contribuicao
        stock = M * inp.quota_input_pais * sh.atraso_dias / 365 * inp.custo_capital
        lost = R * sh.perda_vendas_pct * inp.margem_contribuicao
        fin = R * inp.quota_vendas_pais * sh.pagamentos_bloqueados * sh.meses_bloqueio / 12 * inp.custo_capital
        total = tar_in + corte + exp_price + exp_vol + stock + lost + fin
        ebit = ebit0 - total
        rows.append({"cenario": sh.nome, "tarifas_import": tar_in, "corte_abastecimento": corte,
                     "tarifas_export_preco": exp_price, "tarifas_export_volume": exp_vol, "stock_atraso": stock,
                     "vendas_perdidas": lost, "custo_financeiro": fin, "impacto_total": total, "ebit": ebit,
                     "margem_ebit": ebit / R if R else float("nan"),
                     "variacao_ebit_pct": (ebit - ebit0) / ebit0 if ebit0 else float("nan")})
    return pd.DataFrame(rows)


def tornado(inp: StressInput, scenario: str = "Choque moderado", delta: float = 0.25) -> pd.DataFrame:
    """Sensibilidade do EBIT do cenário a ±delta (relativo) em cada parâmetro."""
    params = ["quota_input_pais", "quota_vendas_pais", "repasse_import", "repasse_export", "elasticidade_procura",
              "materiais_pct", "margem_contribuicao", "sigma", "custo_capital"]
    base = run(inp).set_index("cenario").loc[scenario, "ebit"]
    rows = []
    for p in params:
        v = getattr(inp, p)
        out = []
        for f in (1 - delta, 1 + delta):
            d = asdict(inp)
            d["choques"] = inp.choques or default_shocks()
            nv = v * f
            if p.startswith(("quota", "repasse")):
                nv = min(max(nv, 0), 1)
            if p == "sigma":
                nv = max(nv, 1.05)
            d[p] = nv
            out.append(run(StressInput(**d)).set_index("cenario").loc[scenario, "ebit"] - base)
        rows.append({"parametro": p, "baixo": out[0], "alto": out[1], "amplitude": abs(out[1] - out[0])})
    return pd.DataFrame(rows).sort_values("amplitude", ascending=True)
