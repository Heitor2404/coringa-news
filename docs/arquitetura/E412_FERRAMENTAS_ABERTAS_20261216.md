# E412 — avaliação transversal de ferramentas abertas (16/12/2026)
Meta: R$0 incremental por vídeo, sem depender de geração cloud paga. Não trocar componentes comprovados por interfaces desktop.

| Projeto | Decisão e motivo |
|---|---|
| [Open-Higgsfield](https://github.com/wide-trace/open-higgsfield) | Não instalar: interface para APIs externas, custo de inferência não garantido. |
| [Freefield](https://github.com/neuregex/freefield) | Catálogo seletivo de workflows, não stack inteiro. Documentação lista Wan camera 40GB e motion 24.9GB, acima de uma T4 14.56GiB; duas T4 não somam VRAM automaticamente. |
| [ComfyUI-Wan-VACE-Prep](https://github.com/stuttlepress/ComfyUI-Wan-VACE-Prep) | Referência específica para máscaras e outpainting; comparar depois da prova §964, não duplicar GPU. |
| [LTX outpainting](https://docs.ltx.io/open-source-model/feature-guides/editing-effects/in-outpainting/) | Alternativa se VACE não resolver; primeiro confirmar peso/licença e VRAM. |
| [VoiceStudio](https://github.com/debpalash/VoiceStudio) / [VoxCPM2](https://github.com/OpenBMB/VoxCPM) | Usar motor diretamente, Apache-2.0, 30 idiomas, português, voz por descrição. Piloto CPU isolado; manter voz atual. Qwen3-TTS 0.6B/1.7B segunda alternativa. |
| [AutoFlip](https://github.com/google-ai-edge/mediapipe/blob/master/docs/solutions/autoflip.md) | Princípio de câmera virtual que segue região protegida. Implementado planejador de crop temporal com geometria de âncoras, não detector automático. |
| [GroundingDINO](https://github.com/IDEA-Research/GroundingDINO) + [Grounded SAM 2](https://github.com/IDEA-Research/Grounded-SAM-2) | Melhor hipótese para localizar e rastrear objetos abertos (avião, turbina, baleia) separadamente da interpretação semântica; validar pesos/latência e controles reais antes de adicionar. |
| [PySceneDetect](https://github.com/Breakthrough/PySceneDetect) | BSD; comparar contra detector de cortes existente E409, não duplicar sem ganho. |
| [FootageFlow](https://github.com/xcslys99/FootageFlow) | Referência de 22 fontes. Não instalar interface Swift/.NET; motor já usa Commons, NASA, Archive, stock, Openverse e web. Acrescentadas descoberta LoC de filmes e SepiaSearch (PeerTube), sem chave; avaliar ESA/Dareful depois. |
| [yt-dlp](https://github.com/yt-dlp/yt-dlp) | Resolver metadados e variantes públicas, inclusive alguns players Brightcove, sem promessa universal ou contorno de acesso. Ainda não integrado nesta rodada. |

## Implementação
- Descoberta universal: duas novas rotas de metadados, sem crédito factual/uso/download; teste de rede independente. O bloqueio de aquisição não se resolve só com mais links. A próxima ponte deve resolver recibos de itens e variantes autorizadas; evitar baixar automaticamente domínios federados arbitrários.
- Câmera: crop de aspecto exato 9:16, origem par, suavização, proteção de todas as caixas, falha explícita se não caber; fluxo óptico LK com checagem ida/volta, compensação mediana do fundo em translação horizontal. Não é prova semântica, não detecta objetos sozinho e não está ligado ao render canônico. Próxima prova: rastreamento real e cortes, zoom/setas sobre âncoras, comparação visual no Remotion.
- Voz: piloto CPU em texto português, sem clonar terceiros, mede latência, duração e integridade; precisa escuta, ASR/tempo por palavra e consistência multi-trecho. Não usar áudio experimental em filme nem trocar voz aprovada.
- Qwen4B 2/4 controles objetivos: não homologado. Separar detector, compensação geométrica, pesquisa semântica (CLIP existente; SigLIP2 candidato) e revisão factual independente.
- E412 Wan §964 run 49887816559 SUCCESS, artefato 17042485801, revisão visual pendente. Nenhuma nova GPU nesta rodada.
- Prioridade de produção: material real vertical ou crop verificável; se não couber, outra fonte ou composição editorial de tela cheia; VACE só onde necessário e aprovado, material gerado identificado como ilustrativo.
- Não prometer qualquer vídeo sobre qualquer tema como se material factual sempre existisse: fallback em gráficos/mapas/diagramas e reescrita factual, sem forjar registro histórico. Não promover automaticamente nem mudar main/Claude.
