import streamlit as st

from core import config
from core.analytics.risk_index import DEFAULT_WEIGHTS, LABELS

st.title("📚 Metodologia & fontes")

st.markdown(f"""
### Quadro conceptual
O GeoPulse operacionaliza o quadro de **H. Sander, *Trade and Power: What Executives Should Know About Geoeconomics*
(Maastricht University / TH Köln, dez. 2026)**:

| Conceito | Onde está na app |
|---|---|
| Geoeconomia: sanções, tarifas, controlos à exportação, chokepoints, redes financeiras | Categorias do **Radar** |
| 4 motores: multipolaridade (China/EMDE), populismo, economia digital, recuo do hegemon | Prompt do **Agente** |
| Incerteza (EPU, GPR de Caldara & Iacoviello) | **Indicadores** e **Índice GeoPulse** |
| Dependências de importação/exportação (GeoDep, C1–C4) | **Dependências & chokepoints** |
| Poder não-linear de estrangulamento | Curva CES e **simulação de corte** |
| Poder = ameaça vs. incentivo (Clayton, Maggiori & Schreger) | **Poder** |
| Reações: resistência, aceitação, adaptação isolada, adaptação em cooperação | **Poder** e **Cenários** |
| Dilema do Prisioneiro → Caça ao Veado (Carney/Okubo) | **Teoria dos jogos** |
| Futuros: tempo dos monstros, guardrails, plurilateralismo, renascimento multilateral | **Cenários** |

### Para todas as indústrias e áreas de gestão
O **router de indústrias** (16 setores) e de **atividades** (12 áreas: compras, supply chain, comercial, produção, finanças,
compliance, jurídico, estratégia/M&A, tecnologia/dados, pessoas, ESG, seguros) adapta prompts, dimensões de risco, KPIs e
perguntas-chave. Os **14 tipos de operação** (importação, exportação, contrato, reconfiguração da cadeia, IDE, entrada em
mercado, M&A/licenciamento, pagamentos, rota logística, dados/cloud/I&D, concurso público, mobilidade, desinvestimento…)
definem as **8 dimensões de risco** prioritárias: tarifas & alfândega · cadeia & chokepoints · sanções & conformidade
extraterritorial (FDPR) · finanças, câmbio & pagamentos · investimento & regulação · PI, dados & ciber · logística & rotas ·
risco político, reputacional & ESG.

### Agente de decisão (pipeline auditável)
1. **Pré-análise determinística** — ω/σ e curva de chokepoint, GeoDep/DiversifyEU, risco-país GeoPulse, eventos do Radar,
   triagem de sanções, regimes de sanções, stress-test de margem, factos do documento.
2. **Pesquisa** — Claude com pesquisa web (fontes atuais com URL).
3. **Catálogo de fontes** — pesquisa + Radar + diretório verificado, cada fonte com nível N1–N4 calculado no servidor.
4. **Estruturação** — saída forçada em JSON Schema; só pode citar IDs do catálogo (URLs fora dele = "não verificada").
5. **Reconciliação** — score final = 60% modelo + 40% determinístico; números determinísticos prevalecem.
Sem chave de API, um motor local produz o mesmo relatório.

### Stress-test ("advogado do diabo")
Base · Choque moderado · Rutura severa (editáveis). Impacto no EBIT de tarifas de importação/exportação (com repasse e
elasticidade), corte de abastecimento (mín. entre custo de substituição CES e paragem da produção dependente), atrasos
logísticos e bloqueio de pagamentos. Tornado de sensibilidade ±25%.

### Índice GeoPulse
Pesos por omissão: {", ".join(f"{LABELS[k]} {v:.0%}" for k, v in DEFAULT_WEIGHTS.items())}.
Componentes normalizados 0–100; componentes sem dados são ignorados e os pesos renormalizados.
Risco para a empresa = √(risco-país × índice de exposição).

### Poder de estrangulamento
Com fornecedores agregados em CES (elasticidade σ > 1), perder a quota *s* aumenta o custo efetivo do input em
(1 − s)^(−1/(σ−1)) − 1. Ex.: σ = 3 → perder 50% custa +41%; perder 80% custa +124%; perder 95% custa +347%.

### Fontes automáticas
- **GDELT DOC 2.0** — media globais em 65+ línguas e tom médio (sem chave).
- **Google News RSS** — por país/tema e filtrado por domínios de governos, organizações multilaterais, think tanks e ONG.
- **UN News, OMC** — feeds RSS diretos.
- **ReliefWeb (ONU OCHA)** — relatórios de ONG/agências (requer `RELIEFWEB_APPNAME`).
- **Banco Mundial** — macro e Worldwide Governance Indicators.
- **GPR por país** — Caldara & Iacoviello.
- **Claude (Anthropic)** — classificação, interpretação, briefings e pesquisa web em tempo real.

### Fontes de consulta manual
InSnaps ({config.INSNAPS_URL}), ACLED, CrisisWatch, Global Trade Alert, CEPII/IFE GeoDep, OFAC, EU Sanctions Map.

### Limitações
Os media têm enviesamentos de cobertura e língua; a classificação automática pode errar; os indicadores estruturais
têm desfasamento anual. O GeoPulse é **apoio à decisão** — decisões de compliance de sanções, jurídicas ou de seguros
devem ser validadas por especialistas.

*Versão {config.APP_VERSION}*
""")
