# Auditoria de entrega — consolidação estrutural E405 (Claude, 03/12/2026)

Documento de referência para a auditoria independente. Tudo aqui é verificável por `git`, pelos testes citados e pelos
artefatos indicados. Nenhuma afirmação de execução real foi feita sem execução real.

## 1. Resumo executivo

| Item | Valor |
|---|---|
| Branch | `claude-consolidacao-estrutural-e405-20261203` |
| SHA inicial | `753eccc7c9e818bd4c372f2a70ceacde8ae0d574` (= HEAD de `atlas-direcao-visual-20261118` no início; nenhum commit posterior) |
| SHA final | ver `git log -1` da branch (o último commit é a documentação; a lista de commits de código está na seção 5) |
| `main` | `8d55069329dfa2f33cdf7b0502ca8101a1dd6c14` (inalterada) |
| Estado inicial | motor com componentes testados isoladamente, sem documentário inédito completo; 3 pautas de validação bloqueadas (estuário 81,1 s brutos, hidro 73,9 s, jubartes 22,8 s) |
| Estado final | 19 problemas do diagnóstico corrigidos no código com testes de regressão, 1 risco adicional corrigido (R08); **nenhum documentário produzido; nada validado na prática**; motor **não homologado** |

**Principais alterações** (14 commits de código, separados por problema): contrato temporal em quadros inteiros
(P06); checkpoints de originais grandes por segmentos (P08); checkpoints incrementais e quarentena de filmes reprovados
(P16/P20); classificação central de falhas de provedores, retentativa transitória no asset-first e narração resiliente
sem trocar a voz (P09/P15/P18); livro persistente de entrega no cofre (P21); seletor narrativo por dependência
semântica e metadado como prioridade (P02/P14); seleção global de mídia (P11); replanejamento após a narração medida
e sincronia por afirmação (P12/P13); fiscal determinístico de todos os quadros (P19); índice incremental do acervo
(P17); interface operacional canônica e inventário visual (P22/P03); memória de observações (P05); reconciliação de
reservas órfãs (R08); rendimento por fonte (P04).

**Pendentes**: P01 (parcial), P07, P10 (parcial), R01, R02 (publicação), R04, R10 e os novos P23–P26, P29.

**Limitações reais desta sessão**
- A rede da sessão só alcança registros de pacotes e GitHub; provedores de mídia, Gemini e Telegram são inacessíveis.
- O portão (`docs/arquitetura/PORTAO_CONSOLIDACAO_E405.json`) restringe a validação privada à branch
  `atlas-direcao-visual-20261118`; a branch isolada não pode executar o fluxo real e **o portão não foi alterado**.
- Nenhum workflow dispara em push desta branch (verificado programaticamente, seção 9): não há CI remoto; toda validação
  é offline e local.

## 2. Inventário da auditoria

| Medida | Valor |
|---|---|
| Arquivos versionados no início | 2.896 (`git ls-files` em `753eccc`) |
| Arquivos versionados no fim | 2.919 (+23 novos, nenhum removido) |
| `src/` / `src/v4/` / `src/v4/formatos/` | 394 / 267 / 223 arquivos |
| `scripts/` / `motor4/remotion/src/` / `motor4/scripts/` | 328 / 105 / 52 |
| `.github/workflows/` / `tests/` | 365 / 515 |
| Python em `src/`+`scripts/` | 654 |
| Python alcançável pela rota canônica E254 (análise automatizada de imports, inclusive tardios, a partir dos scripts do workflow) | 165 (lista reproduzível: script na seção 7) |
| Python não alcançável (legado, benchmarks, experimentos) | 489 — classificados só por análise automatizada de dependências; não revisados |

**Revisão integral (leitura linha a linha)** — 14 arquivos de código: `src/v4/formatos/asset_first_e405.py`,
`src/v3/pacote_biblioteca.py`, `scripts/documentario_telegram.py`, `scripts/qa_pixels_finais_e405.py`,
`scripts/recuperar_checkpoints_documentais.py`, `scripts/qa_documentario_integral_e254.py`,
`scripts/operacao_integral_e405.py`, `scripts/portao_validacao_privada_e405.py`,
`motor4/remotion/src/formatos/SceneGraphCoreE201.ts`, `.github/workflows/qa-documentario-integral-e254.yml`
(trechos de controle), `src/v4/orcamento_visao.py` (l. 26–162), `src/gemini.py` (l. 25–104),
`src/v4/formatos/ponte_cobertura_filme.py` (l. 180–461), `scripts/complemento_autonomo_e405.py` (trechos temporais).

**Revisão parcial** — `scripts/qa_revisao_documental_e247.py` (l. 100–260, 340–560, 780–888), `src/voz.py` (l. 37–160,
412–520), `src/v4/formatos/cena_declarativa_e202.py` (l. 280–570), `scripts/qa_pesquisa_documental_e246.py`
(transporte e variantes), `src/v4/descoberta_compartilhada_e405.py` (relatório), `src/v4/formatos/reuso_documental.py`
(relevância), `src/v4/formatos/autocorrecao.py` (estrutura), `scripts/cofre_release_resiliente.py`
(reaproveitamento de release), `scripts/validar_arquivo_documental.py`.

**Somente análise automatizada**: grafo de imports (165 ativos), gatilhos de todos os 365 workflows (seção 9),
`grep` dirigido para R03/R06/R07/R10.

**Não revisados**: os 489 módulos Python fora da rota canônica; componentes TSX de composição (`FilmeEditorial.tsx`,
`MotionEditorial`, `TaiwanProtectedLayout`) além da localização; documentação histórica além das seções vigentes de
`CONTINUIDADE_PROXIMO_CHAT.md` (§693–§718) e `ESTADO_CANONICO_MOTOR.md` (resumo e regras permanentes);
dependências vendorizadas e `node_modules`. Motivo: fora do caminho de execução ativo ou protegido sem possibilidade de
validação visual nesta sessão.

## 3. Matriz de problemas

Estados usados: NÃO INVESTIGADO, INVESTIGADO, CONFIRMADO, REFUTADO, IMPLEMENTADO, TESTADO, VALIDADO NA PRÁTICA,
PENDENTE, BLOQUEADO. **Nenhum item chegou a VALIDADO NA PRÁTICA** (seção 1, limitações). "TESTADO" significa testes
locais aprovados; quando o teste exercita o componente real (validador TS, FFmpeg) isso está dito.

| ID | Grav. | Diagnóstico confirmado no código (linhas no SHA inicial) | Causa raiz | Solução | Commit | Testes | Estado |
|---|---|---|---|---|---|---|---|
| P01 | Alta | `asset_first_e405.py` planeja dentro de fatos fixos do brief; seleção de pauta anterior à mídia (§710) | arquitetura roteiro-first residual | parcial: P02, P03, P13, P14 (dependências, inventário, sincronia, veto) | `bb459e8`, `764144d`, `0d55e16` | ver itens | IMPLEMENTADO (parcial) / PENDENTE: seleção prévia entre pautas autorizadas por capacidade comprovada |
| P02 | Alta | l. 288–310: `if not ids:break` e `if opt is None:break` descartam todas as frases seguintes do fato | prefixo contíguo obrigatório como proxy de coerência | `dependencias()`: frase depende da anterior só com anáfora/demonstrativo/conectivo ou `unit_dependencies` explícito; frases puladas auditadas | `bb459e8` | `test_selecao_narrativa_e405.py` (10 casos; reproduz o bloqueio — falha no SHA inicial) | TESTADO |
| P03 | Média | aquisição avalia viabilidade sem conhecer mapas/complementos; sem inventário com estados | estados implícitos espalhados | `operacao_e405.inventario()` com 9 estados; só revisado/validado credita; `inventario-visual.json` no E254 | `764144d` | `test_operacao_e405.py::test_inventario_*` | IMPLEMENTADO, TESTADO (o planejador ainda não consome o inventário durante a aquisição — PENDENTE) |
| P04 | Média | `Discovery.report` mede chamadas/pistas, não aquisição/aprovação | funil não medido | `rendimento_fontes()` + `rendimento-fontes.json` | `5e9b115` | `test_operacao_e405.py::test_rendimento_*` | TESTADO. NOAA individual: **não investigado com rede** (BLOQUEADO nesta sessão) |
| P05 | Média | `af_observe` (E247 l. 501–534) chama a IA sempre; `cache_documental` usa `mostrar`/`sujeito` (texto) como identidade | ausência de memória da observação | `memoria_observacoes_e405`: chave = SHA + janelas + frações + contrato + modelos + escopo do brief; registro é pista (`aprovacao=False`) e viaja nos checkpoints | `21eee18` | `test_memoria_observacoes_e405.py` (4) | TESTADO |
| P06 | Alta | `cena_declarativa_e202.py` l. 323, 494, 537, 565: `round(t,4)` → 7.4667 > 224/30; `SceneGraphCoreE201.ts` l. 50: `k.t>dur+1e-6` | serialização arredondada acima da duração exata | `tempo_quadros_e405.py`: quadros inteiros como autoridade; última chave = `frames/30`; nenhuma tolerância TS alterada | `46b0aa1` | `test_contrato_temporal_e405.py` (19), **inclui execução do `validateSceneV2` real transpilado com esbuild**; falha no SHA inicial | TESTADO (componente real) |
| P07 | Média | FilmeEditorial integra photo/video/atlas_map/animation_clip; motion graphics entram por módulos pós-voz separados | interfaces paralelas | nenhuma alteração: muda resultado visual protegido e exige comparação de pixels com as referências Taiwan, impossível aqui | — | — | INVESTIGADO / PENDENTE |
| P08 | Alta | `pacote_biblioteca.py` l. 9 `MAX_TOTAL=40_000_000`; E247 l. 857 `LIMITE_PACOTE_ORIGINAL` | teto arbitrário por pacote e por arquivo | partes planas ≤ 40 MB com SHA por parte, remontagem com SHA integral; pacote ≤ 400 MB; pacotes antigos válidos | `4cb707a` | `test_pacote_grande_e405.py` (5; **45,4 MB reais**) | TESTADO |
| P09 | Alta | E247 l. 149: qualquer texto com `429` encerra o provedor; voz/visão com políticas próprias | sem classificação comum | `provedores_e405.py` (9 categorias, `Rota`, backoff limitado) usado por E247, asset-first e voz | `4cf1590` | `test_provedores_falhas_e405.py` (19) | TESTADO |
| P10 | Média | 448 testes verdes sem filme | testes unitários sem incidentes reais | 14 novos arquivos de teste reproduzindo incidentes (vários falham no SHA inicial); render real FFmpeg; validador TS real | todos | seção 7 | IMPLEMENTADO (parcial): falta teste integral de 60 s com mídia real — BLOQUEADO |
| P11 | Alta | `ponte_cobertura_filme.py` l. 214–370 reserva gulosa | ordem das necessidades decide conflitos | `_tentar` puro + `planejar_global` (branch-and-bound com orçamento) só reordena; laço original continua autoridade | `306115f` | `test_selecao_global_e405.py` (5; caso mínimo falha no SHA inicial) | TESTADO |
| P12 | Alta | `qa_documentario_integral_e254.py` l. 137–140: `E254-TEMPO-CAPITULO` abandona o filme | sem replanejamento pós-voz | `replanejamento_temporal_e405.fronteiras_capitulos`: J/L-cut ≤ 36 quadros, dentro de [min, cap], voz preservada; diagnóstico seletivo | `0d55e16` | `test_replanejamento_temporal_e405.py` | TESTADO |
| P13 | Alta | `plano()` distribui quadros uniformemente no capítulo | sem vínculo frase↔imagem | asset-first registra `claims`; `subdivisoes_por_afirmacao` usa palavras medidas (≤ 0,5 s); `plano(…, subdivisoes=)` | `0d55e16` | idem | TESTADO |
| P14 | Média | `asset_first_e405.py` l. 391–394 veta vídeo sem correspondência textual antes de observar | veto por metadado | `metadata_decision`: MATCH > CATEGORY > SPARSE observados; só MISMATCH (metadado rico e de outro assunto) recusado | `bb459e8` | `test_selecao_narrativa_e405.py` (6 casos) | TESTADO |
| P15 | Alta | asset-first l. 376–379: falha vira `FALHA`/`failed_assets` para a sessão; `af_observe` marca arquivo após qualquer falha | falha técnica tratada como editorial | retentativa transitória limitada (2), `FALHA_TECNICA_PERSISTENTE` com `rejeicao_editorial=False`; observação só marca falha não transitória | `4cf1590`, `21eee18` | `test_provedores_falhas_e405.py` (4 casos de fluxo) | TESTADO |
| P16 | Alta | E247 l. 850–878 checkpoints só no `finally`; workflow l. 148–161 exige `revisao.json` | relatório gravado depois dos checkpoints | `checkpoint_incremental_e405.Checkpoints` (atômico, por inspeção), índice e manifesto sempre consistentes; arquivamento com `always()` sem `revisao.json` | `4e2af32` | `test_checkpoint_incremental_e405.py` (5) | TESTADO (passo do workflow não executado) |
| P17 | Média | `recuperar_checkpoints_documentais.discover` relê manifestos de até 1.200 releases | sem índice | deltas append-only na release `review-indice-acervo`; releases indexadas não baixam manifesto | `0464666` | `test_indice_acervo_e405.py` (4; cofre simulado: 2ª execução 0 manifestos) | TESTADO (upload real não executado) |
| P18 | Alta | `voz._tts_autorizada`: uma operação, chave principal | ponto único de falha | mesmo modelo/voz/pedido; retentativa transitória; 2ª chave já configurada em limite diário/credencial; cada tentativa contabilizada; livros legados 2/2/1 inalterados | `4cf1590` | `test_tts_autorizada_e289.py` (+4; 3 originais intactos) | TESTADO |
| P19 | Média | `qa_pixels_finais_e405.py` l. 13: 3 amostras fixas | sem camada determinística | `qa_deterministico_e405`: todos os quadros, pretos/congelados/duração/cortes, momentos ativos; obrigatório antes da IA no E254 e na entrega | `d5fa350` | `test_qa_deterministico_e405.py` (5, **filmes reais gerados e decodificados com FFmpeg**) | TESTADO (componente real). Amostragem da IA nos momentos ativos: PENDENTE (contrato 15/50/85 % mantido) |
| P20 | Alta | workflow l. 303–346: filme reprovado não arquivado | só o aprovado era preservado | passo `Quarentena privada de filme reprovado` + `quarentena_filme_e405`; entrega recusa filme em quarentena | `4e2af32` | `test_checkpoint_incremental_e405.py` (2) | TESTADO |
| P21 | Alta | `documentario_telegram.py` l. 79–98: intenção/recibo só no runner | estado local | `entrega_estado_e405.Livro` (7 estados, CAS no cofre) antes da chamada; ambígua bloqueia reenvio; reconciliação com evidência | `006f12f` | `test_entrega_persistente_e405.py` (6; reproduz runner perdido após aceite) | TESTADO |
| P22 | Média | entradas por benchmark; sem interface única | rotas por experimento | `python -m src.v4.operacao_e405 {estado,inventario,rendimento,selecionar}` | `764144d`, `5e9b115` | `test_operacao_e405.py` (7) | TESTADO |

### Riscos adicionais

| ID | Resultado | Estado |
|---|---|---|
| R01 Verificação factual | Fatos exigem só `https://`; a fala do asset-first é cópia exata das frases do brief (não inventa), e E202 recusa números ausentes dos fatos. Não existe verificação de que a URL sustenta a afirmação (datas, unidades, causalidade). | CONFIRMADO / PENDENTE (exige rede e IA) |
| R02 Direitos | `licenca_documental` exige procedência e mantém `rights_status: REVIEW_PENDING`; revisão privada nunca vira publicação (hold). Cadeia de publicação incompleta. | INVESTIGADO / PENDENTE para publicação |
| R03 Entradas externas | Transporte com hosts permitidos por provedor e política explícita de redirecionamento (`qa_pesquisa_documental_e246.py`); SHA em toda restauração; nomes de ZIP validados (novo teste de `../` em P08); prompts tratam metadados como dados e respostas passam por esquema estrito. Resíduo: injeção pode enviesar julgamento da IA, nunca executar. | INVESTIGADO (mitigado) |
| R04 Reprodutibilidade | Node com versões exatas; Python com `>=` em `requirements.txt` e `pip install` sem versão nos workflows. | CONFIRMADO / PENDENTE (P23) — não atualizado indiscriminadamente |
| R05 Workflows legados | Nenhum dos 365 dispara em push desta branch. `gerar-videos.yml` tem `schedule` diário (só roda a partir da `main`, rota de produção legada protegida). | INVESTIGADO / registrado (P29) |
| R06 Taiwan concorrente | `TaiwanProtectedLayout`/`BALANCED_PRIVATE_CANDIDATE` aparecem em `FilmeEditorial.tsx`, `aderencia_motor_e405.py`, `motion_postvoice_e3889.py`, `autocorrecao.py`. Nenhum compositor alterado. | INVESTIGADO (sem alteração) |
| R07 Memória/disco | `amostragem_documental` já usa fluxo e teto de quadros (E284); P19 decodifica em 54×96 cinza (≈5 KB/quadro); P08 remonta por streaming. | INVESTIGADO |
| R08 Reservas órfãs | **Confirmado e corrigido**: reserva aberta por run cancelado travava `reservar` para sempre em livro sem cota. `reconciliar_orfas` (pior caso, sem apagar, `ok=None`) chamado pela operação canônica. | TESTADO (`a5d7da2`, `test_reservas_orfas_e405.py`) |
| R09 Autocorreção | `autocorrecao.py` exige revalidação visual; replanejamento P12/P13 roda antes de `F.avaliar`, direção, sincronia medida e fiscais, que continuam obrigatórios. | INVESTIGADO |
| R10 Repetição semântica | A ponte só compara página/SHA e recibos de ação; arquivos distintos com conteúdo quase idêntico não são detectados (há hashes perceptuais só em módulos fora da rota). | CONFIRMADO / PENDENTE (P26) |

### Novos problemas

| ID | Descrição | Estado |
|---|---|---|
| P23 | Dependências Python não fixadas (R04) | PENDENTE |
| P24 | O portão e os filtros dos workflows impedem qualquer CI ou validação real numa branch isolada; consolidação só pode ser validada offline até a integração | BLOQUEADO (decisão do proprietário) |
| P25 | 22 testes já falham no SHA inicial (rotas V2/V2.1/V2.2/polvo/formatos, `.env.example`, prospecção NASA) e não estão nos portões dos workflows | PENDENTE (lista na seção 7) |
| P26 | Repetição semântica entre arquivos distintos (R10) | PENDENTE |
| P27 | Reserva órfã trava livro sem cota (R08) | TESTADO |
| P28 | `af_observe` marcava o arquivo como falho também em falha transitória | TESTADO (`21eee18`) |
| P29 | `gerar-videos.yml` agendado diariamente na `main` fora do contrato canônico | registrado, não alterado (protegido) |

## 4. Arquitetura anterior e posterior

**Antes**: E247 (aquisição+revisão) → `revisao.json` só no fim → entregas nativas → E254 (plano adaptativo/asset-first →
ponte gulosa → TTS de uma tentativa → `plano()` rígido por capítulo) → render → fiscal de 3 amostras → Telegram com
intenção local. Falhas técnicas viravam lacunas; falhas de tempo abandonavam o filme; filmes reprovados se perdiam.

**Depois** (mesmos componentes, coordenação consolidada):

- *Inteligência editorial (A)*: asset-first com dependências semânticas, observação priorizada por metadado,
  afirmações por capítulo; ponte com planejamento global (P02, P14, P13, P11).
- *Acervo (B)*: checkpoints incrementais e segmentados, memória de observações, índice incremental, rendimento por
  fonte (P16, P08, P05, P17, P04).
- *Orquestração (C)*: `operacao_e405` (estado verificável por SHA, invalidação seletiva, próximo comando),
  classificação de provedores, reconciliação de reservas (P22, P09, R08).
- *Narração e tempo (E)*: contrato de quadros inteiros, replanejamento pós-voz, sincronia por afirmação, TTS resiliente
  com identidade fixa (P06, P12, P13, P18).
- *Qualidade e entrega (F)*: fiscal determinístico antes do assistido, quarentena, livro de entrega persistente (P19,
  P20, P21).
- *Inteligência visual (D)*: sem alteração (P07 pendente).

**Contratos e estados novos**: `coringa.checkpoints.incremental.v1`, `coringa.film.quarantine.v1`,
`coringa.delivery.state.v1` (NAO_INICIADA→INTENCAO_REGISTRADA→ENVIO_INICIADO→CONFIRMADA | AMBIGUA→RECONCILIADA |
FALHA_COMPROVADA), `coringa.final.deterministic_review.v1`, `coringa.vault.index.delta.v1`,
`coringa.operation.state.v1`, `coringa.visual_inventory.v1`, `coringa.source_yield.v1`,
`coringa.replanejamento_temporal.v1`, `coringa.sincronia_afirmacao.v1`, `E405.observacao_pixels.v1`.

**Recuperação e invalidação**: checkpoints recuperáveis sem `revisao.json`; observações reaproveitadas por chave estável;
entrega retomada pelo livro do cofre; `operacao_e405 estado` marca `INVALIDADA_POR_DEPENDENCIA` tudo depois de um
artefato cujo SHA não confere e `AGUARDANDO_DEPENDENCIA` depois de etapa ausente/bloqueada.

**Recursos**: nenhuma cota cumulativa criada; contabilização por tentativa preservada; parada da rota só por limite
diário, credencial ou política; guarda de 3 falhas consecutivas mantida.

## 5. Arquivos alterados

| Arquivo | Funções | Antes → depois | Risco | Testes |
|---|---|---|---|---|
| `src/v4/formatos/tempo_quadros_e405.py` (novo) | `quadros`, `segundos`, `duracao_exata`, `serializar`, `validar_estados_ts` | — → contrato único | baixo | `test_contrato_temporal_e405.py` |
| `src/v4/formatos/cena_declarativa_e202.py` | `_estados`, `compilar`, `_cam_monotona` | `round(t,4)` → tempos derivados de quadros | baixo; chaves intermediárias com 6 casas (antes 4): interpolação idêntica a menos de 1e-4 s | idem + `test_e202_diretor_visual.py` |
| `src/v3/pacote_biblioteca.py` | `exportar`, `restaurar`, `extrair_checkpoint`, `_segmentar`, `_verificar_partes`, `_remontar` | teto 40 MB → partes verificáveis, teto 400 MB | médio (formato de pacote ampliado; antigo aceito) | `test_pacote_grande_e405.py`, `test_pacote_biblioteca_e250.py`, `test_checkpoint_e259.py` |
| `src/v4/checkpoint_incremental_e405.py` (novo) | `Checkpoints`, `recuperar_indice`, `escrever_atomico` | — | baixo | `test_checkpoint_incremental_e405.py` |
| `scripts/qa_revisao_documental_e247.py` | `inspect` (wrapper), `ask`, `af_observe`, `finally` | checkpoints no fim, parada por "429", sem memória de observação → incrementais, `Rota`, memória P05 | médio | E247, P05, P15, P16 |
| `scripts/quarentena_filme_e405.py` (novo) | `registrar`, `bloqueia` | — | baixo | P20 |
| `scripts/documentario_telegram.py` | `validar`, `entregar` | intenção local → livro do cofre; recusa quarentena e determinístico reprovado | médio (entrega) | `test_documentario_telegram.py` (inalterado, passa), `test_entrega_persistente_e405.py` |
| `src/v4/provedores_e405.py` (novo) | `classificar`, `Rota`, `espera_s` | — | baixo | P09 |
| `src/v4/formatos/asset_first_e405.py` | `dependencias`, `metadata_decision`, `_choose_one`, `run` | prefixo, veto, falha permanente → dependência, prioridade, retentativa; `claims` | médio (seleção editorial) | asset-first (17 originais passam), P02/P14/P15 |
| `src/voz.py` | `_tts_autorizada` | 1 tentativa → retentativa/2ª chave, mesma voz | médio (custo zero mantido; cada tentativa contabilizada) | `test_tts_autorizada_e289.py` |
| `src/v4/entrega_estado_e405.py` (novo) | `Livro`, `chave`, `armazem` | — | médio | P21 |
| `src/v4/formatos/ponte_cobertura_filme.py` | `_tentar`, `_reservar`, `_conflitam`, `planejar_global`, `preparar_cobertura`, `_distribuir`, `plano` | gulosa → planejada; `plano(subdivisoes=)` | alto (portão central; laço final preservado como autoridade) | 11 arquivos de teste da ponte (67) + P11 |
| `src/v4/formatos/replanejamento_temporal_e405.py` (novo) | `ajustar`, `fronteiras_capitulos`, `subdivisoes_por_afirmacao` | — | médio (altera pontos de corte de imagem até 1,2 s) | P12/P13 |
| `scripts/qa_documentario_integral_e254.py` | `main` | abandono → replanejamento; grava inventário e rendimento | médio | `test_documentario_integral_e254.py` |
| `scripts/qa_deterministico_e405.py` (novo) | `decodificar`, `analisar`, `main` | — | baixo (novo bloqueio pode reprovar filme) | P19 |
| `src/v4/indice_acervo_e405.py` (novo); `scripts/recuperar_checkpoints_documentais.py` | `discover`, `verified_download` | releitura total → índice | médio | P17 + `test_checkpoint_e259.py` |
| `src/v4/operacao_e405.py` (novo) | `estado`, `inventario`, `rendimento_fontes`, `selecionar` | — | baixo (somente leitura) | P22/P03/P04 |
| `src/v4/memoria_observacoes_e405.py` (novo) | `chave`, `registro`, `reutilizavel` | — | baixo | P05 |
| `src/v4/orcamento_visao.py`; `scripts/operacao_integral_e405.py` | `reconciliar_orfas`; `main` | travamento → reconciliação no pior caso | médio (escreve no livro) | R08 |
| `.github/workflows/qa-documentario-integral-e254.yml` | passos de arquivamento, quarentena, determinístico, entrega, índice | ver P16/P17/P19/P20/P21 | médio (não executado) | testes de estrutura em P16/P21 |

Commits: `46b0aa1` P06 · `4cb707a` P08 · `4e2af32` P16/P20 · `4cf1590` P09/P15/P18 · `006f12f` P21 · `bb459e8` P02/P14 ·
`306115f` P11 · `0d55e16` P12/P13 · `d5fa350` P19 · `0464666` P17 · `764144d` P22/P03 · `21eee18` P05 · `a5d7da2` R08 ·
`5e9b115` P04 · documentação (último commit).

## 6. Componentes preservados

| Componente | O que aconteceu |
|---|---|
| ATLAS | Nenhum arquivo do ATLAS alterado; ponte continua exigindo comprovante e geografia verificada. |
| Taiwan / FilmeEditorial / MotionEditorial / legendas | **Nenhum arquivo TSX/compositor alterado** (`git diff --stat 753eccc..HEAD -- motor4` vazio). Legendas continuam ligadas às palavras medidas. Única mudança com efeito visual possível: pontos de corte de imagem podem se mover até 1,2 s da fronteira da fala (P12) e alinhar-se ao início medido da frase (P13), sempre dentro da capacidade revisada — **não avaliado em pixels**. |
| Gemini TTS / voz | Mesmo modelo (`gemini-3.8-flash-tts`), mesma voz, mesmo pedido, estilo não injetado; só chave e momento da tentativa variam. |
| Animações 2D | Compilador de cena só mudou a serialização temporal (P06). |
| Biblioteca / cofre | Formato de pacote ampliado com compatibilidade; nada apagado; deltas de índice append-only. |
| Telegram | Bot, destinatário e credenciais intactos; o passo de entrega recebe apenas o token do cofre já usado. |
| Portões | `PORTAO_CONSOLIDACAO_E405.json` e `portao_validacao_privada_e405.py` **não alterados**; hold e bloqueio de publicação preservados. |

## 7. Testes e validação

Ambiente: Python 3.13.18, Node 22.23.5, FFmpeg 6.1.1; `pip install -r requirements.txt beautifulsoup4 pyyaml cairosvg
numba`; `npm ci --ignore-scripts --prefix motor4`. `cadquery` indisponível (1 erro de coleta em
`tests/test_cad_fechado_e17.py`, legado).

| Execução | Resultado |
|---|---|
| Baseline, suíte inteira no SHA inicial, sem `node_modules` | 2.997 aprovados, 40 reprovados, 63 ignorados, 1 erro de coleta |
| Baseline, as 40 reprovadas reexecutadas no SHA inicial com `node_modules` (worktree limpa) | **22 reprovadas pré-existentes**, 19 aprovadas |
| HEAD (`a5d7da2`; `5e9b115` só acrescentou P04, cujos testes foram rodados à parte: 26 aprovados), suíte inteira, mesmo ambiente | **3.125 aprovados, 22 reprovados, 62 ignorados, 1 erro de coleta**; as 22 reprovadas são **idênticas** às 22 pré-existentes (`comm` vazio nos dois sentidos) — nenhuma regressão |
| Testes novos (14 arquivos) | todos aprovados; os de P02, P06, P11, P14, P19 (quadros pretos) e P21 foram verificados falhando no código original |

Natureza das provas: **mock/fixture** para ponte, asset-first, entrega, operação; **componente real** para o validador TS
(P06, `esbuild` + `node`) e FFmpeg (P19: filmes sintéticos renderizados e decodificados; P08: 45,4 MB reais em disco).
Nenhum replay de checkpoint privado, nenhum render Remotion, nenhum áudio ouvido, nenhum documentário integral.

Falhas pré-existentes no SHA inicial (P25): `test_bloqueio_mapa_elementar_voz_final`, `test_etapa1_confiabilidade`
(1), `test_fase1_m1_m2_lote` (2), `test_fase3_acontecimentos` (1), `test_formatos` (4), `test_polvo` (1),
`test_projeto` (1), `test_prospeccao_video_nasa` (2), `test_v2` (2), `test_v21` (3), `test_v22_contrato` (1),
`test_v22_inedito` (2), `test_v25_matriz` (1).

Reproduzir o inventário de módulos ativos: o script em linha usado está descrito na seção 2 (BFS de `ast` a partir dos
`python -m` do workflow E254 mais `scripts/qa_revisao_documental_e247.py`).

## 8. Regressões visuais

Nenhum componente de composição foi alterado; nenhuma comparação de pixels foi feita (sem render Remotion nesta
sessão). Pontos ainda não avaliados visualmente: (1) cortes deslocados por P12/P13; (2) filmes que agora passam a ser
reprovados pelo fiscal determinístico (falso positivo possível em vídeo de câmera fixa com quadros idênticos ≥ 1,5 s).

## 9. Segurança e custos

| Verificação | Evidência |
|---|---|
| `main` intacta | `git ls-remote origin main` = `8d55069329dfa2f33cdf7b0502ca8101a1dd6c14` no início e no fim |
| Branch de referência intacta | `git ls-remote origin atlas-direcao-visual-20261118` = `753eccc7…` no início e no fim |
| Sem merge, rebase ou force push | histórico linear de 15 commits sobre `753eccc` |
| Hold / publicação | `PORTAO_CONSOLIDACAO_E405.json` inalterado (`production_hold: true`, `publication_allowed: false`) |
| Destinatário privado | `TELEGRAM_CHAT_ID`/`TELEGRAM_BOT_TOKEN` inalterados (teste `test_workflow_entrega_recebe_token_do_cofre_sem_mudar_destino`) |
| Segredos | nenhum segredo lido, impresso ou versionado |
| APIs pagas | nenhuma chamada a provedor algum nesta sessão; nenhuma rota paga habilitada; `caixa.faturamento('gemini')=='cota'` continua exigido |
| Autorizações | nenhuma criada ou ampliada; R08 fecha reservas no pior caso, sem liberar saldo |
| Gatilhos | análise de todos os 365 workflows: nenhum dispara em push desta branch |

## 10. Transferência para o ChatGPT

**Ordem recomendada de revisão**: `306115f` (P11, ponte — maior risco) → `0d55e16` (P12/P13, tempo) → `bb459e8`
(P02/P14, seleção editorial) → `4cf1590` (provedores/voz) → `006f12f` (entrega) → `4e2af32` (checkpoints/quarentena) →
`4cb707a` (pacotes) → `46b0aa1` (tempo TS) → demais.

**Fiscalização especial**: o J/L-cut de até 1,2 s (P12) é decisão editorial que o proprietário ainda não aprovou nesta
branch (conceito usado na rodada E284); o critério "SPARSE" de P14 (≤ 1 termo informativo); o novo bloqueio do fiscal
determinístico; `reconciliar_orfas` (escreve em livros reais).

**Próximos testes necessários**: (1) CI dos conjuntos do passo "Validar correcoes…" e multitema na branch integrada;
(2) replay sem IA de um checkpoint privado real (verifica P08/P16/P17 com o cofre); (3) render Remotion de uma cena
E202 de 224 quadros (P06 no render real); (4) execução privada autorizada de uma pauta, comparando com 47012025120;
(5) inspeção de pixels dos cortes P12/P13.

**Integração (após aprovação)**: `git checkout atlas-direcao-visual-20261118 && git merge --no-ff
claude-consolidacao-estrutural-e405-20261203`; incluir os 14 novos arquivos de teste no passo de validação do workflow
E254; rodar a suíte inteira e comparar com as 22 falhas pré-existentes.

**Rollback**: cada problema está num commit separado e reversível (`git revert <sha>`); P08 mantém leitura de pacotes
antigos; deltas do índice podem ser ignorados sem efeito (descoberta volta ao modo de releitura).

---

# SEGUNDA RODADA — CORREÇÕES DA AUDITORIA INDEPENDENTE

Partida: `33114a283ad75ac67c52ee2f4ba4a537cb4e9f10` (SHA auditado). Mesma branch. `main` e `atlas-direcao-visual-20261118`
inalteradas; sem merge; portão/hold/destino privado intactos; nenhuma API externa chamada (a sessão continua sem rede
para provedores: tentativas de `archive.org` e `images-api.nasa.gov` feitas por testes antigos foram recusadas pelo proxy).

**Mudança decisiva desta rodada**: o ambiente tem Chrome local; o Remotion renderiza aqui. Por isso houve render real
de 224 quadros e uma prova integral renderizada de 60,77 s.

Estados (separados, como pedido): IMPL = implementado; T-ISO = testado isoladamente; T-INT = testado em integração;
ART = validado com artefato real offline; PROV = validado com provedores reais; HOMOL = homologado editorialmente.
**Nenhum item chegou a PROV ou HOMOL.**

## R2.1 Índice incremental append-only (P17) — `f90042e`
- Defeito **confirmado**: `missing_files()` rejeitava assets remotos fora do pedido → 2º delta = `COFRE_ASSET_INESPERADO`.
- Correção: `cofre_release_resiliente.APPEND_ONLY` só para `review-indice-acervo` (nomes `indice-delta|base-<run>-<attempt>.json`);
  demais tags estritas; digest divergente = erro (sem sobrescrita); retomada de upload; adoção de release criada por escritor
  concorrente. `indice_acervo_e405`: ordem numérica, base consolidada a cada 20 deltas (leitura ≤ 1 base + deltas não
  incluídos), digest do manifesto verificado, localização exata da release, índice corrompido não bloqueia.
- Reprodução: `tests/test_indice_append_only_e405.py` (6) usa `archive()` real com transporte `gh` simulado; **falha no código
  anterior** (`COFRE_ASSET_INESPERADO` ×4) e passa depois. Cobre os 9 casos exigidos.
- Estado: IMPL, T-INT. Limitação: upload real ao cofre não executado (sem rede).

## R2.2 Telegram com posse exclusiva (P21) — `21c69a8`
- Defeitos **confirmados**: `iniciar_envio()` aceitava `ENVIO_INICIADO` de outra execução; `reconciliar()` não gerava recibo.
- Correção: `tentativa_id` gravado por CAS; só o dono chama a API, confirma ou marca ambígua; identidade = vídeo exato +
  impressão do destino (props não materiais não reenviam); `pre_recibo` gravado antes da chamada; reconciliação gera recibo
  compatível só com fatos registrados + `message_id` evidenciado (`reconciliado=True`).
- Testes: `tests/test_entrega_persistente_e405.py` (8; duas threads → **1 chamada**). 16 testes antigos de entrega intactos.
- Estado: IMPL, T-INT, ART (usado na prova integral com API simulada).

## R2.3 Orquestrador real (P22) — `4cc66d4`
- Defeito **confirmado** (só diagnóstico). Correção: `operacao_e405.Orquestrador` executa etapas com contrato, SHA de insumos e
  saídas, retomada, invalidação seletiva; `validar_brief` aceita brief inédito sem registro em código; autorizações separadas
  (externa, produção, publicação — publicação sempre bloqueada por padrão).
- Testes: `tests/test_orquestrador_e405.py` (9): brief inédito, interrupção/retomada, roteiro invalida áudio e dependentes
  (acervo preservado), recurso visual invalida só o afetado, saída adulterada refeita, externa/produção/publicação bloqueadas.
- Estado: IMPL, T-INT, ART (prova integral: 2ª execução reutilizou 6 etapas e refez só composição e fiscal).
- **Pendente**: o workflow E254 ainda não chama o `Orquestrador` (continua com seus passos); etapas de pesquisa factual,
  produção de complementos e arquivamento remoto real não estão no orquestrador.

## R2.4 Inventário no planejamento (P03) — **PENDENTE**. Inventário existe (1ª rodada) mas ainda não dirige a aquisição.

## R2.5 Otimização global como autoridade (P11) — **PENDENTE** (replanejar após falha na validação final, nativos e
afirmações centrais no objetivo). O planejamento da 1ª rodada funcionou na prova: 17/17 necessidades, 35 nós, exato.

## R2.6 Persistência remota durante a execução (P16) — `4cc66d4`
- Correção: `checkpoint_incremental_e405.ObjetosPersistentes` (objetos `obj-<sha256>` deduplicados + manifestos versionados
  append-only); `TransporteLocal` e `TransporteCofre` (tags `review-objetos-*`, append-only no arquivador); o orquestrador
  persiste cada saída e o próprio estado ao fim de cada etapa.
- Testes: perda total do diretório após acervo/narração/plano/render retoma do ponto válido; original grande enviado uma vez.
  Prova integral: diretório apagado após o fiscal → restaurado só dos objetos → **8/8 etapas reutilizadas, nenhum re-render**,
  mesmo SHA do filme.
- Estado: IMPL, T-INT, ART (transporte local). Pendente: transporte do cofre real; E247 ainda sincroniza só ao fim.

## R2.7 Reservas órfãs (R08/P27) — `1de1e69`
- Defeito **confirmado**. Correção: reservas registram `run-attempt`; só fecha com execução CONCLUIDA/CANCELADA pela API de
  Actions; ATIVA ou DESCONHECIDA preserva e reporta; pior caso contábil; CAS contra duplicação. Permissões do workflow não alteradas.
- Testes: `tests/test_reservas_orfas_e405.py` (8, os 6 casos exigidos + leitura da API). Estado: IMPL, T-ISO.

## R2.8 Fiscal determinístico com geometria (P19) — **PENDENTE**. Na prova real o fiscal deu PASS (1.823 quadros), mas os
falsos positivos/negativos apontados pela auditoria (quadro inteiro 54×96, legenda mascarando congelamento, mídia preta
sob cabeçalho) não foram corrigidos; a amostragem da IA nos momentos críticos também não.

## R2.9 Pós-narração (P12/P13) — `9acd465`
- Defeitos **confirmados**: palavras escolhidas pelas fronteiras de imagem; volta silenciosa à distribuição uniforme.
- Correção: fronteiras da fala (seleção de palavras) separadas das de imagem (alvo); início de afirmação localizado pelas duas
  primeiras palavras medidas; evidência mira o instante falado; sincronia incompleta bloqueia
  (`SINCRONIA_POR_AFIRMACAO_INCOMPLETA`); recuperação reaproveita alternativas revisadas da mesma afirmação e refaz a ponte
  antes de desistir.
- Testes: `tests/test_replanejamento_temporal_e405.py` (+5; 3 falham no código anterior). Prova integral: SINCRONIZADO.
- Estado: IMPL, T-INT, ART. Pendente: passos 4–6 do ciclo (produzir complemento, reorganizar afirmações, ajuste seletivo da fala).

## R2.10 Asset-first real (P01) — **PENDENTE**. R2.11 Eficiência de aquisição (P04/P05/P14/P15) — **PENDENTE** (métricas e
memória ainda não decidem a aquisição; NOAA não investigada com rede). R2.12 Renderizadores (P07) — **PENDENTE**.
R2.13 Repetição semântica (P26) — **PENDENTE**; a prova evidenciou a necessidade: `a5`/`a11` são o mesmo arquivo Commons e
`a6`/`a27` a mesma foto com recorte — excluídos manualmente do brief. R2.14 Verificação factual e direitos (R01/R02) — **PENDENTE**.

## R2.15 Contrato temporal, arquivos grandes, provedores
- **Render Remotion real de 224 quadros** (`CleanSceneGraphE405`): 224 quadros decodificados, 1080×1920, 30/1, 7,466667 s;
  animação com movimento e último quadro visível (`tests/test_render_224_e405.py`). Inspeção de pixels: a partir da metade da
  cena sintética da fixture, rótulos ("Bloco A/B") aparecem sem a forma visível — observação da fixture, não corrigida.
  Estado: ART. SHA de um render local: `6f2d1cce13ef5e31c377e428c3dad7c3896752535510ca67b64a463057a82309`.
- Arquivos grandes: fluxo completo segmentação → cofre → recuperação → uso pelo motor **não** testado ponta a ponta — PENDENTE.
- Provedores: sem rede; nada revalidado — PENDENTE/BLOQUEADO.

## R2.16 CI offline (P24/P25/P23) — `3034aa2`, `4b5b492`
- `.github/workflows/qa-consolidacao-offline-e405.yml`: só esta branch, `contents: read`, **sem nenhum segredo** (passo que
  falha se algum existir), confere hold; roda a suíte no SHA de referência **no mesmo runner** e só falha em falhas novas;
  contrato TS e render de 224 quadros; prova integral. Versões em `requirements-ci-e405.txt`.
- Execuções remotas: 47154242086 e 47154385827 (falha de instalação: pino de Pillow inexistente; apt desatualizado — corrigidos);
  47154745325 (suíte rodou; 61 "novas" eram diferenças de ambiente do runner — sem Playwright/cadquery — e 3 testes antigos de
  entrega quebrados pelo livro exigir token no Actions — corrigido com `CORINGA_CI_OFFLINE=1`). Resultado da execução seguinte:
  ver §R2.19.
- Falhas pré-existentes: 22 no ambiente local (lista em `docs/arquitetura/falhas_preexistentes_753eccc.txt`, rotas V2/V2.1/V2.2,
  polvo, formatos, `.env.example`, prospecção NASA + erro de coleta `cadquery`); classificação detalhada — PENDENTE.
- P29 (`gerar-videos.yml` agendado na `main`): não alterado; medida necessária: decisão do proprietário sobre manter o cron na
  produção legada enquanto o hold E405 vigora.

## R2.17 Prova integral offline ≥ 60 s — `3034aa2`
| Item | Resultado |
|---|---|
| Brief | inédito (`benchmarks/e405/prova_offline/brief_canais.json`), "Dois canais que encurtam o planeta", 9 afirmações |
| Mídia real | 2 vídeos Commons do Canal do Panamá (4 janelas), 5 fotos Commons do Ever Given/Suez, 7 rasters versionados (Natural Earth, Sentinel-2 2016, Blue Marble) |
| Simulado | revisão de visão (decisão sintética), **áudio sintético sem fala** (pulsos tonais por palavra, 1,86 palavra/s), API do Telegram |
| Portões reais que **recusaram** antes do ajuste do brief | mesmo fato com duas janelas sem ação distinta; rasters com mesma página (repetição); foto < 600 px; arquivo local de host fora da lista confiável |
| Filme | `8077d92c0728f3aedc696215d12dab2200a4694c08bfc510bf1b682e7f26d1a7` (idêntico em duas renderizações independentes), props `a0c8088830f71137aadcf3366a6c3224840ef5d5620a5e1ae761321399cc5cb3` |
| Medidas | 60,77 s (probe 60,779 s), 17 cenas, 540×960, com áudio, capacidade revisada 61,4 s |
| Fiscais | determinístico PASS (1.823 quadros); aderência por cena sem FAIL (PENDING semântico); sincronia por afirmação SINCRONIZADO |
| Persistência/retomada | 1ª execução falhou na composição (navegador); 2ª reutilizou 6 etapas; perda total → 8/8 reutilizadas, mesmo SHA |
| Entrega | código real de entrega com API simulada: 1 chamada, recibo `publicado=False`; publicação bloqueada |
| Folha de contato | `contato.jpg` SHA `24e07f455c271b123b17cf0ba107f0aaad40bb1f91758c5802b8184ca6889388` (não versionada: mídia de terceiros) |

**Inspeção dos pixels** (folha de contato, 21 amostras): identidade Taiwan presente em todas (CORINGA EXPLICA, linha dourada,
card, legendas brancas, fundo preto, rodapé "PRÉVIA TÉCNICA · DIREITOS PENDENTES · NÃO PUBLICADO"). Defeitos observados:
(1) **P30** — grupos de legenda atravessam a fronteira entre afirmações ("eclusas. Em março", "as Américas. Nas"); a regra é
compartilhada com o compositor (identidade protegida) e não foi alterada; (2) mídia horizontal ocupa faixa pequena no topo com
grande área preta (problema conhecido de escala útil); (3) raster Blue Marble em tela cheia por trás do cabeçalho.
Não é homologação editorial; o áudio não é voz. Casos contrastantes (engenharia/biologia) — PENDENTE.

## R2.18 Autocorreção integrada — **PENDENTE** (há o ciclo de recuperação temporal do E254 e a invalidação seletiva do
orquestrador; não há ciclo genérico defeito→causa→reexecução seletiva para mídia, enquadramento, animação e legenda).

## R2.19 Resultado final de testes e CI
- Local (HEAD antes da documentação): 3.154 aprovados, 23 reprovados, 62 ignorados — as 22 pré-existentes + 1 regressão
  real minha (ERR-105/106 apontavam para testes renomeados), **corrigida** em `4b5b492` (`test_v3_memoria` passa).
- **CI remoto offline, run 47157581769 (SHA `4b5b492`): SUCCESS.** Linha de base no mesmo runner (SHA 753eccc): 78 falhas/erros
  de ambiente e pré-existentes; HEAD: 2.990 aprovados, 74 reprovados + 23 erros de coleta (mesmo conjunto: **0 novas**, 0
  pré-existentes corrigidas). Contrato TS + render real de 224 quadros no runner: 20 aprovados. Prova integral de 60 s no
  runner: aprovada (2 min 26 s). Nenhum segredo presente no ambiente (passo de verificação aprovado).

## R2.20 Checkpoint técnico para retomada
Ordem sugerida: P19 com geometria (caixa de mídia por cena a partir do probe de texto + comparação com o original) e
amostragem da IA nos momentos críticos; P11 como autoridade com replanejamento; P03 no planejador; E254 chamando o
`Orquestrador`; P26 com hash perceptual; R01/R02 em contratos offline; P30 com comparação visual antes de alterar a legenda.

---

# TERCEIRA RODADA — INTELIGÊNCIA EDITORIAL E INTEGRAÇÃO OPERACIONAL

Partida: `bd4b39eecec975cccca793f0ff0d7eb8d1ad1fc5`. Mesma branch. `main` (`8d55069…`) e `atlas-direcao-visual-20261118`
(`753eccc…`) inalteradas; sem merge, sem force push; portão E405, hold, destinatário Telegram e livros intactos. Sessão
**sem rede para provedores** (proxy recusa `oceanexplorer.noaa.gov`, `commons.wikimedia.org`): nenhuma chamada externa.

Simulado nesta rodada, e somente isto: provedores de busca, visão (respostas por anotação do arquivo), produtores nativos
(validação técnica real com FFmpeg/PIL), narração (pulsos tonais, **sem voz**), cofre remoto (`TransporteLocal`, mesmo
contrato) e Telegram. **Não simulados**: diretor, planejador global, repetição semântica, contratos factual/direitos,
persistência, invalidação seletiva, composição FilmeEditorial, render Remotion, fiscais.

Estados: IMPL · T-ISO · T-INT · ART (artefato real offline) · PROV (provedores reais) · HOMOL. **Nenhum item chegou a PROV
ou HOMOL.**

## R3.A1 Asset-first verdadeiro (P01) — `2b5123f`
- Estado inicial: `asset_first_e405` operava dentro de frases/necessidades prontas; escolha de pauta inexistente.
- Causa raiz: não havia um diretor que construísse a narrativa a partir de fatos verificados e evidências disponíveis.
- Solução: `src/v4/diretor_editorial_e405.py` — modo **pauta automática** (`sondar` sem aquisição: fatos verificados,
  acervo, promessa de metadados deduplicada, capacidade nativa; chave lexicográfica: todas as centrais sustentáveis →
  nº de centrais → viabilidade ≥ mínimo → qualidade; **volume bruto não entra**) e **tema solicitado** (assunto e título
  preservados; afirmação não essencial sem suporte sai; essencial sem suporte vira lacuna precisa, nunca troca de assunto).
  `_narrativa` monta capítulos/afirmações só com o que é sustentado.
- Integração: etapa `direcao` da rota canônica (`src/v4/rota_canonica_e405.py`).
- Testes: `tests/test_diretor_editorial_e405.py` (pauta com MAIS volume bruto perde para evidência melhor; tema mantido
  com afirmação só-URL removida). Evidência: caso A — Caracas 14 resultados brutos, 1/2 centrais sustentáveis; Panamá 13
  brutos, 5/5 → Panamá escolhida.
- Estado: IMPL, T-INT. Limitação: a sondagem não estima duração editorial além de 3 candidatos únicos por necessidade.

## R3.A2 Inventário como autoridade de planejamento (P03) — `2b5123f`, `7d3f4bd`
- Causa raiz: inventário era relatório posterior (`operacao_e405.inventario`).
- Solução: inventário operacional no diretor com os 9 estados; hierarquia **por natureza genérica** da necessidade
  (`localizacao`, `mecanismo`, `acao_especifica`, `registro`, `dado`, `contexto`), não por assunto; potencial nunca creditado,
  mas decide a próxima ação (ATLAS primeiro para território; complemento explicativo após 2 buscas reais sem ganho; ação
  específica exige vídeo real, nunca complemento, foto rejeitada sem aquisição).
- Testes: território resolvido por ATLAS sem nenhuma inspeção de filmagem; mecanismo Suez recebe diagrama existente após
  vídeos do Panamá serem rejeitados (`NAO_MOSTRA_O_REFERENTE`); jubartes: genérico `ACAO_SOLICITADA_NAO_OBSERVADA`, animação
  `REPRESENTACAO_NAO_E_REGISTRO`, só a janela 3,0 s aprovada, nativos nunca acionados.
- Estado: IMPL, T-INT. No E254 real, `inventario_diretor` aplica a mesma `POLITICA` à saída do executor E247 (ver B1).

## R3.A3 Eficiência real da aquisição (P04/P05/P14/P15) — `2b5123f`, `d9794af`
- Solução: ciclo por lacunas (acervo → nativo pela hierarquia → provedores ordenados por `Rendimento` [especialista,
  utilidade, bônus de exploração; sem histórico ≠ reprovação; baixo rendimento só pula consulta nova com ≥ 3 consultas, 0
  aprovados e 0 adquiríveis] → promessa por metadados → aquisição só do promissor → janelas → decisão → parada quando a
  cobertura é comprovada). Cache de consultas persistido entre etapas; memória de observações (`memoria_observacoes_e405`)
  reutilizada; **equivalência perceptual antes da visão** (cópia redimensionada não é reinspecionada). Classes de falha:
  as 9 pedidas; falha temporária com uma retentativa; limite do provedor esgota só aquela fonte.
- NOAA: `src/v4/provedores_reais_e405.py` envolve `galerias_oficiais_e356` (página → recibo individual → variante direta)
  e mapeia falhas. Sem rede: contrato offline (`tests/test_provedor_noaa_contrato_e405.py`), status
  `CONTRATO_OFFLINE_VALIDADO_REDE_NAO_VALIDADA`. **NOAA não declarada funcional.**
- Comparação quantitativa (mesmo diretor, `otimizar=False` × `True`; provedores simulados — **não é ganho externo real**):

| Caso | Consultas | Aquisições | Chamadas de visão |
|---|---|---|---|
| A geografia | 30 → 20 | 6 → 2 | 8 → 2 |
| B engenharia | 4 → 4 | 6 → 5 | 6 → 5 |
| C biologia | 10 → 7 | 12 → 8 | 14 → 10 |
| C com memória persistida (2ª execução) | — | — | 10 → **0** |

- Estado: IMPL, T-INT. PROV pendente (rede).

## R3.A4 Planejamento global como autoridade (P11) — `79b09c3`
- Causa raiz: o planejamento só reordenava candidatos; a seleção final continuava gulosa.
- Solução: `src/v4/planejador_global_e405.py` (branch-and-bound com objetivo lexicográfico: centrais → cobertura com
  dependências → viabilidade temporal → qualidade → diversidade → segundos brutos → preferência; orçamento por capítulo
  medido) e `resolver()` (planeja → valida só as escolhas, com cache → remove a opção reprovada → **recalcula globalmente**;
  `retorno_guloso: False`; diagnóstico por necessidade). `ponte_cobertura_filme.preparar_cobertura` usa o resolver como
  autoridade; todas as verificações de bytes, janelas, proveniência, direitos e pertinência (`_tentar`) preservadas;
  necessidades opcionais não bloqueiam (`lacunas_opcionais`). Revalidação das revisões do diretor recomputa o vínculo
  necessidade|SHA|janela a partir dos bytes.
- Testes: `tests/test_planejador_global_e405.py` (os 8 obrigatórios + dependência + ponte); suítes antigas da ponte
  (85 testes) inalteradas e aprovadas.
- Estado: IMPL, T-INT, ART (prova de 60 s).

## R3.A5 Repetição semântica (P26/R10) — `79b09c3`
- Solução: `src/v4/repeticao_semantica_e405.py` — dHash, ORB + homografia (recortes), 3 amostras por janela de vídeo,
  referentes e ações revisados (ganho informativo). Integrado como **conflito** do planejador e como economia de visão no
  diretor.
- Evidência real: detecta `a5/a11` (mesmo arquivo Commons) e `a6/a27` (recorte), excluídos À MÃO na 2ª rodada, além de
  `a0/a10` (mesmo diagrama com legendas em árabe) e `a22` (outro recorte de `a5`); **0 falsos positivos** nos demais pares
  de 18 imagens reais (153 pares).
- Estado: IMPL, T-INT, ART.

## R3.A6 Verificação factual e direitos (R01/R02) — `2b5123f`
- Solução: `src/v4/contratos_editoriais_e405.py` — afirmação só é `VERIFICADA_DOCUMENTALMENTE` com documento local de SHA
  conferido contendo o trecho literal, valor/unidade/data/local sustentados, sem contradição aberta; URL sozinha =
  `FONTE_SEM_EVIDENCIA_DOCUMENTAL`. Direitos: licença nunca inferida; licença declarada = uso privado pendente;
  publicação só com registro explícito vinculado ao SHA; `portao_producao` consome os estados e o hold.
- Integração: etapa `pesquisa_factual` e o diretor (afirmação não verificada não sustenta narrativa).
- Limitação: as pautas reais registradas (E254) só têm URLs; no perfil real o estado é registrado, e a produção
  permanece fechada pelo hold — a pesquisa precisa anexar documentos antes de qualquer liberação.
- Estado: IMPL, T-INT (documentos-fixture locais). Nenhuma verificação externa feita.

## R3.B1 Orquestrador no E254 (P22) — `7d3f4bd`
- Solução: `src/v4/rota_canonica_e405.py` + `scripts/rota_canonica_e405.py`. Perfil offline executa a rota inteira
  (brief → pesquisa factual → diretor → seleção global com o diretor no laço → roteiro → narração → planejamento temporal
  → composição → fiscais → arquivamento). **E254**: os passos de cobertura, inventário/decisão do diretor, entregas
  nativas, roteiro/voz e render/fiscais agora rodam como etapas do `Orquestrador` (`real <raiz> <etapa>`); o render foi
  extraído **verbatim** para `scripts/render_integral_e254.sh`. Autorização: `operacao_e405.autorizacao_efetiva` usa o
  portão privado existente + hold; o chamador só restringe.
- Limitação honesta: no perfil real, aquisição e revisão de visão ainda são executadas pelo `qa_revisao_documental_e247`
  como **interface** real (rede, Gemini, livros); o laço interno de aquisição do E247 ainda não foi migrado para o diretor.
  Compartilhados de fato: planejador global/repetição semântica (via ponte), hierarquia do diretor, contratos, tempo,
  composição, fiscais e persistência.
- Testes: `tests/test_rota_canonica_e405.py` (workflow usa a rota; mesma lógica nas duas rotas; brief inédito sem código;
  externa bloqueada; chamador não amplia; produção e publicação bloqueadas; retomada; invalidação seletiva).
- Estado: IMPL, T-INT, ART (offline). Execução real do E254 não feita (branch não autorizada pelo portão; sem rede).

## R3.B2 Persistência incremental efetiva (P16) — `3bed766`
- Causa raiz: chave por nome de arquivo, manifesto novo perdia referências, seq concorrente sobrescrevia, objeto remoto
  confiado sem conferência, JSON persistido sem os arquivos referenciados.
- Solução: `ObjetosPersistentes` com caminhos relativos, dependências de JSON, manifestos `manifesto-<seq>-<escritor>-
  <digest>` mesclados (parciais/corrompidos ignorados e reportados), objeto remoto conferido e reenviado com outro nome se
  corrompido, restauração só do que falta; estado do diretor persistido após cada etapa.
- Testes: `tests/test_persistencia_objetos_e405.py` (8) e a retomada da rota: perda total após aquisição/revisão/
  complemento/narração → restauração → 6 etapas reutilizadas → plano adulterado → **reexecutado com os originais
  recuperados** (preflight relê e confere cada SHA). Prova de 60 s: perda total após o render → tudo reutilizado →
  composição invalidada → **re-render real** a partir dos originais recuperados.
- Estado: IMPL, T-INT, ART (transporte local). Cofre real: `TransporteCofre` ligado no passo de cobertura do E254, não
  executado.

## R3.B3 Arquivos grandes (P08) — `3bed766`
- Vídeo real de 84 MB (1920×1080, sem reduzir qualidade) → segmentos ≤ 40 MB → manifesto → perda → remontagem → SHA
  conferido → `ffprobe` (1920 px) → segmento adulterado detectado. Reabrir não reenvia. Estado: IMPL, T-INT (transporte
  local com o contrato real).

## R3.B4 Recuperação pós-narração (P12/P13) — `7d3f4bd`
- Solução (etapa `planejamento_temporal`): (1) cortes semanticamente admissíveis (tomadas extras de uma afirmação cujo
  mínimo revisado excede a fala); (2) alternativas já revisadas via seleção global; (3) replanejamento global com o
  orçamento medido de cada capítulo; (4–5) o diretor adquire/produz **só** o que falta por afirmação (nunca repropõe a mesma
  janela); (6) reorganização de afirmações não essenciais; sem esticar, congelar ou repetir. Voz e legendas inalteradas.
- Resultado: prova de 60 s SINCRONIZADO; casos A/B/C terminam com diagnóstico preciso por afirmação
  (`diagnostico-temporal.json`) quando o catálogo não tem mídia suficiente para a fala — não mascaram.
- Pendente: regenerar áudio seletivamente (passo 7) não implementado.

## R3.B5 Precisão do CI (P24/P25) — `7d3f4bd`, `6da0932`
- Solução: ids completos com parametrização, falha × erro × erro de coleta × ignorado, suíte vazia/incompleta reprova,
  testes ausentes reportados, lista de **obrigatórios** (`docs/arquitetura/testes_obrigatorios_e405.txt`) que precisam ter
  executado e passado. Workflow offline atualizado (timeout 120 min). Testes: `tests/test_ci_comparador_e405.py`.

## R3.C Três casos contrastantes (mesmo motor) — `docs/arquitetura/evidencias_e405_r3/casos_contrastantes.json`
Gerado por `python -m scripts.casos_contrastantes_e405`. Decisões até a seleção global concluídas nos três; o tempo
termina em diagnóstico por falta de mídia no catálogo (comportamento correto).

| | A geografia (pauta automática) | B engenharia (tema obrigatório) | C biologia (tema obrigatório) |
|---|---|---|---|
| Pauta | Panamá (Caracas descartada: 1/2 centrais) | Suez, tema preservado | Jubartes, tema preservado |
| Modalidades | ATLAS para 4 necessidades territoriais sem buscar filmagem; vídeo real para navios | diagrama existente após 2 buscas reais sem ganho; foto real | só vídeo real; janela 3,0 s |
| Rejeições | referência sem arquivo | vídeos de outro canal (`NAO_MOSTRA_O_REFERENTE`), metadados irrelevantes | genérico, animação, foto, cópia perceptual |
| Conflitos | `p2n2` janela/mesmo fato → alternativa adquirida, resolvido na 3ª rodada do laço | `s2n1` repete o diagrama de `s1n1` (inclusive a versão árabe) → afirmação não essencial reorganizada | — |
| Afirmações | p4 (opcional) reorganizada | s4 só-URL removida; s2 reorganizada | j2 sem registro real removida |
| Resultado | diagnóstico: p2 fala 3,76 s × mínimo de 2 vídeos 6,0 s (1 vídeo 3,0 s não cobre) | diagnóstico: s1/s3 faltam 6,4/5,4 s | diagnóstico: j1 faltam 4,5 s |

## R3.D Prova integral offline ≥ 60 s pela rota compartilhada com o E254
`tests/test_prova_rota_canonica_60s_e405.py`, fixture `benchmarks/e405/casos_contrastantes/prova_60s_canais.json`
(catálogo com duplicatas a5/a11/a22 e a6/a27, diagrama em árabe, foto NASA sem licença declarada, foto a6 com 486 px).
O diretor decidiu; o planejador rejeitou a6 (`QUALIDADE_INSUFICIENTE`) e duas janelas do mesmo fato, e o laço com o
diretor resolveu na rodada seguinte. Filme: 60,77 s (probe 60,779 s), 17 cenas, 540×960, áudio **sintético sem fala**,
fiscal determinístico PASS, sincronia por afirmação SINCRONIZADO; bytes do MP4 não idênticos entre renders (Remotion),
props idênticas. Folha de contato inspecionada: identidade Taiwan presente em todas as amostras; nenhuma das duplicatas
aparece; defeitos conhecidos (P30 legenda atravessando afirmações, faixa preta em mídia horizontal) inalterados — fora do
escopo. A prova anterior (`tests/test_prova_integral_offline_e405.py`) permanece como regressão. Não é homologação.

## R3.E Situação por estado
- **Implementado e testado em integração**: A1–A6, B1–B5.
- **Validado com artefato real offline**: A4, A5, B2 (render), B3 (vídeo real 84 MB), prova de 60 s pela rota.
- **Validado com provedores reais**: nenhum. **Homologado**: nenhum.
- **Pendente**: migração do laço interno do E247 para o diretor; revisor Gemini como interface do diretor; regeneração
  seletiva de áudio; execução real do E254 pela rota; cofre real; NOAA com rede; documentos de evidência para as pautas reais.
- **Bloqueado**: rede externa nesta sessão; portão restringe execução real à branch de referência.

## R3.F Testes e regressões
- Ambiente desta sessão: Python 3.13.18, Node 22.23.5, FFmpeg 6.1.1, Chrome local, `npm ci --ignore-scripts --prefix motor4`.
- Suíte inteira na HEAD (`6da0932` + docs): **2.764 aprovados, 32 reprovados, 38 erros de coleta, 62 ignorados** (19 min).
- Mesmos 56 arquivos com problema reexecutados no SHA de partida `bd4b39e`, no **mesmo ambiente**: 70 falhas/erros
  idênticos (comparação com ids completos): **0 novas, 0 corrigidas**. Os 38 erros de coleta são dependências ausentes
  neste ambiente (ex.: `cadquery`) e as 32 falhas são as pré-existentes/ambientais já catalogadas.
- Os 82 testes obrigatórios (`docs/arquitetura/testes_obrigatorios_e405.txt`) **executaram e passaram** — incluindo o render
  real de 224 quadros, a prova integral anterior (regressão) e a nova prova de 60 s pela rota canônica.
- Regressões específicas preservadas: contrato temporal 224 quadros, índice append-only, Telegram com posse exclusiva,
  reservas órfãs, segmentação P08, narração resiliente, checkpoints, quarentena, fiscais, ATLAS, identidade Taiwan
  (nenhum TSX, tipografia, legenda ou paleta alterados), portões de autorização (`test_portao_validacao_privada_e405`).
- CI remoto 47176400298 (SHA `08ed78e`): suíte 3.042 aprovados; comparador novo: **1 falha nova**, no próprio teste da
  prova de 60 s pela rota — no runner o re-render foi byte-idêntico e o fiscal foi (corretamente) reutilizado, e o teste
  exigia reexecução. Teste corrigido para aceitar as duas situações verificando o SHA. Todos os demais testes novos
  passaram no runner. Push anterior (`c8b4c41`) gerou uma execução E254 com falha de arquivo de workflow (chaves `env`
  duplicadas, aceitas pelo PyYAML e rejeitadas pelo GitHub; nenhum job executou): corrigido em `08ed78e` com teste.
- **CI remoto 47183067045 (SHA `a0ef699`): SUCCESS** — 0 falhas novas pelo comparador com ids completos, todos os obrigatórios
  executados e aprovados no runner, render de 224 quadros e prova integral anterior aprovados.


# QUARTA RODADA — FECHAMENTO DA INTEGRAÇÃO ESTRUTURAL DO MACROBLOCO 1

Partida: `b6279bd98c0c37ef1ecd677008a9734fda9b2f38` (após §722/§723 do ChatGPT; nada revertido). Mesma branch.
`main` e `atlas-direcao-visual-20261118` inalteradas; sem merge, sem force push; portão E405, hold, livros, destinatário
Telegram e políticas de custo intactos. Sessão **sem rede para provedores** (curl a NOAA/energy.gov/Commons: sem resposta) e
**sem credencial de escrita no repositório** (proxy git recusou o push: repositório fora do conjunto autorizado da sessão);
os commits foram entregues como pacote git para o proprietário publicar.

Classificação usada: **UNIT** teste unitário · **INT** teste de integração atravessando o código operacional (E247 real,
`executar_real`, rota canônica, E254) · **ART** renderização real offline (Remotion/FFmpeg) · **SIM** provedor externo
simulado na fronteira · **PROV** provedor externo efetivamente usado · **OPER** validação operacional real · **HOMOL**
homologação. Nesta rodada: nenhum PROV, nenhuma OPER, nenhuma HOMOL.

Simulado (somente fronteiras externas): metadados de busca (Commons), bytes HTTP, visão Gemini (observador determinístico dos
pixels decodificados que recebe), livros de visão/aquisição (contrato em memória), cofre (`TransporteLocal`, mesmo contrato do
`TransporteCofre`), documentos factuais (arquivos LOCAIS DE TESTE identificados), narração (áudio sintético sem voz).
Não simulado: diretor, laço de aquisição, inspetor/decisão E247, planejador global, repetição semântica, checkpoints,
persistência/restauração, contrato factual, verificação semântica, replanejamento temporal, composição, render, fiscais.

## R4.A Diretor editorial comanda a aquisição do E247 — `5a89a2c`, `fca9952`, `d844bf0`
- Antes: no modo canônico o E247 decidia sozinho (`AF.run` ou `cobertura_progressiva`); o diretor só ordenava fontes (§723).
- Agora: `src/v4/aquisicao_dirigida_e405.DiretorAquisicao` é o **único** controlador quando `CORINGA_E405_CANONICAL=1`,
  sem cota, integral e progressivo (`canonico_dirigido` no E247); os laços antigos ficam para modos históricos/benchmark.
- Próxima necessidade = lacunas reais do **planejador global** (`preparar_cobertura`, autoridade de seleção) → justiça
  (menos ações) → maior déficit temporal estimado do capítulo → ordem da história. Próxima ação = inspecionar o melhor
  candidato (local/biblioteca e mesmo escopo primeiro; depois rendimento revisado da fonte) | próxima rota (local, referências
  exatas, pool, catálogos, assunto, busca da necessidade) | complemento nativo | encerrar.
- Reação à revisão Gemini existente (inspetor E247: aquisição, procedência, licença, SHA, janelas, memória, varredura):
  aprovação → reavaliação do plano; reprovação → próximo candidato; janelas promissoras → reabertura enquanto houver novas
  janelas revisadas; falha transitória → reenfileirada (limite existente 2); parada de provedor → só o local gratuito.
- Inventário antes/durante: território → ATLAS sem busca de filmagem; ação específica → foto descartada **sem download**;
  mecanismo → complemento após 2 buscas reais sem ganho; conflito do plano (aprovada mas não escolhida) → replanejamento
  excluindo originais em uso. Sem cota fixa: a busca para por agenda esgotada ou 3 lotes consecutivos sem ganho.
- Evidência INT: `tests/test_aquisicao_dirigida_e405.py` (E247 real) — diretor no laço e laços legados proibidos; reação à
  reprovação; conflito → alternativa; engenharia → complemento; biologia → foto não baixada; parada por progresso.
  Arquivo: `docs/arquitetura/evidencias_e405_r4/diretor_casos_contrastantes.json`.
- Limitação: o caminho de janelas de vídeo do inspetor sob o diretor não tem teste próprio desta rodada (o inspetor é o
  mesmo dos testes existentes); nenhuma execução com Gemini/Commons reais.

## R4.B Persistência remota durante a aquisição — `5a89a2c`, `fca9952`
- `PersistenciaAquisicao` + `Checkpoints(..., remoto=)`: o pacote E250 de cada original revisado (original, análises privadas,
  recibos, janelas, vínculos SHA) vai ao cofre por conteúdo; diário `progresso.json` só com decisões **concluídas**; estado
  retomável da descoberta (cache, consultas tentadas, pool de pistas). Descarga imediata quando houve download ou visão nova;
  reuso gratuito em lote. Bytes idênticos nunca reenviados; > 40 MB pela segmentação E250 (objetos ≤ 40 MB).
- `ObjetosPersistentes`: `put(manifestar=False)`+`confirmar()` (um manifesto por descarga), manifestos **delta** (corrige
  ERR-109: escritor antigo republicava valor obsoleto), leitura de manifestos em cache.
- `executar_real('cobertura_midia')` repassa o mesmo cofre e a mesma raiz ao E247 (`CORINGA_E405_OBJETOS_*`).
- Evidência INT: interrupção **dura** (`os._exit` no meio da 3ª revisão, sem `finally`) → diretório local apagado → retomada:
  1 download (só o da revisão interrompida), 1 chamada de visão, 0 buscas repetidas, aprovação anterior refeita do armazenado
  sem visão, reprovação concluída nunca reinspecionada; a revisão interrompida não estava no diário. Mesmo cenário pela
  **etapa real** `executar_real` (portão real de validação privada) e reuso integral da etapa após nova perda. Original de
  43 MB persistido segmentado e restaurado sem download nem reenvio. Arquivo: `retomada_interrupcao_aquisicao.json`.
- Limitação: `TransporteCofre` (GitHub Releases) não executado; volume real de operações no cofre não medido.

## R4.C Verificação factual operacional — `313ead3`
- `src/v4/verificacao_factual_e405.py`: acervo documental (uma aquisição por URL, SHA, origem, recibo, reuso), trechos com
  contexto, verificação **documental** (contrato existente) separada da **semântica** (âncoras determinísticas: identidade
  literal ou todas as âncoras, sem negação nem valor divergente na mesma unidade). Estados: `VERIFICADA_DOCUMENTALMENTE`,
  `CONTRADITADA`, `EVIDENCIA_INSUFICIENTE`, `EVIDENCIA_NAO_CONFERE`, `DOCUMENTO_INDISPONIVEL`. URL não é evidência; trecho
  existente sem sustentação também não. Trecho curado do brief = vínculo humano registrado; contradição automática ainda rebaixa.
- Rota offline: a pesquisa alimenta o diretor (só rebaixa); roteiro reconstruído só com afirmações sustentadas; tema preservado;
  essencial sem sustentação → pauta inviável explícita (nunca troca de tema). Rota real: `inventario_diretor` pesquisa
  (rede só com a autorização existente; local só declarado); E254 canônico só narra capítulos com fatos verificados e
  bloqueia TTS sem nenhum (`E405-SEM-AFIRMACOES-VERIFICADAS`).
- Evidência INT com documentos **LOCAIS DE TESTE** (estuário, hidrelétrica reversível, jubartes; redação própria, não cópia
  das fontes): `tests/test_verificacao_factual_e405.py`; `verificacao_factual_tres_temas.json`.
- Pendências: validação externa com rede; as pautas reais ainda não têm âncoras/documentos — **com esta rodada o E254 real
  bloqueia antes do TTS até que haja fatos verificados** (efeito intencional do requisito, não regressão); verificador
  semântico por modelo de linguagem não implementado (o determinístico não reconhece paráfrase).
- Teste existente alterado: `test_rota_real_recupera_etapas_e_nao_repete_executor` esperava `FONTE_SEM_EVIDENCIA_DOCUMENTAL`;
  a URL agora é pesquisada e, sem rede (obtentor injetado que falha), o estado é `DOCUMENTO_INDISPONIVEL` — continua não verificada.

## R4.D Recuperação seletiva pós-narração — `45037c7`
- Ordem: (1) replanejamento/cortes, (2) alternativas revisadas, (3–4) inventário e aquisição pelo diretor (`_ampliar`),
  (5) complementos — existentes; **(6) novo**: variante do texto só por remoção (`variante_fiel`: sem palavra nova, mesmos
  números, nomes e negações) e ainda verificada, nunca abaixo de 60 s, uma vez por afirmação; **(7) novo**: narrador offline por
  capítulo com cache por conteúdo (só o segmento alterado é sintetizado); **(8)** a rota repete só roteiro → narração →
  planejamento → composição → fiscais; brief/pesquisa/direção/seleção são REUTILIZADAS pelo Orquestrador.
- Sem aceleração (mesmo ritmo por palavra verificado), sem esticar/congelar/repetir mídia.
- Evidência ART: `tests/test_recuperacao_pos_narracao_e405.py::test_prova_60s_narracao_excede_capacidade_e_recuperacao_seletiva`
  — afirmação c7 com fala medida 6,45 s × capacidade visual 3,8 s; variante verificada aplicada; só o segmento 2 regenerado;
  filme ≥ 60 s renderizado (Remotion), fiscal determinístico PASS, sincronia SINCRONIZADO, aderência ≠ FAIL; retomada total
  reutilizada. Sem variante admissível → diagnóstico preciso por afirmação, nada simulado.
- **Limitação identificada (não simulada)**: `src/voz.py` gera a voz Gemini numa única chamada e aplica atempo ao todo;
  regenerar só um capítulo seria outra tomada sem garantia de continuidade. A rota real regenera a narração inteira com a mesma
  voz (`LIMITACAO_REGENERACAO_GEMINI`). Variantes vêm do brief; reescrita por modelo não implementada.

## R4.E Validação integrada e testes
- Novos arquivos: `tests/test_aquisicao_dirigida_e405.py` (8), `tests/test_verificacao_factual_e405.py` (6),
  `tests/test_recuperacao_pos_narracao_e405.py` (4), harness `tests/harness_e247_e405.py`, gerador
  `tests/gerar_evidencias_e405_r4.py`. Incluídos em `testes_obrigatorios_e405.txt`. Memória de erros ERR-107..110.
- Provas preservadas (executadas nesta sessão): `test_prova_rota_canonica_60s_e405`, `test_prova_integral_offline_e405`,
  `test_render_224_e405` — 3/3 aprovadas.
- Suíte completa: ver R4.F (comparação com a linha de base `b6279bd` no mesmo ambiente).
- CI remoto: **não executado** — sem push possível nesta sessão.

## R4.F Suíte completa e comparação com a linha de base (mesmo ambiente)
- Ambiente: Python 3.13.18, Node 22, FFmpeg 6.1.1, Chrome local, `npm ci --ignore-scripts --prefix motor4`.
- HEAD (`3bbefca` + docs): **2.791 aprovados, 32 falhas, 38 erros de coleta, 62 ignorados** (21 min).
- Linha de base `b6279bd` nos mesmos 60 arquivos com problema: **70 falhas/erros idênticos**.
- `scripts.ci_comparar_falhas_e405` com os obrigatórios: `EXECUTADOS 2861 … PREEXISTENTES 70 NOVAS 0 … AUSENTES 0` (RC 0);
  todos os obrigatórios executados e aprovados, incluindo render 224 quadros, as duas provas de 60 s anteriores e a nova.
- Primeira execução da suíte mostrou 29 "novas" falhas (`test_v3_p0_travas`, `test_pretriagem_e269`, `test_tts_autorizada_e289`,
  `test_metricas_robustez`): contaminação de ambiente pelo harness desta rodada (variáveis canônicas não restauradas).
  Corrigido no fixture (`3bbefca`); nenhuma asserção ou tolerância alterada.

## R4.G Avaliação do macrobloco 1
A integração estrutural pedida está implementada e comprovada por testes que atravessam o código operacional: o diretor
comanda a aquisição real do E247 com o revisor existente; o trabalho de aquisição sobrevive a interrupção dura; a
verificação factual governa as afirmações e o roteiro nas duas rotas; a recuperação pós-narração é seletiva. **Não declaro
o macrobloco 1 encerrado**: nada foi executado com provedores reais (Gemini, Commons/NOAA, cofre GitHub), o CI remoto não
rodou (sem push), as pautas reais ainda não têm documentos/âncoras (o E254 real agora para antes do TTS por isso) e a voz
real não suporta regeneração segmentada. O que resta é validação operacional (PROV/OPER) e conteúdo factual — não nova
arquitetura.
