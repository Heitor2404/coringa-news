# E405 §737 — Fechamento estrutural da etapa 1 do macrobloco 1 (Claude, 04/12/2026)

Branch `claude-fechamento-macrobloco1-20261204`, criada a partir de `7238e5566297f7dd35313c2b90856a99337aa133`
(HEAD confirmado da `claude-consolidacao-estrutural-e405-20261203`). `main`, `atlas-direcao-visual-20261118` e a
branch consolidada de partida **não foram alteradas**. Sem merge, sem force-push, sem rede para provedores, sem IA/TTS,
sem Telegram, sem cofre remoto, sem pedido unitário novo, sem disparo de produção.

**Estado a declarar:** etapa 1 implementada e validada localmente (ver §Testes); **macrobloco 1 continua aberto** até a
homologação real (quatro provas integrais ≥60 s) conduzida pelo ChatGPT.

## 1. Mapa requisito → arquivo/função → teste

| Req. | Implementação | Testes (todos locais, sem rede) |
|---|---|---|
| **A1** autoridade única; seletor informa lacunas/ganhos ao mesmo diretor antes do fim da sessão | `asset_first_e405.lacunas_narrativas` (dry-run do seletor sobre o snapshot do diretor); `aquisicao_dirigida_e405.Ambiente(narrativa=…)`, `DiretorAquisicao.avaliar` (registra `REALIMENTACAO_NARRATIVA` com capacidade viável e ganho), `lacunas`/`proximo` (prioridade narrativa); ligação no E247 canônico | `test_narrativa_dinamica_e405::test_lacunas_narrativas_apontam_gancho_filmado_e_diretor_prioriza`; `test_autonomia_pauta_inedita_e405` (realimentação presente); `test_aquisicao_dirigida_e405::test_necessidade_dinamica_persistida_e_retomada_sem_repetir_revisoes` (E247 real) |
| **A2** fila local não monopoliza; intercalar fontes; separar estados; telemetria | `DiretorAquisicao.passo` (descoberta antes de inspeção enquanto a fila não tem pista externa), `_escolher` (partilha justa local/externo; revisão exata aprovada sempre primeiro), `classificar` (9 classes; só `REJEICAO_EDITORIAL` bloqueia SHA), adiamento externo não encerra sessão, `telemetria()` por fonte×necessidade (consultas, pistas únicas, descartes, http/bytes/visão, segundos brutos, tempo por fase, pendências, motivo de parada; capacidade bruta ≠ selecionável); E247 passa relógio/medidor reais (só telemetria) | `test_aquisicao_adversarial_e405` (6 testes, relógio controlado); `test_aquisicao_dirigida_e405::test_acervo_longo_nao_impede_rota_externa_e_cache_ausente_nao_reprova` |
| **A3** eficiência sem flexibilizar | sem cotas novas, prazo inalterado; interrupção não repete revisões concluídas | adversariais (fila longa, fonte vazia/indisponível, cache incompatível, parada real, retomada) |
| **B1** narrativa sustentada; pauta fixa × aberta; propostas a partir de observações; fonte alternativa por afirmação | `necessidades_dinamicas` (toda frase sem necessidade registrada ganha `dyn-<unidade>`), `propostas_por_observacao` (texto da revisão já feita → hipótese vinculada à frase **e** aos bytes; revisão formal obrigatória; sem SHA/mesma unidade/foto p/ ação: nada), `DiretorAquisicao.adicionar` (necessidade restrita aos bytes, sem busca), `choose` (pauta `fixa` nunca troca ângulo → `PAUTA_FIXA_INVIAVEL`; pauta aberta compara ângulos viáveis por evidência dinâmica/capacidade/amplitude), `diagnostico_unidades`; `verificacao_factual_e405.verificar_curadoria_rede` (fontes declaram `frases` e `alternativas` independentes; frase sustentada → `unidades_verificadas`; fato inteiro inalterado), `unidades_sustentadas`, `fala_verificada`, `restringir_relatorio`; curadoria de `benchmarks/e405/validacao_integral_nova.json` anotada com as frases que cada fonte **já** sustentava (nenhuma âncora nova) | `test_verificacao_por_frase_e405` (8), `test_narrativa_dinamica_e405` (5), `test_autonomia_pauta_inedita_e405` (3) |
| **B2** regressão do HEAD | `_choose_one`: reordena o gancho só quando ele não é a primeira frase selecionável; leva a cadeia anafórica junto; `anaforicas()` exige antecedente imediatamente anterior | `test_selecao_narrativa_e405` (regressão original preservada + texto integral, ordem, duplicação, vínculo, fonte, dependência, tempo; gancho tardio com cadeia; anáfora nunca órfã) |
| **B3** prova de autonomia | mesmo caminho, nenhum condicional por tema (teste estático) | `test_autonomia_pauta_inedita_e405` (pauta inédita, fonte que falha, observação, reconstrução; impossível → diagnóstico) |
| **C1** complementos integrados | `tipo_lacuna`, `necessidade_explicativa` (encaminha ao compilador **existente** só mecanismo/causal/comparação/quantitativo; ação real e mero contexto recusados); `complemento_autonomo_e405`: orientação por tipo, `PROPOSTA_REPETIDA` antes de render/revisão, `categoria_falha` e regras de pixels reprovadas em `audit`/`blocked.json`; diretor encaminha necessidade dinâmica esgotada | `test_complementos_recuperacao_e405` (tipos, encaminhamento, recusa, sem busca de filmagem, proposta repetida sem render) + `test_complemento_autonomo_e405` |
| **C2** lacuna volta ao diretor | `decisao_recuperacao` (unidade, motivo, ação decidida, tempo faltante, alternativas rejeitadas) gravada pelo E254 quando o plano bloqueia; `DiretorAquisicao.semear_lacunas` lida pelo E247 na próxima sessão. Pós-voz offline já usa a duração medida (`etapa_planejamento_temporal`, mantido) | `test_complementos_recuperacao_e405::test_lacuna_do_planejamento_volta_ao_diretor_com_tempo_e_acao` |
| **C3** persistência | `estado-necessidades-dinamicas.json` no cofre (mesmo `PersistenciaAquisicao`) e restauração com ID estável; duas causas pré-existentes corrigidas (abaixo) | `test_aquisicao_dirigida_e405::test_necessidade_dinamica_persistida_e_retomada_sem_repetir_revisoes` (E247 real, perda total do diretório, 0 visão repetida, 0 busca repetida) |

## 2. Causas raiz corrigidas (registradas em `docs/memoria/erros.json`)
- **ERR-111** (B2): gancho comparado à primeira unidade da fonte, não à primeira selecionável; anáfora podia mudar de referente.
- **ERR-112** (A2): rotas externas só após inspeções locais; `ORCAMENTO` externo encerrava a sessão; pendência contada como rejeição.
- **ERR-113** (B1): fonte indisponível eliminava frase sustentada por outra fonte (estuário f2).
- **ERR-114** (B1): frases verificadas sem necessidade registrada nunca podiam ser cobertas; mídia observada não gerava necessidade.
- **ERR-115** (C3, **pré-existente**): o diário marcava identidades aprovadas como vistas (aprovação sobre cópia local perdida na
  retomada); o estado de descoberta só era salvo com inspeção pendente (buscas finais repetidas na retomada).
- **ERR-116** (C1): complemento podia repetir a mesma proposta e não registrava causa/regras reprovadas.

## 3. Removido, mantido, consolidado
- **Removido:** a alternância `alternar_rede` (campo mantido no estado por compatibilidade, sem efeito) e a ordenação
  local-primeiro forçada da fila — substituídas por descoberta-antes-de-inspeção + partilha justa.
- **Mantido:** `AF.run` e `cobertura_progressiva` apenas em modos históricos/benchmark (nunca junto do diretor);
  planejador global como autoridade de seleção; revisor/inspetor E247, compilador E202/E314/E213, gates Taiwan/fiscal/60 s,
  limites de prazo e provedor; contrato conjunto de verificação do fato inteiro.
- **Consolidado:** decisões compartilhadas continuam no `DiretorAquisicao` (próximo passo) e no seletor `asset_first_e405`
  (narrativa); nenhum módulo/controlador novo. Script novo apenas de medição: `scripts/bench_aquisicao_e405.py`.
- **Gatilho de CI:** a branch de trabalho foi acrescentada ao `push` do workflow offline existente
  `qa-consolidacao-offline-e405.yml` (sem segredos; não toca autorização real nem portões).

## 4. Antes/depois (FIXTURE sintética, sem rede — não é dado de produção)
`docs/arquitetura/evidencias_e405_r5/bench_aquisicao_antes_depois.json` — mesmo cenário (6 necessidades, 120 originais locais
cada, prazo 1200 s, referência indisponível, adiamento externo, 1/3 de cache incompatível) contra o código de `7238e55` e o HEAD:

| Métrica | Antes (7238e55) | Depois |
|---|---|---|
| 1ª inspeção externa (s de sessão) | 1074 | 174 |
| Inspeções externas no prazo | 1 | 18 |
| Necessidades com aprovação | 0/6 | 6/6 |
| Motivo de parada | `ADIADO_ANGULO…` tratado como parada da sessão | prazo (`PROVEDOR_OU_TEMPO`) |
| Classes de resultado / telemetria | ausentes | presentes |

## 5. Limitações e pendências reais (não ocultar)
1. **Causas específicas** de n3_3/n4_3 (estuário) e n3_2/n5_2 (hidro) **não identificadas**: os releases privados do cofre
   não são acessíveis nesta sessão. A próxima execução grava categoria, tipo de lacuna e regras reprovadas por tentativa.
2. Propostas por observação usam o texto `inspecao` já devolvido pelo revisor (sem chamada extra de IA) com sobreposição
   lexical conservadora: não detectam paráfrase; cada hipótese custa uma revisão formal.
3. No E247 as necessidades dinâmicas são criadas **antes** da verificação factual (etapa `inventario_diretor` vem depois);
   podem consumir aquisição em frases que depois não forem verificadas. `CORINGA_E405_VERIFICACAO_ANTERIOR` restringe quando há
   verificação anterior; não foi ligado ao workflow (mudaria a ordem da rota).
4. `tipo_lacuna` é heurística léxica em português: orienta e recusa, nunca aprova.
5. Anotação `frases` da curadoria feita sobre âncoras já conferidas em §727; **não** reconferi as páginas (sem rede).
6. C2 é consumido quando a etapa `cobertura_midia` roda de novo na mesma raiz; o Orquestrador decide a reexecução.
7. Voz real: regeneração segmentada continua não suportada (limitação `LIMITACAO_REGENERACAO_GEMINI`, inalterada).
8. Nada foi validado com provedores reais; nenhum filme novo produzido.

## 6. Testes e reprodução
CI remota [47387115799](https://github.com/Heitor2404/coringa-news/actions/runs/47387115799) **success** (0 novas vs. 97 preexistentes; render 224 e prova integral ≥60 s aprovados). Ver `evidencias_e405_r5/RESULTADO_TESTES.md` (suíte completa comparada no mesmo ambiente, render de 224 quadros, prova integral
offline ≥60 s, testes obrigatórios). Reprodução:
```
pip install -r requirements.txt -c requirements-ci-e405.txt beautifulsoup4 pyyaml cairosvg numba pytest
npm ci --ignore-scripts --no-audit --no-fund --prefix motor4
CORINGA_CI_OFFLINE=1 CAIXA_TETO_USD=0 python -m pytest -q tests/test_selecao_narrativa_e405.py tests/test_aquisicao_adversarial_e405.py \
  tests/test_verificacao_por_frase_e405.py tests/test_narrativa_dinamica_e405.py tests/test_autonomia_pauta_inedita_e405.py \
  tests/test_complementos_recuperacao_e405.py tests/test_aquisicao_dirigida_e405.py
python -m scripts.bench_aquisicao_e405 <worktree-7238e55> . saida.json
```
