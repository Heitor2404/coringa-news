# E409 — Tonga e Aral em paralelo, aquisição privada sem IA, Tibete e seleção em volume (Claude, 14/12/2026 noite)

Branch: `claude-e409-pautas-volume-20261214`, criada a partir de `chatgpt-e409-integracao-20261214` @ `c5caba6` (§890).
- **Custo:** US$ 0.
- **Não houve:** IA (visão/LLM), voz, render, publicação nem alteração da `main` ou da branch do ChatGPT.
- **Cofre:** dois jobs, um por lote, no grupo `cofre-unico`.

## 1. Aquisição privada (bytes + recibos) das referências verificadas
| Lote | Run | Itens | Bytes | Falhas | Cofre (draft privado) |
|---|---|---|---|---|---|
| 18 referências do ChatGPT (§890) | 49435407553 | 18 | 211,8 MB | 0 | `review-e409-claude-acervo-49435407553-1` |
| 6 referências novas da descoberta | 49437152297 | 6 | 87,8 MB | 0 | `review-e409-claude-acervo-49437152297-1` |

- Cada item tem recibo com página, licença declarada, autor, URL, bytes e SHA-256.
- O NESDIS 4K (285 MB) foi substituído pelo **derivado oficial do Commons em 1080p**, registrado como derivado.
- Isso é aquisição, **não** revisão canônica (sem `revisao_id`), licença final nem cobertura.

## 2. Pré-triagem local genérica (`src/v4/pretriagem_local_e409.py`)
- Usa só ffmpeg, numpy e Pillow, sem rede e sem IA.
- **Mede:** dimensões úteis (descontando faixas embutidas na fonte), a maior janela nítida 9:16 / 4:5 / 1:1 (ampliação ≤ 1,25×), movimento real, fração estática e cortes de cena.
- **Gera:** janelas contínuas ≥ 2 s e folha de contato.
- **Correção:** um corte exige mudança de histograma. Loops de satélite deixaram de ser contados como cortes (o CIMSS Himawari era lido com 9 cortes; agora é 1, no anoitecer).
- **Uso:** reduz o volume de revisões de visão, porque só segue para revisão o que tem capacidade vertical e movimento comprovados nos bytes.

## 3. Inspeção visual (Claude) — `benchmarks/e409/prontidao_comercial_claude_20261214.json`
Os segundos são **estimados** pela fala (2,6 palavras/s), não medidos. Os estados indicam candidatos inspecionados, não cobertura aprovada.

| Pauta | Provável | Parcial | Lacuna | Núcleo sem candidato |
|---|---|---|---|---|
| Hunga Tonga (68,1 s estimados) | 35,4 s | 27,0 s | 5,8 s | **nenhum** |
| Mar de Aral v2 (62,7 s estimados) | 30,8 s | 23,5 s | 8,5 s | **f4:1** (algodão/irrigação) |

**Hunga Tonga — melhores achados**
- **Gancho:** GOES-17 anotado 2000² (0400Z→0510Z, escala de 300 km, 9:16 nítido), CIMSS Himawari true color 1600×1400 e JMA 2319².
- **f7:1 (onda de choque em meia-lua):** GOES-17 IR do CIMSS, 5,5 s contínuos. É a frente real visível, rara e direta.
- **f5:2 / f6:1:** disco Himawari 1370².
- **f9:** fotos NZDF 5568×3712 e 3871×2581 de ilhas cobertas de cinzas.
- **Fracos:**
  - f8:1 (núcleo): NOAA SOS em 400 px (2,88×) e NESDIS 800², com a frente quase invisível. Falta versão nítida.
  - f4:1 (raios): sem registro.
  - f10:2: registro costeiro real ausente.
  - Modelos PMEL: só com rótulo SIMULAÇÃO, e em baixa resolução.

**Mar de Aral**
- **Gancho:** não existe registro livre dos navios em movimento (Commons, NASA, Archive e Pixabay: zero; o estoque é genérico). Por isso o **brief v2** abre com a **série real de satélite**:
  - Google Earth Timelapse 3840×2160 (CC BY 3.0, direitos a conferir);
  - CIRA 1080×1920 nativo.
  - Os navios passam para f1:2, em fotos **retrato nativas 4672×7008**.
  - Âncoras idênticas às já confirmadas (11/11).
- **Lacunas:** f4:1 (núcleo, irrigação/algodão na bacia), imagem de 2014 com o lobo leste seco (núcleo f7:1, candidata NASA EO a buscar), pescadores do Aral Norte, rio Sir Dária e barragem de Kokaral em foto.

## 4. Tibete — causa estrutural resolvida sem nova voz (`asset_first_e405`)
- **Problema:** f2:1 e f2:2 só foram medidas **juntas** (8,967 s), mas o planejador avaliava cada frase com uma estimativa genérica.
- **Correção:** um par adjacente do mesmo fato, medido só em conjunto, passa a ser planejado como **um único bloco medido**. Cada frase mantém evidência própria. Não há divisão, estimativa nem voz nova. Não é o experimento temporal já encerrado no §889.
- **Laboratório local (mesmo checkpoint dos 53 s):**
  - `missing_core_units: []`: a unidade central f2:1 passou a ser coberta;
  - capacidade selecionável de **43,7 → 53,0 s**: todo o inventário revisado passa a ser usável.
- **Ainda bloqueado:** 53,0 s < 60 s. Faltam ≈ 7,0 s em movimento real para f1:2, f8:2, f9:1, f9:2 e f11:1. A triagem de movimento do §885 já mostrou falta de candidato convincente.

## 5. Seleção de pautas em volume (`selecao_pautas_e407` + `interesse_wikipedia_e409`)
- **Novo sinal verificável e gratuito:** pageviews da Wikipedia (média de 12 meses, en+pt, e pico relativo). Fica no campo `interesse`, separado de `demanda` (Shorts), que continua bloqueada.
- **Correção:** orçamento HTTP **por pauta**. Antes, o orçamento único deixava as últimas pautas como "desconhecida".
- **Seis pautas novas** com beats, consultas, atlas e artigos: Santa Helena 1980, Grindavík, Larsen B, Batagaika, Olho do Saara e Salar de Uyuni.

| Pauta | Interesse (pageviews/mês) | Gancho: leads / verticais | Observação |
|---|---|---|---|
| **Santa Helena 1980** | **115.881 (parcial, perto de forte)** | 55 / 3 | conclusão com 16 verticais; mecanismo com 0 vertical |
| Mar de Aral | 47.952 (parcial) | 40 / 20 | |
| Olho do Saara | 24.777 | 0 / — | |
| Darvaza | 22.889 | 11 / — | |
| Salar de Uyuni | 15.445 | 4 / — | |
| Tibete | 14.664 | 31 / 6 | |
| Hunga Tonga | 13.129 | 53 / 17 | |
| Batagaika | 5.226 (pico 3,3×) | 1 / — | |
| Grindavík | 4.839 | 7 / — | |
| Larsen B | 1.787 (pico 7,7×) | 5 / 2 | |

Pageviews medem interesse pelo assunto, não views de Shorts nem previsão.

## 6. Livros de recursos e autorizações (verificado no ramo privado `revisao-privada` do cofre)
- **Existem:** `orcamento/e405-validacao-tibete-avioes.json` (visão: limite lógico 20, operações 40, `CONTABILIZACAO_SEM_COTA`, teto US$ 0, 445 eventos) e `orcamentos/e405-validacao-tibete-avioes.json` (aquisição, 3 GB).
- **Não existem** livros `e405-validacao-hunga-tonga-2022` nem `e405-validacao-mar-de-aral` (visão, aquisição ou TTS).
- Criar um livro (`orcamento_visao.abrir`) é uma **nova autorização**, criada uma única vez e nunca reiniciada. Não criei nenhum.
- **Para a revisão canônica das janelas pré-triadas é preciso:**
  1. autorização explícita do Heitor para abrir os livros de visão e de aquisição de cada pauta. Sugestão: visão com 16 lógicas / 32 operações; aquisição com 1,5 GB;
  2. para produção, um livro TTS. **Pauta nova exige narração nova**, o que está fora do escopo desta rodada.

## 7. Componentes compartilhados alterados (para o ChatGPT)
- `src/v4/formatos/asset_first_e405.py`: planejamento de bloco medido em conjunto. Só atua quando não há medição individual das duas frases e existe a medição conjunta.
- `benchmarks/e409/mar_de_aral_brief.json` v2: f1, f2 e o texto `mostrar` de n1_1/n1_2/n2_2 mudaram. O registro `direcao_visual_comercial_20261214.json` (n1_1 dizia "movimento real do navio") precisa ser atualizado pela direção de arte. O verificador `qa_e409_direcao_comercial` continua passando.
- **Novos:** `src/v4/pretriagem_local_e409.py`, `src/v4/interesse_wikipedia_e409.py`, `scripts/claude_e409_lote_comercial.py`, workflow `claude-e409-lote-comercial.yml` e `benchmarks/e409/referencias_claude_lote2.json`.
- `scripts/selecao_pautas_e407.py`: orçamento por pauta.

## 8. Testes
- `tests/test_cobertura_e409_claude.py`: 10 testes aprovados.
- Regressão e25x, e40x e e409 local: 846 aprovados e 1 falha preexistente de ambiente (`test_recuperacao_pos_narracao_e405::prova_60s`, que falha igual sem a mudança; ela renderiza e passou no CI do ChatGPT).
- Laboratório local do Tibete: a prova é o diagnóstico acima.
- Nada disso é qualidade audiovisual comprovada.
