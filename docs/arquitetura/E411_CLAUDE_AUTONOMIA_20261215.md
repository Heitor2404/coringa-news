# E411 (Claude) — um comando vira plano documental (15/12/2026)

`python -m src.v4.autonomia_e411 "Quero um vídeo sobre X" <saida>` · branch `claude-e411-autonomia-universal-20261215`.
Entrada do CI: `.github/autonomia/pedido.json` (só comandos). Conferência do assunto sem cota: `.github/autonomia/assuntos.json`.

## Fluxo
| Módulo | Faz |
|---|---|
| `pesquisa.py` | comando → assunto → artigo (título exato, depois cobertura do pedido inteiro), páginas independentes, passagens numeradas com SHA. Homônimos (filme, software, município) são recusados |
| `editorial.py` | o modelo gratuito propõe; código confere número, nome e extensão; segundo passe só rebaixa. `substituir` reformula sem perder o fato central; `ampliar` escreve a partir dos arquivos já adquiridos. Compila no contrato canônico |
| `aquisicao.py` | rotas canônicas + portfólio E410; toda pista tem destino (candidato ou referência com motivo). Falha segue para outra fonte; nada é buscado ou baixado duas vezes; série repetida e trecho igual não contam |
| `visao_local.py` | CLIP em CPU, sem chave: só reprova; não aprova cobertura |
| `capacidade.py` | segundos por frase, causa do bloqueio e plano em quadros (30 fps) |
| `motor.py` | ciclo: medir → diagnosticar → recuperar → reformular → parar com causa |

Causas: FALTA_DE_MATERIAL, FALHA_DE_AQUISICAO, INCOMPATIBILIDADE_VISUAL, INSUFICIENCIA_NARRATIVA, LIMITACAO_TEMPORAL.
Pronto = fala ≥ 65 s, centrais com imagem, abertura filmada, ≥ 65% registro real, ≥ 50% imagem específica.

Saídas: `plano-compositor.json`, `brief.json` (curadoria `AUTOMATICA_PENDENTE_REVISAO`, nunca `REVISADA`),
`revisao-dirigida-candidatos.json` (entra em `revisao_dirigida_pauta_e409 executar` pela chave `candidatos`), `diagnostico.json`, `aquisicao.json`.

## Resultados (duração do plano; auditoria por conteúdo, não pelo status)
| Assunto | Rodada | Duração | Situação |
|---|---|---|---|
| Holocausto / James Webb / corais / Machu Picchu | 2 | 66,3 / 78,7 / 78,6 / 73,3 s | executável |
| Iguaçu / tubarão-branco (reservados) | 3 | 74,2 / 68,7 s | executável |
| Aurora boreal | 4 | 70,3 s | executável (na rodada 3 saiu sobre uma catedral) |
| Marca-passo | 4 | 63,1 s | executável, SEM triagem de pixels (modelo local não baixou) |
| Atacama | 5 | 69,5 s | executável, ~8 imagens de outro lugar |
| Formigas-cortadeiras / Cleópatra / hipopótamos (reservados) | 5 | 73,8 / 67,7 / 71,5 s | executável; Cleópatra usa Alexandria da Virgínia e um submarino |
| Peste Negra / Revolução Francesa | 5 | 60,9 / 61,2 s | bloqueado (< 65 s de fala) |
| Trem-bala | 5 | 65,2 s | FALSO: roteiro sobre o filme Bullet Train; filtro corrigido, plano não refeito |
| Vaga-lumes | 5 | 68,4 s | FALSO: cota esgotada, texto literal e foguetes Firefly; agora bloqueia antes de baixar |

Primeira tentativa dos reservados no assunto certo: rodada 3 = 2/5, rodada 4 = 0/3, rodada 5 = 3/3.
Rodada 1 → 2 nos mesmos cinco comandos: 1/5 → 4/5.

Runs: [1](https://github.com/Heitor2404/coringa-news/actions/runs/49550875519) · [2](https://github.com/Heitor2404/coringa-news/actions/runs/49554647936) · [3](https://github.com/Heitor2404/coringa-news/actions/runs/49561009086) · [4](https://github.com/Heitor2404/coringa-news/actions/runs/49569085479) · [5](https://github.com/Heitor2404/coringa-news/actions/runs/49577902503) · assunto: [30 pedidos](https://github.com/Heitor2404/coringa-news/actions/runs/49587246014), [38 pedidos](https://github.com/Heitor2404/coringa-news/actions/runs/49588010101).
Verde no Actions = o motor terminou; o estado está na linha `E411 RESULTADO`.

## Limites
- Verde/EXECUTAVEL não é cobertura canônica: faltam revisão visual (livro de visão por pauta), direitos e revisão editorial.
- Entidade trocada com nome parecido (Alexandria/Virgínia, Sonora por Atacama) passa pela triagem local.
- Resolução do assunto: 35/38 corretos ou próximos; imprecisos: Titã (cai em luas de Saturno), mar salgado (Mar Morto), Coca-Cola (o artigo inicial era removido antes de reconhecer "história da"; corrigido, ver última conferência).
- A cota diária do Gemini principal (chave 1) acabou na rodada 5. Cada assunto usa 2 a 14 chamadas de texto.
- O fluxo não preserva os originais; o checkpoint da frente artística (§917–918) cobre isso.

## Próximo
1. Âncora de entidade: imagem só é específica se os metadados trouxerem o nome distintivo do assunto ou o nome próprio da consulta; senão é contexto.
2. Com a cota renovada, refazer trem-bala, vaga-lumes, Peste Negra e Revolução Francesa, mais 3 reservados novos.
3. Autorizar livro de visão para uma pauta e levar um plano até a revisão canônica.
