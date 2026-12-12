"""Router de indústrias e atividades de gestão.

Permite ao GeoPulse adaptar a análise (prompts, dimensões de risco, KPIs, checklists) a qualquer setor
e a qualquer área funcional da empresa — supply chain é apenas uma das atividades possíveis.
"""
from __future__ import annotations

# ----------------------------------------------------------------------------- dimensões de risco
RISK_DIMENSIONS: dict[str, dict] = {
    "tarifas_alfandega": {"label": "Comércio, tarifas & alfândega",
                          "desc": "Tarifas, regras de origem, antidumping, quotas, barreiras não-tarifárias, retaliação, perda do tratamento NMF."},
    "cadeia_chokepoints": {"label": "Cadeia de abastecimento & chokepoints",
                           "desc": "Concentração de fornecedores (HHI, GeoDep C1–C4), matérias-primas críticas, tempo de substituição, DiversifyEU (>50%)."},
    "sancoes_conformidade": {"label": "Sanções & conformidade extraterritorial",
                             "desc": "Sanções primárias/secundárias, listas de entidades, duplo uso, FDPR (EUA), controlo de exportação UE 2021/821."},
    "financas_pagamentos": {"label": "Finanças, câmbio & redes de pagamento",
                            "desc": "Exposição USD/EUR/RMB, acesso a SWIFT/CIPS, controlos de capitais, inflação importada, risco de contraparte e de crédito."},
    "investimento_regulacao": {"label": "Investimento, FDI & regulação",
                               "desc": "Investment screening, subsídios (IRA, Chips Act, CRMA), nacionalismo económico, expropriação, licenças."},
    "pi_dados_ciber": {"label": "PI, dados & cibersegurança",
                       "desc": "Localização de dados, AI Act/DMA/DSA, transferência forçada de tecnologia, espionagem, ciberataques estatais."},
    "logistica_rotas": {"label": "Logística, rotas & energia",
                        "desc": "Estreitos (Ormuz, Malaca, Bab-el-Mandeb/Mar Vermelho, Suez, Panamá), fretes, seguros marítimos, energia."},
    "reputacao_politico": {"label": "Risco político, reputacional & ESG",
                           "desc": "Instabilidade, eleições, conflito, direitos humanos (trabalho forçado), CSDDD, boicotes de consumidores."},
}

# ----------------------------------------------------------------------------- tipos de operação
OPERATION_TYPES: dict[str, dict] = {
    "compra_importacao": {"label": "Compra / importação de inputs", "dims": ["tarifas_alfandega", "cadeia_chokepoints", "sancoes_conformidade", "logistica_rotas", "financas_pagamentos"]},
    "venda_exportacao": {"label": "Venda / exportação de bens ou tecnologia", "dims": ["tarifas_alfandega", "sancoes_conformidade", "financas_pagamentos", "reputacao_politico"]},
    "contrato_fornecimento": {"label": "Contrato estratégico (fornecedor ou cliente)", "dims": ["cadeia_chokepoints", "sancoes_conformidade", "financas_pagamentos", "reputacao_politico"]},
    "reconfiguracao_cadeia": {"label": "Reconfiguração da cadeia (China+1, nearshoring, friendshoring)", "dims": ["cadeia_chokepoints", "tarifas_alfandega", "investimento_regulacao", "logistica_rotas"]},
    "ide_expansao": {"label": "Investimento direto / nova fábrica / filial", "dims": ["investimento_regulacao", "reputacao_politico", "financas_pagamentos", "tarifas_alfandega"]},
    "entrada_mercado": {"label": "Entrada em novo mercado", "dims": ["tarifas_alfandega", "investimento_regulacao", "reputacao_politico", "financas_pagamentos"]},
    "ma_jv_licenca": {"label": "M&A / joint-venture / licenciamento tecnológico", "dims": ["investimento_regulacao", "sancoes_conformidade", "pi_dados_ciber", "reputacao_politico"]},
    "pagamentos_financas": {"label": "Pagamentos, tesouraria & câmbio", "dims": ["financas_pagamentos", "sancoes_conformidade", "reputacao_politico"]},
    "logistica_rota": {"label": "Escolha de rota / modo logístico", "dims": ["logistica_rotas", "cadeia_chokepoints", "reputacao_politico"]},
    "dados_cloud_id": {"label": "Dados, cloud, IA ou parceria de I&D no estrangeiro", "dims": ["pi_dados_ciber", "investimento_regulacao", "sancoes_conformidade"]},
    "concurso_publico": {"label": "Concurso público / contrato governamental internacional", "dims": ["investimento_regulacao", "reputacao_politico", "financas_pagamentos", "sancoes_conformidade"]},
    "pessoas_mobilidade": {"label": "Pessoas: expatriação, viagens, segurança de equipas", "dims": ["reputacao_politico", "logistica_rotas"]},
    "desinvestimento": {"label": "Saída / desinvestimento de um país", "dims": ["investimento_regulacao", "financas_pagamentos", "reputacao_politico"]},
    "outra": {"label": "Outra decisão (descrever)", "dims": list(RISK_DIMENSIONS)},
}

URGENCY = {"critica": "Crítica — execução imediata (< 30 dias)", "tatica": "Tática — 3 a 6 meses",
           "estrutural": "Estrutural — 1 a 3 anos"}

# ----------------------------------------------------------------------------- atividades (áreas de gestão)
ACTIVITIES: dict[str, dict] = {
    "compras": {"label": "Compras & procurement", "perguntas": ["Que % de cada input crítico vem de um só país?", "Há fornecedor alternativo qualificado e em quanto tempo?", "Os contratos têm cláusulas de força maior para tarifas/sanções?"]},
    "supply_chain": {"label": "Supply chain & logística", "perguntas": ["Que rotas e estreitos atravessam os fluxos?", "Qual o stock de segurança em dias?", "Qual o custo de rewiring vs. o custo de uma rutura?"]},
    "comercial": {"label": "Comercial, vendas & exportação", "perguntas": ["Que % das vendas depende de um mercado?", "Qual a elasticidade da procura a uma tarifa?", "Há regras de origem que comprometem preferências pautais?"]},
    "producao": {"label": "Produção & operações", "perguntas": ["Que componentes param a linha se faltarem?", "É possível redesenhar o produto para aumentar a substituibilidade (σ)?"]},
    "financas": {"label": "Finanças, tesouraria & câmbio", "perguntas": ["Que fluxos dependem do USD/SWIFT?", "Há cobertura cambial e de crédito à exportação?", "Qual o impacto na margem de um choque de 15–25%?"]},
    "compliance": {"label": "Compliance, sanções & controlo de exportações", "perguntas": ["As contrapartes e beneficiários efetivos foram triados?", "Os produtos são de duplo uso ou sujeitos à FDPR?", "Há risco de sanções secundárias?"]},
    "juridico": {"label": "Jurídico & contratos", "perguntas": ["Jurisdição e arbitragem são neutras?", "Força maior cobre tarifas, embargos e revogação de licenças?", "Incoterms transferem o risco aduaneiro para quem?"]},
    "estrategia": {"label": "Estratégia, M&A & investimento", "perguntas": ["O choque é temporário ou permanente?", "Há aliados para uma 'caça ao veado'?", "Que incentivos públicos (DiversifyEU, CRMA, IRA) existem?"]},
    "tecnologia": {"label": "Tecnologia, dados, IA & ciber", "perguntas": ["Onde ficam os dados e a que leis estão sujeitos?", "Há dependência de cloud/chips de um bloco?", "Há risco de transferência forçada de tecnologia?"]},
    "pessoas": {"label": "Pessoas, mobilidade & segurança", "perguntas": ["Há colaboradores em zonas de risco?", "Os planos de evacuação estão atualizados?"]},
    "esg": {"label": "ESG, energia & regulação", "perguntas": ["Há risco de trabalho forçado na cadeia (UFLPA, regulamento UE)?", "CBAM e CSDDD afetam custos ou reporte?"]},
    "seguros_risco": {"label": "Seguros & gestão de risco", "perguntas": ["Há seguro de risco político / crédito à exportação?", "Os prémios de seguro marítimo de guerra estão incluídos no custo?"]},
}

# ----------------------------------------------------------------------------- indústrias
INDUSTRIES: dict[str, dict] = {
    "automovel": {"label": "Automóvel & mobilidade elétrica", "inputs": "chips, terras raras (ímanes NdFeB), lítio, cobalto, aço, alumínio",
                  "riscos": "tarifas EUA/UE/China sobre VE, controlos chineses de terras raras, regras de origem USMCA", "kpis": "dias de stock de chips, % ímanes da China, custo por veículo",
                  "regulacao": "CRMA, CBAM, Battery Regulation, IRA", "sigma": 1.6},
    "semicondutores_tech": {"label": "Semicondutores, eletrónica & tecnologia", "inputs": "wafers, gálio, germânio, litografia EUV (ASML), PCBs",
                            "riscos": "controlos de exportação EUA (FDPR, Entity List), restrições chinesas a Ga/Ge, Taiwan", "kpis": "% PCBs Ásia, lead time, exposição FDPR",
                            "regulacao": "EU Chips Act, Reg. 2021/821 duplo uso, CHIPS Act EUA", "sigma": 1.3},
    "energia_mineracao": {"label": "Energia, mineração & minerais críticos", "inputs": "petróleo, gás, GNL, urânio, lítio, cobre, terras raras",
                          "riscos": "Ormuz, sanções Rússia/Irão, nacionalismo de recursos, preços", "kpis": "custo energia/MWh, % gás importado, reservas",
                          "regulacao": "CRMA, REPowerEU, sanções energia", "sigma": 3.0},
    "farmaceutico": {"label": "Farmacêutico, saúde & dispositivos médicos", "inputs": "APIs (China/Índia), reagentes, embalagens estéreis",
                     "riscos": "dependência de APIs, controlos de exportação em crise, tarifas setoriais EUA (secção 232)", "kpis": "% APIs de fonte única, dias de cobertura",
                     "regulacao": "Critical Medicines Act, MDR, BIOSECURE Act", "sigma": 1.8},
    "agroalimentar": {"label": "Agroalimentar & bebidas", "inputs": "cereais, fertilizantes (potássio, ureia), rações, embalagens",
                      "riscos": "proibições de exportação de cereais, fertilizantes russos/bielorrussos, SPS, EUDR", "kpis": "custo matérias-primas, % fertilizantes importados",
                      "regulacao": "EUDR (desflorestação), PAC, acordos UE-Mercosul", "sigma": 4.0},
    "quimico": {"label": "Químico & plásticos", "inputs": "nafta, gás natural, intermediários asiáticos", "riscos": "preço energia, antidumping, REACH, Mar Vermelho",
                "kpis": "spread energia, % intermediários Ásia", "regulacao": "REACH, CBAM", "sigma": 2.5},
    "metalomecanica": {"label": "Metalomecânica, maquinaria & equipamentos", "inputs": "aço, alumínio, componentes eletrónicos, motores",
                       "riscos": "tarifas aço/alumínio (232), controlos duplo uso, procura industrial", "kpis": "% vendas UE/EUA, custo aço/t",
                       "regulacao": "CBAM, Reg. 2021/821, salvaguardas UE aço", "sigma": 3.0},
    "textil_moda": {"label": "Têxtil, vestuário & calçado", "inputs": "algodão, fibras sintéticas, confeção asiática", "riscos": "trabalho forçado (Xinjiang), tarifas, mudanças de origem",
                    "kpis": "% produção Ásia, lead time", "regulacao": "Regulamento UE trabalho forçado, UFLPA, ESPR", "sigma": 4.5},
    "logistica_transporte": {"label": "Logística, transporte & portos", "inputs": "combustível, contentores, seguros, frota", "riscos": "estreitos, ataques a navios, sanções a armadores, frete",
                             "kpis": "custo frete FEU, dias de trânsito, prémio war-risk", "regulacao": "ETS marítimo, FuelEU", "sigma": 3.5},
    "banca_seguros": {"label": "Banca, seguros & serviços financeiros", "inputs": "redes de pagamento, cloud, dados", "riscos": "sanções secundárias, SWIFT, DORA, risco de crédito país",
                      "kpis": "exposição país, alertas de triagem, VaR", "regulacao": "DORA, AMLR, sanções UE/OFAC", "sigma": 2.0},
    "software_ia": {"label": "Software, SaaS, dados & IA", "inputs": "cloud, GPUs, talento, dados", "riscos": "controlos de exportação de IA/chips, localização de dados, AI Act",
                    "kpis": "% workloads em hyperscalers EUA, regiões de dados", "regulacao": "AI Act, GDPR, DMA/DSA, Data Act", "sigma": 1.7},
    "construcao_infra": {"label": "Construção, infraestruturas & renováveis", "inputs": "aço, cimento, painéis solares, turbinas, cabos", "riscos": "dependência solar China, subsídios, concursos, FSR",
                         "kpis": "% painéis da China, margem de obra", "regulacao": "NZIA, FSR (subsídios estrangeiros), CBAM", "sigma": 2.2},
    "defesa_aeroespacial": {"label": "Defesa, aeroespacial & segurança", "inputs": "titânio, terras raras, eletrónica, propulsores", "riscos": "ITAR/EAR, controlos, orçamentos de defesa",
                            "kpis": "% componentes ITAR, prazos", "regulacao": "ITAR, EAR, EDIP, Reg. 2021/821", "sigma": 1.3},
    "retalho_consumo": {"label": "Retalho, distribuição & bens de consumo", "inputs": "importações Ásia, embalagens, transporte", "riscos": "tarifas, de minimis, boicotes, câmbio",
                        "kpis": "margem bruta, % SKUs importados", "regulacao": "fim de minimis UE/EUA, GPSR", "sigma": 5.0},
    "turismo_servicos": {"label": "Turismo, hotelaria & serviços", "inputs": "fluxos de visitantes, energia, mão de obra", "riscos": "conflitos, vistos, câmbio, voos",
                         "kpis": "% clientes por mercado emissor, RevPAR", "regulacao": "ETIAS, EES", "sigma": 5.0},
    "telecom": {"label": "Telecomunicações & media", "inputs": "equipamento de rede (5G), cabos submarinos, satélites", "riscos": "fornecedores de alto risco, cabos, espetro",
                "kpis": "% equipamento de fornecedores de alto risco", "regulacao": "Toolbox 5G UE, NIS2", "sigma": 1.8},
}


def industry_context(industry: str | None, activities: list[str] | None = None, operation: str | None = None) -> str:
    """Texto compacto injetado no prompt do agente."""
    parts = []
    ind = INDUSTRIES.get(industry or "")
    if ind:
        parts.append(f"INDÚSTRIA: {ind['label']}\n- Inputs críticos típicos: {ind['inputs']}\n- Riscos típicos: {ind['riscos']}\n"
                     f"- KPIs relevantes: {ind['kpis']}\n- Regulação aplicável: {ind['regulacao']}")
    for a in activities or []:
        act = ACTIVITIES.get(a)
        if act:
            parts.append(f"ÁREA DE GESTÃO: {act['label']} — perguntas-chave: " + "; ".join(act["perguntas"]))
    op = OPERATION_TYPES.get(operation or "")
    if op:
        parts.append(f"TIPO DE OPERAÇÃO: {op['label']} — dimensões prioritárias: " +
                     ", ".join(RISK_DIMENSIONS[d]["label"] for d in op["dims"]))
    return "\n".join(parts)


def default_sigma(industry: str | None) -> float:
    return float(INDUSTRIES.get(industry or "", {}).get("sigma", 2.5))
