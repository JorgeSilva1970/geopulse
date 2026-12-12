"""Esquema do Relatório de Alerta, Sugestão e Decisão Justificada (saída estruturada do agente)."""

ALERT_LEVELS = ["CRÍTICO", "ELEVADO", "MODERADO", "CONTROLADO"]
DECISIONS = ["AVANÇAR", "AVANÇAR COM CONDIÇÕES", "ADIAR / REAVALIAR", "NÃO AVANÇAR"]
ARCHETYPES = ["Resistência / retaliação", "Aceitação tática", "Adaptação isolada (diversificar, China+1, nearshoring)",
              "Adaptação em cooperação (caça ao veado)", "Combinação faseada"]

_ref = {"type": "array", "items": {"type": "integer"}, "description": "IDs do catálogo de fontes que suportam a afirmação"}
_actions = {"type": "array", "items": {"type": "object", "properties": {
    "acao": {"type": "string"}, "responsavel": {"type": "string", "description": "função (ex.: Diretor de Compras)"}},
    "required": ["acao", "responsavel"]}}

REPORT_SCHEMA = {
    "type": "object",
    "properties": {
        "nivel_alerta": {"type": "string", "enum": ALERT_LEVELS},
        "score_risco": {"type": "number", "description": "0–100"},
        "decisao_recomendada": {"type": "string", "enum": DECISIONS},
        "sintese_executiva": {"type": "string", "description": "BLUF, 4–6 frases, PT-PT"},
        "factos_chave": {"type": "array", "items": {"type": "object", "properties": {
            "facto": {"type": "string"}, "fontes": _ref,
            "natureza": {"type": "string", "enum": ["facto verificado", "sinal dos media", "inferência"]}},
            "required": ["facto", "fontes", "natureza"]}},
        "matriz_impacto": {"type": "array", "items": {"type": "object", "properties": {
            "dimensao": {"type": "string"}, "probabilidade": {"type": "integer", "minimum": 1, "maximum": 5},
            "impacto": {"type": "integer", "minimum": 1, "maximum": 5}, "analise": {"type": "string"}, "fontes": _ref},
            "required": ["dimensao", "probabilidade", "impacto", "analise"]}},
        "chokepoint": {"type": "object", "properties": {
            "omega_pct": {"type": "number"}, "sigma": {"type": "number"}, "avaliacao": {"type": "string"},
            "criterios_geodep": {"type": "array", "items": {"type": "string"}},
            "estado_mecanismos_ue": {"type": "string", "description": "DiversifyEU (>50%) / ReadyEU / instrumento anticoerção"}},
            "required": ["avaliacao", "criterios_geodep", "estado_mecanismos_ue"]},
        "alternativas": {"type": "array", "minItems": 3, "items": {"type": "object", "properties": {
            "opcao": {"type": "string"}, "arquetipo": {"type": "string"}, "pros": {"type": "string"}, "contras": {"type": "string"},
            "custo": {"type": "string"}, "reversibilidade": {"type": "string"}, "horizonte": {"type": "string"},
            "pontuacao": {"type": "number", "description": "0–10"}},
            "required": ["opcao", "arquetipo", "pros", "contras", "custo", "reversibilidade", "horizonte", "pontuacao"]}},
        "estrategia": {"type": "object", "properties": {
            "arquetipo": {"type": "string"}, "tipo_jogo": {"type": "string", "description": "Dilema do Prisioneiro, Caça ao Veado, Chicken…"},
            "natureza_choque": {"type": "string", "enum": ["Temporário", "Permanente", "Incerto"]},
            "justificacao": {"type": "string"}}, "required": ["arquetipo", "tipo_jogo", "natureza_choque", "justificacao"]},
        "plano_acao": {"type": "object", "properties": {
            "imediato_0_30d": _actions, "tatico_3_6m": _actions, "estrutural_12m": _actions},
            "required": ["imediato_0_30d", "tatico_3_6m", "estrutural_12m"]},
        "alertas_precoces": {"type": "array", "items": {"type": "object", "properties": {
            "indicador": {"type": "string"}, "gatilho": {"type": "string"}, "acao": {"type": "string"}},
            "required": ["indicador", "gatilho", "acao"]}},
        "incertezas": {"type": "array", "items": {"type": "string"}},
        "fontes_usadas": {"type": "array", "items": {"type": "integer"}},
        "fontes_adicionais": {"type": "array", "items": {"type": "object", "properties": {
            "titulo": {"type": "string"}, "url": {"type": "string"}}, "required": ["titulo", "url"]}},
    },
    "required": ["nivel_alerta", "score_risco", "decisao_recomendada", "sintese_executiva", "factos_chave",
                 "matriz_impacto", "chokepoint", "alternativas", "estrategia", "plano_acao", "alertas_precoces",
                 "incertezas", "fontes_usadas"],
}
