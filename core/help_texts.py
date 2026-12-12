"""Legendas de ajuda (ícone ❓ ao lado de cada campo) — fonte única, em PT-PT.

Cada texto responde a: o que é · como preencher · exemplo · que efeito tem na análise.
Para alterar uma legenda basta editar este ficheiro; as páginas usam HELP["chave"].
Suporta Markdown (negrito, listas, quebras de linha).
"""

HELP: dict[str, str] = {
    # ------------------------------------------------------------------ geral / barra lateral
    "password": "Palavra-passe definida pelo administrador na variável `APP_PASSWORD` (no Render: Environment).",
    "watchlist_sel": "Escolha o **conjunto de países** (e o perfil de empresa associado) que todas as páginas usam. "
                     "Pode ter várias watchlists, por exemplo uma por unidade de negócio ou por cadeia de abastecimento.",

    # ------------------------------------------------------------------ decisão
    "preset": "Carrega um **exemplo pronto** (indústria, operação, países, descrição) para ver como a app funciona. "
              "Depois de carregar, pode alterar qualquer campo antes de analisar.",
    "industria": "Setor principal da empresa. Ajusta os **inputs críticos, riscos típicos, KPIs, regulação** e o valor "
                 "por omissão da substituibilidade σ que o agente considera.\n\nEx.: *Automóvel*, *Farmacêutico*, *Software*.",
    "atividades": "Áreas da empresa afetadas pela decisão (pode escolher várias). Cada área acrescenta **perguntas-chave** "
                  "que o agente tem de responder.\n\nEx.: uma importação crítica envolve *Compras* + *Supply chain* + *Jurídico*.",
    "operacao": "Natureza da decisão. Define as **dimensões de risco prioritárias** da matriz de impacto (tarifas, sanções, "
                "câmbio, logística…). Se nenhuma encaixar, escolha *Outra decisão* e descreva-a.",
    "sede": "País onde a organização está sediada. Determina o **enquadramento regulatório** (ex.: sede na UE ativa a "
            "análise DiversifyEU, o controlo de duplo uso UE e o instrumento anticoerção).",
    "bloco": "Atalho para acrescentar de uma vez **todos os países de um bloco** (UE27, BRICS+, ASEAN, coligações EUA/China…) "
             "à lista de contrapartes.",
    "contrapartes": "Países de **origem, destino ou trânsito** da operação. Para cada um, o agente usa o Índice GeoPulse, os "
                    "eventos recentes do Radar e verifica regimes de sanções.\n\nInclua países de trânsito relevantes "
                    "(ex.: Egito, pelo Canal do Suez).",
    "urgencia": "Prazo em que a decisão tem de ser executada. Muda o tipo de recomendação: urgência **crítica** privilegia "
                "medidas imediatas e reversíveis; **estrutural** admite investimentos com custos afundados.",
    "descricao": "Explique a decisão **como explicaria a um colega**. Quanto mais concreto, melhor o relatório. Inclua:\n"
                 "- produto/serviço e códigos HS\n- % de dependência de um país/fornecedor\n- rota, Incoterm, moeda\n"
                 "- contraparte e prazos\n- o que o preocupa\n\nEx.: *Importar ímanes NdFeB da China (85% do consumo), "
                 "contrato anual de 2,5 M€, sem alternativa qualificada.*",
    "valor": "Montante da operação em euros (compra anual, venda, investimento). Usado para **dimensionar o stress-test** "
             "de margem. Deixe 0 se não souber; serão usados pressupostos por omissão, assinalados no relatório.",
    "omega_on": "Assinale se conhece a **quota do país ou fornecedor dominante**. Se não assinalar, a app tenta calculá-la a "
                "partir do documento anexado (BOM, faturas).",
    "omega": "**ω — quota dominante**: fração do input (ou das vendas) que depende de um único país/fornecedor. 0,85 = 85%.\n\n"
             "Acima de **0,50** com origem fora da UE ativa o alerta **DiversifyEU**. O dano de um corte cresce de forma "
             "**não-linear** à medida que ω se aproxima de 1.",
    "sigma": "**σ — substituibilidade (elasticidade de substituição)**: facilidade de trocar de fornecedor ou de input.\n\n"
             "- 1,1–1,5: quase insubstituível (litografia EUV, terras raras pesadas)\n- 2–4: substituível com custo e tempo\n"
             "- 5–10: commodity (petróleo, cereais)\n\nO valor por omissão depende da indústria.",
    "hs": "Códigos da Nomenclatura Combinada / Sistema Harmonizado (4 a 10 dígitos) dos produtos envolvidos. Permitem ao "
          "agente procurar **tarifas, medidas antidumping e controlos específicos**.\n\nEx.: *8505.11* (ímanes permanentes), "
          "*8542.31* (circuitos integrados). Consulte o Access2Markets da UE.",
    "nomes": "Nomes de **empresas, bancos, navios ou pessoas** envolvidos, separados por ponto e vírgula. São comparados com as "
             "listas de sanções OFAC e Reino Unido (e OpenSanctions, se configurado).\n\nEx.: *Baotou Rare Earth Co; Banco X*",
    "anexo": "Opcional. Um ficheiro que dê contexto à decisão: contrato, BOM, lista de fornecedores, faturas, proposta, "
             "fotografia de guia aduaneira. A app extrai países, códigos HS, moedas, Incoterms, cláusulas e quotas.",
    "web": "Quando ativo, o agente **pesquisa na web fontes atuais** (oficiais, institucionais, media) antes de redigir o "
           "relatório. Demora 1–3 min e tem custo de API; sem pesquisa, usa só os dados internos e o Radar.",

    # ------------------------------------------------------------------ auditoria
    "aud_file": "Qualquer documento da empresa: **CSV/Excel** (BOM, fornecedores, faturas, extratos de ERP), **PDF/DOCX** "
                "(contratos, propostas, cadernos de encargos), **JSON/XML** ou **imagem** (fotografia de fatura). PDFs "
                "digitalizados e imagens são lidos pelo Claude com visão.",
    "aud_sample": "Documentos fictícios para experimentar a auditoria sem usar dados reais.",
    "aud_paste": "Alternativa ao upload: cole o texto de um contrato, e-mail ou lista. Útil para cláusulas soltas.",
    "aud_industria": "Setor da empresa a que o documento pertence. Ajusta os riscos e a regulação considerados.",
    "aud_operacao": "Em que contexto o documento é usado (contrato de fornecimento, exportação, M&A…). Define as dimensões "
                    "de risco prioritárias.",
    "aud_pergunta": "O que quer que a auditoria responda. Pode manter o foco por omissão ou ser específico.\n\n"
                    "Ex.: *A cláusula de força maior protege-nos de um embargo dos EUA?*",
    "aud_nomes": "Entidades a triar em listas de sanções. É pré-preenchido com os fornecedores detetados na tabela; "
                 "acrescente ou retire nomes, separados por ponto e vírgula.",

    # ------------------------------------------------------------------ stress-test
    "receita": "Receita anual da empresa (ou da unidade de negócio afetada), em euros.",
    "margem_ebit": "Resultado operacional (EBIT) em % da receita, antes de qualquer choque. Ex.: 0,10 = 10%.",
    "materiais": "Peso dos materiais e inputs comprados na receita. Ex.: 0,45 = 45% da receita é gasta em materiais.",
    "margem_contrib": "Receita menos custos variáveis, em % da receita. É o que se perde por cada euro de venda perdido.",
    "s_in": "Fração dos **materiais** que vem do país/bloco afetado pelo choque. Ex.: 0,60 = 60% vem da China.",
    "s_out": "Fração das **vendas** destinada ao mercado afetado. Ex.: 0,20 = 20% das vendas vão para os EUA.",
    "stress_ind": "Indústria usada apenas para propor o valor por omissão de σ.",
    "repasse_in": "Parte do aumento de custos que consegue passar aos seus clientes. 0 = absorve tudo; 1 = repassa tudo.",
    "repasse_out": "Parte de uma tarifa de exportação refletida no preço ao cliente final. O resto é absorvido na sua margem.",
    "elasticidade": "Sensibilidade da procura ao preço. 1,5 = um aumento de 10% no preço reduz o volume em 15%.",
    "custo_capital": "Custo anual de financiar stock ou recebimentos atrasados (taxa de juro / WACC). Ex.: 0,08 = 8%.",
    "choques": "Cenários do stress-test — edite ou acrescente linhas:\n- **tarifa_import/export**: 0,25 = 25%\n"
               "- **atraso_dias**: atraso logístico\n- **perda_vendas_pct**: vendas perdidas por rutura (0,04 = 4%)\n"
               "- **corte_abastecimento**: corte total do país (usa a curva de chokepoint)\n"
               "- **pagamentos_bloqueados**: fração das vendas ao mercado com pagamentos retidos, durante **meses_bloqueio**",
    "tornado_cen": "Cenário cuja sensibilidade quer ver: cada parâmetro varia ±25% e mostra-se o efeito no EBIT. "
                   "As barras mais longas são os pressupostos que mais importa confirmar.",

    # ------------------------------------------------------------------ triagem
    "tri_nomes": "Uma entidade por linha: empresas, bancos, armadores, navios, pessoas. Use o nome legal completo e, se "
                 "conhecer, variantes (transliterações).",
    "tri_file": "Lista de fornecedores/clientes exportada do ERP. Depois escolha a coluna que tem os nomes.",
    "tri_col": "Coluna do ficheiro que contém os nomes das entidades a triar.",
    "tri_thr": "Semelhança mínima (0–100) para considerar uma possível correspondência. **Mais baixo** encontra mais variantes, "
               "mas gera falsos positivos; **mais alto** é mais restrito. 85–90 é um bom ponto de partida.",

    # ------------------------------------------------------------------ watchlist
    "wl_nome": "Nome da watchlist. Ex.: *Cadeia de abastecimento – fábrica de Aveiro* ou *Mercados de exportação 2027*.",
    "wl_grupos": "Acrescenta de uma vez os países de um grupo (UE27, G7, BRICS+, CPLP, chokepoints…). Pode depois retirar "
                 "países individualmente.",
    "wl_paises": "Países a vigiar continuamente: fornecedores, clientes, rotas de trânsito, localização de ativos e pessoas. "
                 "O Radar, os indicadores, o índice de risco e os alertas usam esta lista.",
    "wl_setores": "Setores em que a empresa atua. Ajudam o agente a avaliar a **relevância** das notícias.",
    "wl_temas": "Temas que orientam a recolha de notícias (sanções, tarifas, terras raras…). São convertidos em palavras-"
                "-chave de pesquisa.",
    "wl_custom": "Temas próprios, de preferência em inglês (cobertura mediática maior). Ex.: *gallium, port strike, CBAM*.",
    "wl_ind": "Indústria principal da empresa. Fica pré-selecionada no Simulador de decisão e na Auditoria.",
    "wl_hq": "País-sede. Define o enquadramento regulatório por omissão (UE, EUA, Reino Unido…).",
    "wl_acts": "Áreas de gestão que a app deve apoiar por omissão (compras, comercial, finanças, compliance…).",
    "wl_hs": "Códigos HS dos produtos críticos que compra ou vende. Usados nas decisões e na vigilância de medidas comerciais.",
    "wl_thr": "Gravidade mínima (1–5) de um evento para gerar um **alerta executivo**. 4 = só eventos graves; 3 = mais "
              "alertas, mais ruído.",
    "wl_perfil": "Descrição livre da empresa: o que faz, onde compra e vende, fornecedores críticos, restrições. O agente usa-a "
                 "para julgar a **relevância** de cada notícia e personalizar recomendações.",
    "exp_file": "Modelo Excel/CSV com a exposição por país (descarregue os modelos em branco acima).",
    "exp_editor": "Uma linha por país e tipo de exposição. **valor** em € (ou outra unidade comum). Os valores determinam o "
                  "**risco para a empresa** no Índice GeoPulse.",

    # ------------------------------------------------------------------ radar
    "rad_dias": "Quantos dias para trás procurar notícias e publicações. Mais dias = mais itens e recolha mais lenta.",
    "rad_gdelt": "GDELT: monitoriza media de todo o mundo em mais de 65 línguas. Boa cobertura, qualidade variável.",
    "rad_tone": "Calcula o **tom médio** (positivo/negativo) da cobertura de cada país; alimenta o Índice GeoPulse.",
    "rad_gen": "Notícias do Google News em inglês, filtradas por país e temas.",
    "rad_gpt": "Notícias do Google News em português (útil para Portugal, Brasil, PALOP).",
    "rad_feeds": "Comunicados diretos da ONU (UN News) e da OMC que mencionam os países da watchlist.",
    "rad_rw": "Relatórios de agências da ONU e ONG sobre crises humanitárias e conflitos. Requer `RELIEFWEB_APPNAME`.",
    "rad_grupos": "Publicações de governos, organizações multilaterais, think tanks e ONG, recolhidas por domínio oficial.",
    "rad_sel": "Países a recolher nesta execução (por omissão, todos os da watchlist). Menos países = recolha mais rápida.",
    "rad_fd": "Mostrar apenas itens publicados nos últimos N dias.",
    "rad_fs": "Gravidade mínima atribuída pela classificação: 1 = rotina … 5 = crítico/disruptivo.",
    "rad_fc": "Filtrar por categoria geoeconómica (sanções, tarifas, controlos à exportação, conflito…).",
    "rad_ft": "Filtrar pelo tipo de fonte (media, governo, multilateral, think tank, ONG).",
    "rad_fn": "Nível mínimo de credibilidade: **N1** só fontes oficiais; **N4** inclui todas.",
    "rad_q": "Pesquisa por texto no título e no resumo.",

    # ------------------------------------------------------------------ indicadores / risco
    "ind_code": "Indicador a comparar ao longo do tempo entre os países da watchlist.",
    "risk_w": "Peso deste componente no Índice GeoPulse. Os pesos são normalizados automaticamente; componentes sem dados "
              "são ignorados.",
    "rel_metric": "**Risco país**: risco do país em si. **Risco para a empresa**: combina o risco país com a exposição que "
                  "registou nesse país.",
    "rel_tipo": "Filtrar o histórico por tipo de análise guardada.",
    "alert_estado": "**novo**: ainda não lido · **visto**: lido · **tratado**: com ação decidida.",

    # ------------------------------------------------------------------ dependências
    "dep_sigma": "σ usado na simulação de corte: baixo = inputs pouco substituíveis. Ver legenda de σ no simulador.",
    "dep_file": "Modelo Excel/CSV com as importações (ou exportações) por produto e país. Colunas opcionais: hhi_mundial (C2) "
                "e rácio importações/exportações (C3).",
    "dep_editor": "Uma linha por produto × país. **valor** em €. **hhi_mundial** (0–1) = concentração das exportações mundiais "
                  "do produto (critério C2). **racio_imp_exp** = importações ÷ exportações do produto pelo seu país (C3).",
    "ck_w": "**ω — quota controlada** pelo país/fornecedor dominante. Acima de 50% ativa o alerta DiversifyEU.",
    "ck_s": "**σ — substituibilidade**. Com σ baixo, pequenas reduções de ω cortam muito o poder de coerção.",
    "cut_grp": "Simular um corte por um bloco inteiro (ex.: Coligação chinesa).",
    "cut_who": "Países que deixariam de fornecer. A tabela mostra, por produto, a quota perdida e o aumento de custo.",

    # ------------------------------------------------------------------ poder
    "pod_atores": "Países ou blocos com poder sobre a empresa (fornecedores críticos, mercados, reguladores).",
    "pod_peso": "Importância desta dimensão para a empresa (0 = irrelevante, 5 = crítica).",
    "pod_editor": "Para cada ator, 0–10:\n- **_ameaca**: quanto perde se **recusar** o que ele exige (perder mercado, inputs, "
                  "acesso a pagamentos)\n- **_incentivo**: quanto ganha ou mantém se **cumprir**\n\nO poder do ator é a "
                  "diferença que consegue criar entre os dois.",
    "pod_res": "Fração da alavancagem do ator que as suas alternativas neutralizam (2.º fornecedor, outros mercados, stocks). "
               "0 = nenhuma alternativa; 1 = totalmente protegido.",
    "pod_ret": "Capacidade de retaliar ou negociar (dimensão, importância como cliente, apoio do Estado/UE). 0–10.",
    "pod_coal": "Existência de parceiros (empresas, associações, países) com quem cooperar — base da 'caça ao veado'. 0–10.",
    "pod_perm": "Quão provável é o choque ser **permanente** (0 = passageiro, 10 = estrutural). Choques permanentes "
                "justificam investir em adaptação.",

    # ------------------------------------------------------------------ cenários / jogos
    "cen_x": "Incerteza crítica do eixo horizontal (algo importante e imprevisível). Pode substituí-la por uma do seu setor.",
    "cen_y": "Incerteza crítica do eixo vertical. Deve ser independente da do eixo X.",
    "cen_editor": "Edite cada cenário: nome, descrição, **probabilidade** (0–1; é normalizada) e **impacto na empresa** "
                  "(−10 muito negativo … +10 muito positivo).",
    "cen_opts": "Uma linha por opção estratégica; em cada coluna, a nota (−10…+10) da opção nesse cenário. A opção mais "
                "**robusta** é a que tem menor arrependimento máximo.",
    "jogo_preset": "Exemplos do webinar de H. Sander (Dilema do Prisioneiro, Caça ao Veado, Canadá vs. potências médias) "
                   "ou um caso empresarial.",
    "jogo_jog": "Nome de um dos dois decisores (empresa, país, concorrente, associação).",
    "jogo_s1": "Estratégia cooperativa (ex.: lutar em conjunto, co-investir, não confessar).",
    "jogo_s2": "Estratégia não cooperativa (ex.: aceitar sozinho, ficar no fornecedor dominante, confessar).",
    "jogo_payoff": "Ganho (ou perda, se negativo) de cada jogador para esta combinação de estratégias. Use qualquer escala "
                   "coerente (€, pontos, anos de prisão negativos).",

    # ------------------------------------------------------------------ briefing / fontes
    "ag_web": "O agente pesquisa a web em tempo real para complementar o Radar (custo adicional).",
    "ag_days": "Quantos dias de eventos do Radar são incluídos no contexto enviado ao agente.",
    "ag_focus_c": "Restringir o briefing a alguns países da watchlist. Vazio = todos.",
    "ag_focus": "A pergunta de decisão que o briefing deve responder.\n\nEx.: *Devemos transferir 30% das compras para o "
                "Japão nos próximos 12 meses?*",
    "fon_jur": "Filtrar o diretório pela jurisdição da fonte.",
    "fon_cat": "Filtrar por tipo de fonte (oficial, académica, think tank, media).",
    "fon_niv": "N1 oficial/regulatório · N2 institucional/académico · N3 media de referência · N4 outra.",
}

# Guias "Como preencher" mostrados no topo das páginas principais
GUIDES: dict[str, str] = {
    "decisao": "1. (Opcional) carregue um **cenário rápido** para ver um exemplo.\n"
               "2. Escolha **indústria**, **áreas de gestão** e **tipo de operação**.\n"
               "3. Indique **países contraparte** e **urgência**.\n"
               "4. **Descreva a decisão** em linguagem corrente (produto, %, contraparte, montantes, preocupação).\n"
               "5. Se souber, indique **ω** (quota dominante) e ajuste **σ**; acrescente códigos HS e entidades a triar.\n"
               "6. (Opcional) anexe um documento. Clique **Analisar**. O relatório fica guardado no histórico.\n\n"
               "Campos mínimos: indústria, tipo de operação e descrição. Os restantes melhoram a precisão.",
    "auditoria": "1. Carregue um ficheiro, escolha um exemplo ou cole texto.\n"
                 "2. Reveja a **pré-análise automática** (países, HS, cláusulas, concentrações), que é imediata e sem IA.\n"
                 "3. Indique indústria, contexto e pergunta, reveja as entidades a triar e clique **Executar auditoria**.",
    "stress": "1. Preencha os dados da **empresa** (receita, margens, peso dos materiais).\n"
              "2. Indique a **exposição** ao país/mercado afetado e σ.\n"
              "3. Ajuste o **comportamento** (repasse de preços, elasticidade).\n"
              "4. Edite os **choques** se quiser outros cenários. Os resultados atualizam-se de imediato.",
    "watchlist": "1. Dê um **nome** e escolha os **países** (pode usar grupos).\n"
                 "2. Indique **indústria, sede, áreas de gestão** e códigos HS críticos.\n"
                 "3. Escreva o **perfil da empresa**: é o que permite ao agente julgar a relevância das notícias.\n"
                 "4. No separador **Exposição**, registe quanto depende de cada país.",
    "triagem": "1. Clique **Atualizar listas** na primeira utilização (e depois semanalmente, ou deixe o cron fazê-lo).\n"
               "2. Escreva os nomes (um por linha) ou carregue uma lista.\n"
               "3. Ajuste o limiar e clique **Triar**. Qualquer correspondência exige verificação manual.",
    "dependencias": "1. Descarregue os modelos e preencha importações (e/ou exportações) por produto e país.\n"
                    "2. Carregue o ficheiro ou edite a tabela diretamente.\n"
                    "3. Leia os critérios C1–C4 e use **Simular corte** para testar cenários de rutura.",
}
