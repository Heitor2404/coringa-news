# E409 — Aceleração e operacionalização comercial (frente Claude)

Branch exclusiva: `claude-e409-operacao-comercial-20261214`. Commit-base: `d041324` (§853, E408 do ChatGPT).
Divisão de responsabilidades (Heitor, 14/12):
- **Claude:** aquisição, inteligência editorial, pautas, planejamento/roteiro/sincronia, eficiência e correções genéricas.
- **ChatGPT:** direção artística, composição, animação, enquadramento, identidade visual, motion e fiscalização visual.

Nada foi publicado. Não houve voz nova, chamada de visão nem render integral. O único custo foi CI de metadados, com US$ 0.

## 1. Laboratório local (elimina rodadas integrais para diagnóstico)
- A restauração autenticada da produção 9 e as revisões 48867792174 são importadas com as ferramentas do próprio repositório. Isso funciona em sessão de agente desde que o `gh release view` (GraphQL) tenha fallback REST, o que foi corrigido em `cofre_release_resiliente.exact_release` e no download do replay.
- Tempos: restauração fria de 2,6 min; com cache, **7 s**. Replanejamento offline: **25–31 s**. O laboratório reproduz exatamente o CI 49373074773 (56,1 s, `CENTRAL_PROMISE_NOT_DEMONSTRATED`, f1:1).
- Comandos:
  ```
  export GITHUB_REF=refs/heads/chatgpt-e408-visual-integrado-20261211
  python -m scripts.replay_recuperacao_e408 restore   # uma vez
  python -m scripts.replay_recuperacao_e408 replan    # a cada correção
  ```

## 2. Tibete — o que foi resolvido e o que resta
| Etapa | Capacidade | Unidades centrais ausentes |
|---|---|---|
| CI E408 (49373074773) | 56,1 s | f1:1 |
| + referente nomeado / ponto de vista (E409) | 59,9 s | f2:1, f6:2 |
| + redecisão offline por política vigente | **67,5 s** | **f6:2** (depende de f5:1) |

Causas corrigidas, todas genéricas:
1. **Conflito E408 × §831.** "Mount Everest from a plane" foi classificado como genérico porque "não aparece o avião", embora a câmera estivesse a bordo. Pelo mesmo critério, a foto real "Tibet Plateau…" foi recusada porque "não mede altitude". Regra nova (`contexto_referente_comprovado`): o contexto é admissível quando o nome do referente aparece no texto da própria fonte, o sujeito é visível e o revisor não marcou `incerto`. O nome vem dos `termos_local` do ponto de vista ou dos nomes próprios das consultas do brief. O contexto intercambiável continua recusado (ex.: janela de San Jose para "descer rápido"). O teste `test_ponto_de_vista_e407`, quebrado desde o E408, voltou a passar.
2. **Recusas só de política** (`E408-CONTEXTO-EDITORIAL-SEM-PROVA`) passam a ser redecididas offline com o mesmo recibo, sem nova chamada.
3. **Anáfora entre fatos.** Aberturas dêiticas como "Aí, a tripulação…", "E aí está o problema" e "Isso…" agora dependem da última frase do fato anterior, para que o roteiro não fique sem referente. Sequenciadores como "Depois", "Em seguida", "Mas" e "Além disso" não encadeiam fatos; isso evitou uma regressão no `test_acao_com_registros_e406`. A suíte e25x/e40x terminou com 767 testes aprovados.
4. **Nativo explicativo.** Recebe as frases antecedentes verificadas. A n6_3 foi recusada em 48637421190 porque os 3.000 m de f5:1 não estavam no pedido.

**Bloqueio restante (editorial, não de código):** a cadeia central f4:1→f5:1→f6:1→f6:2→f6:3 (≈17 s medidos) não tem filmagem real licenciada de despressurização ou descida. O que existe é contexto intercambiável, corretamente recusado, e uma foto de cockpit antigo.
Solução proposta: uma cena explicativa de dados reais (perfil de altitude). O contrato com valores e âncoras já verificadas está em `benchmarks/e409/tibete_perfil_altitude.json`.
- **Responsabilidade visual:** ChatGPT, com componente determinístico; o gerador E202 por IA não deve ser a rota principal.
- **Responsabilidade do Claude:** encaixe no planejador, com três necessidades `lacuna_explicativa` e o mesmo texto de voz, além da prova no laboratório antes de qualquer produção.

## 3. Inteligência editorial: pré-qualificação por beat
A lição do Tibete é que 118 leads agregados não mostravam que o **mecanismo** central não tinha imagem. Por isso, `selecao_pautas_e407` passou a fazer três coisas:
- cada beat central (gancho/mecanismo/consequência/revelação) declara rotas (`video_real`, `satelite_movimento`, `foto_real`, `atlas`, `nativo_dados`);
- um beat central sem rota é porta não compensável;
- um mecanismo que só tem animação é sinalizado e ordenado abaixo, e a triagem de leads é feita por beat (só metadados, com cache).

Na retroanálise, o Tibete sai `beats: parcial` (b2 só com animação).
A primeira triagem real por beat (run 49383722261) mostrou um falso zero: o vídeo "Mount Everest from a plane" existe no Commons, mas foi contado como 0 lead porque o catálogo não informa a licença. A partir daí, a triagem conta todo lead que não seja restrito. A nova execução é a 4d4b4f0.
Resultado da primeira triagem (contagem antiga, conservadora): na Hunga Tonga, o gancho teve 22 leads e o mecanismo 5; no Darvaza, o gancho 3 e a origem 10; no Mar de Aral, quase nenhum lead por beat com consulta longa. Nesse último caso, o limite está na consulta, não no acervo: a pauta inteira teve 35 leads úteis e 20 com movimento.

## 4. Três pautas pré-qualificadas (`benchmarks/e407/fila_pautas.json`)
O preflight factual foi executado no CI, só com metadados, e confirmou todas as âncoras.
| Pauta | Fatos confirmados | Por que tem alta disponibilidade e retenção |
|---|---|---|
| `hunga_tonga_2022`: a explosão que fez o ar do planeta tremer | 5/5 (49383745373) | loops do GOES-17 em domínio público (USGS/NASA) com **movimento real**; o mecanismo (ondas de choque) é visível nos próprios quadros |
| `mar_de_aral`: o mar que virou deserto | 6/6 (49383992176) | série de satélite NASA em domínio público; navios na areia; o mecanismo (rios desviados) é mostrado no mapa ATLAS |
| `darvaza_portao_inferno`: o buraco em chamas há 50 anos que está apagando | 4/4 (49383811179) | fogo real e muito visual; mistério de origem, narrado como incerto; risco no beat "apagando" (falta foto de 2025 com licença livre) |

A demanda das três não foi amostrada (`desconhecida`, nunca zero). Falta coletar sinais de audiência verificáveis.

## 5. Componentes compartilhados (para o ChatGPT)
- `src/v4/formatos/ponte_cobertura_filme.py`, `revisao_documental.py`, `src/v4/evidencia_contexto_e407.py`: só a regra de admissão de contexto e a redecisão. Não houve mudança de composição, enquadramento nem render.
- `PROMPT_PONTO_DE_VISTA`: uma frase a mais para que revisões futuras não chamem de genérica uma vista a bordo. Não altera `revisao_id`.
- Pedido ao ChatGPT: um componente de perfil de altitude (gráfico vertical, escala proporcional, faixas rotuladas) a partir de `benchmarks/e409/tibete_perfil_altitude.json`.

## 6. Triagem real por beat (run 49392026079, commit 4d4b4f0; só metadados, US$ 0)
| Pauta | Beats | Leads úteis / com movimento | Leads por beat |
|---|---|---|---|
| `mar_de_aral` | **forte** | 89 / 49 | gancho 40 · mecanismo 1 (+ATLAS) · consequência 5 · revelação 5 · conclusão 3 |
| `hunga_tonga_2022` | parcial | 64 / 41 | gancho 33 · mecanismo 5 · tsunami 5 · ilha antes/depois **0** (trocar por ATLAS/satélite ou cortar) |
| `darvaza_portao_inferno` | **ausente** | 18 / 4 | gancho 27 · origem 15 · chamas de perto **0** · "apagando" **0** |
| `tibete_avioes` (retro) | parcial | 82 / 32 | gancho 33 · Lhasa 46 · mecanismo **só animação** |

Ordem de produção recomendada: **Mar de Aral → Hunga Tonga**. O Darvaza fica na reserva até aparecer material livre das chamas de perto e do fogo enfraquecido. Se houver troca, a candidata é a cratera Batagaika (série Landsat da NASA e vídeo do USGS em domínio público), que ainda não passou pela triagem.

## 7. Integração da cena de altitude e laboratório integrado (§857-CL)
- **Encaixe sem duplicação:** o registro de cena fica em `benchmarks/e409/cenas_dados_e409.json`. As obrigações são materializadas em memória, a opção é elástica e o render acontece depois da sincronia, com as fronteiras reais. A entrada é a rota E314, com a origem determinística restrita ao prefixo.
- **Voz preservada:** o corte só retira frases inteiras, com as palavras medidas derivadas (`corte_voz_e409.py`). Nenhum TTS.
- **Laboratório do Tibete:** a prova é viável e sincronizada, com props e stills gerados. A aprovação continua condicional a três itens: o movimento do componente (ChatGPT), a geometria de 10 planos reais (ChatGPT) e a revisão de arte por pixels.
- **Hunga Tonga:** brief pronto, mas o disparo depende de alteração no portão de autorização, que foi bloqueada pela verificação de segurança e aguarda decisão do Heitor.
