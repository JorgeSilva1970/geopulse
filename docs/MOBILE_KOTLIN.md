# App móvel GeoPulse (Kotlin) — guia de arranque

A app móvel **não duplica lógica**: consome a API REST `geopulse-api` (FastAPI no Render). Toda a inteligência
(agente Claude, chokepoints, stress-test, sanções, fontes) vive no backend Python.

## Recomendação
| Opção | Quando escolher |
|---|---|
| **Kotlin + Jetpack Compose (Android)** | Gestores sobretudo em Android; precisa de câmara (fotografar faturas/guias → `/api/v1/audit`) e notificações push. |
| **Kotlin Multiplatform (KMP) + Compose Multiplatform** | Precisa também de iOS; partilha rede, modelos e cache. |
| Sem app nativa (web responsiva) | Fase inicial: a app Streamlit já funciona no telemóvel; avançar para nativo quando houver utilizadores regulares. |

## 1. Gerar o cliente Kotlin a partir da especificação
```bash
# a partir da raiz do repositório
npx @openapitools/openapi-generator-cli generate \
  -i docs/openapi.json -g kotlin -o mobile/geopulse-client \
  --additional-properties=library=jvm-retrofit2,serializationLibrary=kotlinx_serialization,useCoroutines=true
```
(Ou usar `https://<geopulse-api>.onrender.com/openapi.json` diretamente.)

## 2. Autenticação
Todas as rotas (exceto `/health`) exigem `Authorization: Bearer <GEOPULSE_API_TOKEN>`.
Guardar o token em `EncryptedSharedPreferences`; nunca no código.

## 3. Ecrãs sugeridos
1. **Alertas** — `GET /api/v1/alerts` (lista com nível, país, estado).
2. **Nova decisão** — formulário com `GET /api/v1/meta` (indústrias, atividades, operações, países) → `POST /api/v1/decision`.
3. **Auditoria por câmara/ficheiro** — `POST /api/v1/audit` (multipart: `ficheiro` + campos). Aceita JPG/PNG/PDF/XLSX/CSV/DOCX.
4. **Relatório** — render do JSON + botão PDF (`GET /api/v1/reports/{id}/pdf`).
5. **Watchlist** — risco (`/watchlists/{id}/risk`) e eventos (`/watchlists/{id}/events`).
6. **Triagem** — `POST /api/v1/screening`.

## 4. Push
Para notificações push, acrescentar ao cron `jobs/collect.py` o envio via Firebase Cloud Messaging (FCM) para os
alertas novos (`alerts.notify_pending`). Hoje os alertas saem por email/webhook.

## 5. Tempos de resposta
`/decision` e `/audit` com pesquisa web demoram 30–120 s: usar timeouts de 180 s no OkHttp e mostrar progresso.
