"""Tradução de temas (PT) para palavras-chave de pesquisa (EN) e categorias de eventos."""

TOPIC_KEYWORDS_EN = {
    "sanções": ["sanctions"],
    "tarifas": ["tariffs", "trade war"],
    "controlos à exportação": ["export controls", "export ban"],
    "terras raras": ["rare earths"],
    "minerais críticos": ["critical minerals", "lithium", "cobalt"],
    "semicondutores": ["semiconductors", "chips"],
    "logística marítima": ["shipping", "port", "freight"],
    "estreito de Ormuz": ["Strait of Hormuz"],
    "canal de Suez / Mar Vermelho": ["Suez Canal", "Red Sea shipping"],
    "eleições": ["election"],
    "conflito armado": ["military", "conflict", "attack"],
    "regulação digital": ["digital regulation", "data rules"],
    "moeda / pagamentos": ["currency", "payment system", "SWIFT"],
    "energia": ["energy", "oil", "gas"],
    "investimento direto estrangeiro": ["foreign investment", "FDI screening"],
    "acordos comerciais": ["trade agreement", "trade deal"],
    "protestos / instabilidade": ["protests", "unrest", "coup"],
    "ciberataques": ["cyberattack"],
    "clima / eventos extremos": ["floods", "drought", "climate disaster"],
}

DEFAULT_KEYWORDS_EN = ["sanctions", "tariffs", "export controls", "trade", "election", "conflict",
                       "regulation", "supply chain"]

# Categorias usadas na classificação dos eventos (alinhadas com o quadro de H. Sander)
EVENT_CATEGORIES = {
    "sancoes": "Sanções",
    "tarifas": "Tarifas / guerra comercial",
    "controlos_exportacao": "Controlos à exportação / chokepoints",
    "cadeias_abastecimento": "Cadeias de abastecimento / logística",
    "energia_materias": "Energia e matérias-primas críticas",
    "conflito_seguranca": "Conflito / segurança",
    "politica_interna": "Política interna / eleições / instabilidade",
    "regulacao": "Regulação / digital / IDE",
    "financeiro_moeda": "Finanças / moeda / redes de pagamento",
    "acordos_cooperacao": "Acordos / cooperação plurilateral",
    "macroeconomia": "Macroeconomia",
    "outro": "Outro",
}


def keywords_for(topics: list[str] | None) -> list[str]:
    kws: list[str] = []
    for t in topics or []:
        kws += TOPIC_KEYWORDS_EN.get(t, [t])
    return list(dict.fromkeys(kws)) or DEFAULT_KEYWORDS_EN
