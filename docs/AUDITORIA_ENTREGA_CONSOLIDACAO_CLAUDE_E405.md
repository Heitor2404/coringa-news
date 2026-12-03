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
