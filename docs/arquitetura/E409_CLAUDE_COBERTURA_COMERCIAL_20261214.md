# E409 — Cobertura do Tibete e aceleração comercial (frente Claude, 14/12/2026 noite)

Branch: `claude-e409-cobertura-comercial-20261214`, criada a partir de `chatgpt-e409-integracao-20261214` @ `ef99ccc` (§868).
Não alterei a branch do ChatGPT nem a `main`. Não houve voz nova, IA paga, download de mídia, render integral nem publicação. Custo: US$ 0, só CI de metadados, sem segredos e fora do grupo `cofre-unico`.

## 1. Laboratório local (reproduz o CI exatamente)
- A restauração autenticada (produção 9 + 15 revisões + mapa local) leva 2,8 min a frio. O replanejamento offline leva **12 s** e dá o mesmo resultado do run 49417096678: 49,2 s, `INSUFFICIENT_MATCHED_FACTS_OR_TEMPORAL_CAPACITY`.
- Comandos, com `GITHUB_REF=refs/heads/chatgpt-e409-integracao-20261214` e `GH_TOKEN` só de leitura do cofre:
  ```
  python -m scripts.qa_e409_instalacao_real restore
  python -m scripts.qa_e409_laboratorio_integrado restore-inputs
  python -m scripts.qa_e409_laboratorio_integrado      # prepara stage_documental/e254 e replaneja
  ```

## 2. Causas efetivas das 21 recusas (diagnóstico conjunto)
Cada candidato recusado foi instrumentado, com área, ROI, dimensões e modo de enquadramento, e os originais foram inspecionados.

| Causa | Necessidades | Veredito |
|---|---|---|
| Panorama de paisagem com ROI revisada cobrindo o quadro inteiro; o recorte existente exige que a ROI caiba no recorte | n7_1 (foto aérea CC0 5184×3456), n2_2, n6_1 | **Defeito genérico.** A evidência de superfície é divisível. Corrigido (§3.2) |
| Vídeo 16:9 com "referentes separados fisicamente" (asa × montanha, avião × solo) | n9_2, n11_1, n1_2, n6_2, n7_1 | Recusa correta. Um recorte vertical cortaria a relação |
| Fonte de baixa resolução (1280×720, 1438×1080 em faixa) | n1_2, n6_1 | Recusa correta. O recorte exigiria ampliação de 1,5–1,9× |
| Janelas aprovadas por política antiga e hoje recusadas como contexto genérico (Pixabay, Alpes, San José) | n8_2, n4_1, n5_1 | Recusa correta pelo E408. O material não prova "o planalto" |
| Contexto genérico (Monte Fuji) | n8_1 | Recusa correta |
| **Frases do brief que a voz preservada nunca narrou** (f8:1, f10:1) | n10_3 (3,8 s contados) | **Defeito genérico.** A capacidade estava inflada. Corrigido (§3.1) |

Conclusão: o filtro de 45% está certo. O que faltava era capacidade honesta, um recorte legítimo de superfície e **material vertical específico**, que o acervo atual do Tibete não tem.

## 3. Correções genéricas implementadas
1. **Capacidade honesta com voz preservada** (`duracoes_medidas_e407.fora_da_gravacao`, `asset_first_e405._choose_one`). Quando a voz nova é proibida, uma frase ausente da gravação não segura imagem nem soma capacidade, porque o corte só remove frases e nunca as cria. Frases medidas em conjunto (f2:1 + f2:2) são reconhecidas por adjacência.
2. **Superfície divisível** (`superficie_divisivel_e409.py`, novo). Vale para referentes de terreno, relevo, paisagem, mar, nuvens etc., classificados pelo texto `mostrar` do brief. Qualquer termo de objeto ou relação veta a classificação. O recorte usa a janela de cover (9:16 → 4:5 → 1:1) **contida** na ROI revisada, com ampliação ≤ 1,25×. O renderizador não muda. Objetos e relações continuam na regra antiga.
3. **Triagem de pautas com capacidade vertical** (`descoberta_universal_rotas_e407`, `selecao_pautas_e407`). O Commons agora devolve dimensões, guardadas numa tabela lateral; a identidade dos leads não muda. Cada lead é classificado como capaz, parcial, incapaz ou desconhecida. Um beat real que só tem letterbox conta como "sem lead". Isso teria sinalizado o Tibete antes da produção.
4. **Triagem vertical por frase** (`scripts/triagem_vertical_e409.py`) e **preflight de âncoras de brief** (`scripts/preflight_ancoras_brief_e409.py`). Ambos usam só metadados, rodam no workflow próprio `claude-e409-triagem-vertical.yml` e não usam segredos.

## 4. Resultados medidos (laboratório local, mesma voz, mesmo filtro)
| Estado | Capacidade | Observação |
|---|---|---|
| CI 49417096678 / lab local base | 49,2 s | Inclui 3,8 s de f10:1, frase que não está na gravação |
| + capacidade honesta | **45,4 s** | Número real anterior |
| + superfície divisível | **49,2 s honestos** | f7:1 recuperada (n7_1 passa de 37,5% para 100% de ocupação) |

Faltam ~10,8 s. Não há mais material legítimo no acervo atual, como mostra a §2.

## 5. Material novo — só onde a necessidade foi comprovada (`benchmarks/e409/tibete_reparo_referencias.json`)
A triagem vertical (run 49423572275, US$ 0) encontrou arquivos **específicos do Tibete e com resolução para 9:16**:
- f11:1 (6,7 s) e f1:2 (3,4 s): série *Himalayas-Lhasa* (CC BY 2.5, 2048×1536 e 1536×2048, fotografada do avião a caminho de Lhasa) e ISS064-E-12602 (domínio público, 5568×3712);
- f2:2 (~4,4 s): *Tibet (MODIS 2017-12-19)* e *Tibetan Plateau (MODIS 2020-06-13)*, em domínio público e quase quadradas;
- f9:2 (2,2 s): *Landing at Lhasa airport* (3264×2448) e Tibet Airlines A319 em Lhasa (5217×3478).

Ganho potencial: até ~16,7 s, levando a ~65 s **se as revisões visuais aprovarem**. Custo: ~9 downloads + 9 revisões, sem busca ampla.
- **Sem candidato:** f9:1 ("contornar a região" exigiria uma rota verificável, e rota inventada não é aceitável) e f8:2 (não há asa em turbulência sobre o planalto). Ambas podem ser cortadas da voz preservada (corte de frase inteira, E409).
- **Depende de autorização do Heitor** (aquisição com visão). Nada foi baixado.

## 6. Pautas comerciais
| Pauta | Fatos | Visual vertical (metadados) | Estado |
|---|---|---|---|
| Hunga Tonga 2022 | **11/11 âncoras confirmadas** (run 49424309477) | gancho com 37 leads verticais (GIF Himawari-8 850×850; vídeos NESDIS 3840×2160 em domínio público); o beat "ilha antes/depois" tem 0 leads (trocar por satélite/ATLAS) | Brief pronto. O registro no portão comercial depende do Heitor |
| Mar de Aral | **11/11 âncoras confirmadas** (run 49425445795, após trocar worldbank.org, indisponível ao coletor) | gancho com 20 leads verticais (fotos de Moynaq em 2025, 7008×4672 e 4672×7008); sequência de satélite 2000–2018 | Brief novo: `benchmarks/e409/mar_de_aral_brief.json`, 17 frases e ~171 palavras (≈62–70 s) |
| Darvaza | — | gancho com 16 leads verticais; chamas de perto e "apagando" sem lead | Reserva |

A demanda de audiência continua não medida (YouTube e TikTok bloqueiam a coleta). É desconhecida, não zero.

## 7. Componentes compartilhados alterados (para o ChatGPT)
- `src/v4/formatos/filme_editorial.py::propor_recorte_foto`: um ramo **adicional** no fim, ativo só com `superficie_divisivel: True`. Sem esse sinal, o comportamento é idêntico.
- `src/v4/formatos/ponte_cobertura_filme.py`: o sinal é propagado em `ocupacao_cinematografica` e em `shot['photo_roi_candidate']`.
- `src/v4/formatos/asset_first_e405.py`: exclusão de frases fora da gravação, só com `CORINGA_E406_SEM_NOVA_VOZ=1`.
- Pedido de arte (ChatGPT): avaliar se uma relação objeto + paisagem pode usar recorte com o objeto parcialmente visível (ex.: asa Tibet Airlines 1438×1080 em 4:5 a 1,25×). É uma decisão de composição e não foi implementada.

## 8. Testes
- `tests/test_cobertura_e409_claude.py`: 8 testes novos, aprovados.
- Regressão ampla e2[4-9]x, e3xx e e40x: **1192 aprovados**. As mesmas 3 falhas já existiam na base `ef99ccc` (`test_aquisicao_dirigida_e405`, `test_composicao_e286::e290`, `test_recuperacao_pos_narracao_e405`).
- Teste técnico aprovado **não** é qualidade audiovisual comprovada. Nenhum quadro novo foi renderizado nesta rodada.
