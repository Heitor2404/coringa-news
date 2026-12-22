# Operação e manutenção da frente Claude (aquisição, revisão local, roteiro ancorado, planejamento)

Documento de passagem para quem operar sem o Claude. Vale para o ramo `claude-e426-aquisicao-semantica-20261217`.
A frente entrega ao compositor canônico um **estágio** (`revisao.json` + `originais/`) que o `scripts/e413_consolidar.py`
transforma em plano, prévia muda e portões. Arte, composição, voz e fiscal final são da frente ChatGPT.

Custo: R$ 0. Tudo roda em CPU no GitHub Actions. Não há GPU, voz, publicação, Gemini de visão nem serviço pago.
O texto do roteiro usa a cota gratuita quando há chave (`texto: "1"` no pedido) e cai sozinho no modelo local; `--escritor local` força o local.

## 1. Comando único

```bash
export VLM=$HOME/vlm            # pesos fixados: bash scripts/e426_pesos.sh "$HOME/vlm" 4B
python -m scripts.e444_documentario "Quero um vídeo sobre X" stage_documental/e444-x 290 --cache cache-e444/x
```

Etapas, todas automáticas:

1. **Documentos.** Wikipédia pt+en; sem artigo em inglês, busca pelo nome próprio. As passagens numeradas são os únicos fatos permitidos.
2. **Acervo do tema.** Metadados do Commons por categoria, busca e busca só de vídeo. A licença comercial é conferida antes do download. A viabilidade exige pelo menos 8 vídeos e 30 arquivos do assunto, senão o estado é `BLOQUEADO ACERVO_INSUFICIENTE`.
3. **Inventário verificado.** Download com os portões do E411: direitos, ocupação vertical e janela distinta. Para cada arquivo, a janela de mais mudança é descrita às cegas pelo revisor local.
4. **Roteiro ancorado** (`src/v4/acervo_primeiro_e444.py`).
   - Cada frase tem de 6 a 10 palavras e escolhe um arquivo do inventário, nunca o mesmo duas vezes.
   - O esquema JSON só aceita IDs reais de arquivo e de passagem.
   - Número e nome fora da passagem são recusados por código; há um segundo passe de conferência.
   - A abertura é sempre um vídeo com ação.
5. **Juízo de cada par frase–arquivo.** Usa o revisor homologado, sem mudança de critério, e só a classe "direta" conta. Frase recusada é reescrita com um arquivo livre e julgada de novo (até 2 rodadas).
6. **Caso canônico.** Gerado por `editorial.compilar` só com as frases provadas, depois relatório e revisão canônica (`e412_local_lab.inspect`). A anexação passa pelos vetos semânticos.
7. **Lacunas restantes.** O que ainda faltar vai à recuperação universal E426 (`Recuperador.rodar`).
8. **Planejador e compositor canônicos.** Produzem a prévia muda e o `estado.json`. `PRONTO_PARA_VOZ_APROVADA` só sai sem núcleo faltando e com fala provada de pelo menos 60 s.

Saídas em `<saida>/`:

| arquivo | conteúdo |
|---|---|
| `estado.json` | estado, faltas, fala provada, sha da prévia, inventário, pares diretos |
| `roteiro-e444.json` | roteiro, juízo de cada par, sequência, inventário, passagens |
| `caso.json` | caso canônico |
| `diario-e444.json` | diário da execução |
| `estagio/` | entrada do compositor |
| `previa/` | `candidate.mp4`, `contact.jpg`, `editorial.json`, `strict-gate.json`, `props.json` |

## 2. Escolher pautas

```bash
python -m scripts.e444_pautas benchmarks/e444/pautas_candidatas.json out/pautas.json
```

O seletor aplica primeiro os portões: acervo viável (contagem de arquivos do assunto) e pauta inédita (`benchmarks/e444/pautas_feitas.json`). Entre as que passam, ordena pelas visualizações reais da Wikipédia en+pt nos últimos 90 dias. Esse número é sinal de interesse, não previsão. Para ampliar o leque, acrescente candidatas ao JSON. Depois de produzir uma pauta, inclua a `consulta_en` dela em `pautas_feitas.json`.

## 3. Rodar no Actions

Workflow `.github/workflows/e426-motor.yml`. Ele dispara a cada push que altera `.github/e426/pedido.json`:

```json
{"rodada": "nome", "tarefas": [{"rotulo": "d1-x", "modelo": "4B", "node": "1", "limite": 350, "cache": "x", "cofre": [],
  "arquivar": "stage_documental/e444-x", "comando": "python -m scripts.e444_documentario \"Quero um vídeo sobre X\" stage_documental/e444-x 290 --cache cache-e444/x; ..."}]}
```

Campos:
- `modelo`: baixa e guarda em cache os pesos fixados.
- `node`: instala o Remotion, necessário para a prévia.
- `limite`: minutos do job, no máximo 360.
- `cache`: cache persistente do Actions (`cache-e444/<chave>`) com inventário, juízos e originais por SHA. Uma segunda execução não baixa nem julga de novo.
- `cofre`: pacotes do cofre a restaurar em `entrada/`.
- `arquivar`: pasta enviada ao cofre como `review-e426-<rotulo>-<run>-1/estagio.zip`.

Paralelismo: no máximo 8 tarefas. O token do cofre é compartilhado e uma listagem de releases é reaproveitada por tarefa.

Resultados:
- No cofre (`Heitor2404/coringa-cofre`), legível com o `COFRE_TOKEN`, sem chave GPG.
- Cifrados no ramo `claude-e412-wan-resultado-e426-<rotulo>`. A chave vem da variável do repositório `CHAVE_ENTREGA_E444`: um caminho de chave pública em `.github/piloto/`. Sem a variável, vale a chave da sessão Claude. Quem assumir deve publicar a própria chave pública e apontar a variável para ela.

## 4. Revisor multimodal local

| item | onde |
|---|---|
| modelo | Qwen3-VL-4B-Instruct Q4_K_M + mmproj Q8_0, llama.cpp b12015, CPU, `scripts/e426_pesos.sh` (SHA fixados) |
| juízo | `src/v4/revisor_local_e426.py` (descrição cega → confronto com a fonte → decisão por código → terceira opinião sem texto) |
| homologação | `benchmarks/e426/gabarito.json` (66 itens rotulados), `benchmarks/e426/homologacao.json` (38/38 erradas recusadas, 0 aceite falso, recall 43%) |
| re-homologar | `python -m scripts.e426_homologar rodar ...`; só troque modelo ou prompt se a reserva continuar com 0 aceite falso |
| vetos | `benchmarks/e426/vetos_semanticos.json` (SHA + alcance); valem em `decidir`, em `asset_first.choose` e na ponte |
| revalidar provas herdadas | `python -m scripts.e426_recuperar revalidar <pauta> <estagio>` ou `scripts/e426_revalidar_fechar.sh` |

O revisor só aprova. A aprovação visual continua sendo do Heitor.

## 5. Invariantes (cada um com teste permanente)

| regra | teste |
|---|---|
| frase só fala do que o arquivo dela mostra; arquivo único por frase | `tests/test_e444_acervo_primeiro.py` |
| número/nome fora da passagem recusado | idem `test_numero_fora_da_passagem...` |
| abertura filmada com ação | idem `test_redator_abre_com_video...` |
| replanejamento só troca a frase recusada, com arquivo livre | idem `test_replanejamento...` |
| juízo do par e revisão final compartilham cache | idem `test_par_usa_a_mesma_chave...` |
| assunto pelo nome próprio, não pelo gênero | idem `test_alvo_usa_o_nome_proprio...` |
| mesma origem nunca volta no tempo | `tests/test_e426_motor.py::test_mesma_origem_nunca_volta_no_tempo` |
| prova herdada do revisor remoto é julgada de novo | `tests/test_e426_motor.py::test_prova_herdada...` |
| veto semântico por SHA; quarentena de animação fechada | `tests/test_e426_motor.py`, `tests/test_complemento_autonomo_e405.py` |

Rápidos: `python -m pytest -q tests/test_e444_acervo_primeiro.py tests/test_e426_motor.py` (~10 s).
Memória: `python -m src.v3.memoria conferir`.

## 6. Falhas e recuperação automática

| falha | o que o motor faz |
|---|---|
| Commons 429/503 | espera com Retry-After, até 5 tentativas por chamada (`scripts/e426_sonda.py`) |
| download falho, direito não comprovado, ocupação vertical, janela repetida | o arquivo sai do inventário e o motivo fica registrado (`Aquisidor.adquirir`) |
| texto do modelo truncado | repete com mais tokens; esgotado, `E444-TEXTO-TRUNCADO` |
| cota gratuita de texto indisponível (`--escritor gratuito`) | cai no modelo local |
| frase sem prova direta | replanejamento com arquivo livre; depois, recuperação E426 |
| prazo | para com o estado parcial gravado; o cache guarda tudo para a próxima execução |
| limite de API do cofre | uma listagem por tarefa (`/tmp/rel.json`) |

## 7. Limitações conhecidas (medidas em 19/12/2026)

- Nenhuma pauta chegou a 60 s com núcleo provado. O melhor resultado é o Apollo 11: 18 pares, 15 aprovados na revisão canônica, 45,6 s de capacidade.
- O bloqueio comum é a abertura filmada: faltam vídeos HD comerciais que recebam "direta" na revisão canônica.
- O redator local (Qwen3-VL-4B) escreve menos frases úteis que a cota gratuita: 13 a 16 contra 25 a 53 por pauta. Quando a cota esgota, o motor continua no local.
- A revisão canônica de vídeo do modelo local às vezes devolve formato inválido.

Detalhe e próximos passos: seção §E444-CL em `docs/CONTINUIDADE_PROXIMO_CHAT.md`.
