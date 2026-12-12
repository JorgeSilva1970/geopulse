# 🌐 GeoPulse 2.0 — Inteligência geoeconómica e apoio à decisão para todas as indústrias

Plataforma Python (Streamlit + FastAPI + PostgreSQL) que ajuda gestores de **qualquer indústria** e de **qualquer área de
gestão** — compras, supply chain, comercial/exportação, produção, finanças, compliance, jurídico, estratégia/M&A,
tecnologia/dados, pessoas, ESG, seguros — a decidir sob risco geoeconómico.

Pergunte *"o que implica decidir X?"* (comprar, vender, investir, assinar um contrato, mudar de rota, pagar noutra
moeda, alojar dados, contratar…) ou carregue um ficheiro: o GeoPulse emite um **Relatório de Alerta, Sugestão e
Decisão Justificada** com fontes referenciadas por nível de credibilidade.

Quadro analítico: H. Sander, *Trade and Power: What Executives Should Know About Geoeconomics* (Maastricht/TH Köln,
dez. 2026) · Clayton, Maggiori & Schreger (poder não-linear) · GeoDep (IFE-CEPII, C1–C4) · teoria dos jogos (Dilema do
Prisioneiro → Caça ao Veado).

## Módulos

| Grupo | Página | O que faz |
|---|---|---|
| Visão geral | 📊 Painel executivo | GEPU e GPR globais, alertas, mapa/ranking de risco, eventos críticos, últimas decisões |
| | 🌍 Watchlist, perfil & exposição | Países (grupos UE27, G7, BRICS+, CPLP, CPTPP, coligações EUA/China, chokepoints), indústria, sede, áreas de gestão, códigos HS, limiar de alerta, exposição por país |
| | 🚨 Alertas executivos | Alertas proativos com sugestão de mitigação; email/webhook; atalho "avaliar decisão" |
| **Decisão (IA)** | 🎯 Simulador de decisão | 16 indústrias × 12 áreas × 14 tipos de operação; cenários rápidos; anexo opcional; relatório completo + PDF |
| | 🗂️ Auditoria documental | CSV, XLSX, PDF (incl. digitalizado), DOCX, JSON, XML, TXT, imagens; extrai HS, países, moedas, Incoterms, cláusulas; HHI/DiversifyEU; triagem |
| | 🧪 Stress-test de margem | Base · Choque moderado · Rutura severa (editáveis); impacto no EBIT; tornado de sensibilidade |
| | 🛡️ Triagem de sanções | OFAC SDN + não-SDN, UK Sanctions List; OpenSanctions opcional (UE, ONU, PEP) |
| Inteligência | 📡 Radar | Media globais (GDELT, Google News), governos, multilaterais, think tanks, ONG; classificação IA; nível N1–N4 |
| | 📈 Indicadores · 🧭 Índice GeoPulse | Banco Mundial (WGI), GPR por país, índice composto com pesos ajustáveis e histórico |
| Análise estratégica | 🔗 Dependências & chokepoints | GeoDep C1–C4; calculadora ω/σ com calibrações; curva não-linear; simulação de corte |
| | ⚖️ Poder · 🧩 Cenários · ♟️ Jogos | Ameaça vs. incentivo; 4 futuros de Sander + robustez (minimax regret); PD vs. Stag Hunt |
| Conhecimento | 🤖 Briefing & conversa · 📑 Relatórios · 🔎 Fontes · 📚 Metodologia | Briefings, histórico em PostgreSQL, diretório verificado |

## Como o agente decide (pipeline auditável)
1. **Pré-análise determinística**: chokepoint (ω, σ) e DiversifyEU, risco-país, eventos do Radar, regimes e listas de
   sanções, stress-test de margem, factos do documento.
2. **Pesquisa** (Claude + pesquisa web): factos atuais com URL.
3. **Catálogo de fontes** numerado com nível de credibilidade calculado **no servidor** (N1 oficial · N2 institucional/
   académico · N3 media · N4 outra).
4. **Estruturação** com saída forçada em JSON Schema — só cita IDs do catálogo; URLs fora dele ficam "não verificadas".
5. **Reconciliação** de scores (60% modelo + 40% determinístico). Sem chave de API, um motor local gera o mesmo relatório.

Relatório: nível de alerta · decisão (AVANÇAR / COM CONDIÇÕES / ADIAR / NÃO AVANÇAR) · síntese · factos com fontes ·
chokepoint · matriz de impacto (8 dimensões) · stress-test · triagem · ≥4 alternativas pontuadas · estratégia (arquétipo,
tipo de jogo, choque temporário/permanente) · plano 0–30 d / 3–6 m / 12+ m · alertas precoces · incertezas · fontes.

## Arquitetura
```
app.py · views/            Interface web (Streamlit)
api/main.py                API REST (FastAPI) — app móvel Kotlin, ERP, BI   → /docs
core/engine/               decision · doc_parser · stress · schema · report_render
core/industries.py         router de indústrias, atividades, operações e dimensões de risco
core/credibility.py        motor de credibilidade de fontes (N1–N4)
core/sources/              GDELT, RSS, Banco Mundial, GPR, FRED, ReliefWeb, sanções
core/analytics/            dependências, índice de risco, poder, cenários, teoria dos jogos
core/alerts.py             alertas proativos + email/webhook
core/pdf_report.py         PDF executivo (reportlab, DejaVu)
jobs/collect.py            cron diário: recolha, classificação, índice, alertas, sanções (semanal)
docs/openapi.json          especificação para gerar o cliente Kotlin · docs/MOBILE_KOTLIN.md
```

## Executar localmente (VS Code)
```bash
python -m venv .venv && source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                      # ANTHROPIC_API_KEY, GEOPULSE_API_TOKEN…
streamlit run app.py                                      # interface
uvicorn api.main:app --reload                             # API → http://localhost:8000/docs
pytest -q
```

## Publicar (GitHub → Render)
```bash
git init && git add . && git commit -m "GeoPulse 2.0"
git branch -M main
git remote add origin https://github.com/JorgeSilva1970/geopulse.git
git push -u origin main
```
Render → **New → Blueprint** → repositório. O `render.yaml` cria `geopulse` (web), `geopulse-api` (API, token gerado
automaticamente), `geopulse-collector` (cron diário) e `geopulse-db` (PostgreSQL), na região de Frankfurt.
Preencher no painel: `ANTHROPIC_API_KEY`, `APP_PASSWORD` e, opcionalmente, `OPENSANCTIONS_API_KEY`, `RELIEFWEB_APPNAME`,
SMTP/webhook para alertas. Depois do 1.º deploy: página **Triagem → Atualizar listas** e **Indicadores → Atualizar**.

> Os planos indicados (starter, basic-256mb) têm custo; o cron é cobrado por minuto. Pode baixar para `free` em testes
> (o Postgres free expira ao fim de 30 dias e o serviço web free adormece).

## Variáveis de ambiente
Ver `.env.example`. Principais: `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL`, `ANTHROPIC_FAST_MODEL`,
`ANTHROPIC_WEB_SEARCH_TOOL` (por omissão `web_search_20250305`), `DATABASE_URL`, `APP_PASSWORD`, `GEOPULSE_API_TOKEN`,
`OPENSANCTIONS_API_KEY`, `SMTP_*`, `ALERT_EMAIL_TO`, `ALERT_WEBHOOK_URL`, `GEOPULSE_DAILY_BRIEFING`.

*Ferramenta de apoio à decisão: não substitui aconselhamento jurídico, de compliance de sanções ou financeiro.*
