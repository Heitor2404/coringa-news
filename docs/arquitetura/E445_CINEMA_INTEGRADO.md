# E445 – integração cinematográfica, áudio e handoff privado

20/12/2026. Branch `chatgpt-e414-integracao-20261217`; base E443 `ccb73a056b0dd9b3dc41eb00d62eea00d95c5810`. Sem main, sem tocar ramo Claude, nenhum serviço pago, nenhuma publicação.

## Referência Chart Maps

Vídeo recebido: 64,4 s, 512 × 910. Inspecionado por amostras a cada 2 s; abertura com foto conectada à localização em satélite; zoom entre ilha e costa, texto sobre geografia, indicação progressiva de distância, proibição e duração, retorno à ilha, transição para filmagem aérea. A abstração aprovada é a linguagem de explicação cartográfica, não o layout, a identidade, os ativos, a trilha, a animação explicativa em card branco, as legendas ou a marca do terceiro. Sem reaproveitar bytes do vídeo. Taiwan continua a identidade própria, sem legenda contínua. Efeitos devem ficar abaixo da voz; o vídeo de referência tem pico digital 0 dBFS, não um alvo de mixagem.

## Handoff

Receber o pacote de estágio do Claude sem executar o código contido nele. ZIP limitado e extração protegida; hash do arquivo, metadados, caso e revisão vinculados; a autorização não é herdada. O mesmo E413/E412/E405 reconstrói o preflight sem rede de origem, sem render ou voz. Estados de prontidão exigem aprovação de ambos os lados, nenhuma lacuna central, capacidade e plano estritamente maiores que 60 s, e ocupação planejada aprovada.

```sh
python -m scripts.e445_handoff --tag review-e426-d16-apollo11-50425113798-1 --root stage_documental/e445-apollo
```

Alternativa offline: `--archive pacote.zip --archive-sha256 <SHA256> --root stage_documental/e445-apollo`. O recibo `result/handoff.json` indica bloqueio real ou disponibilidade **para** a etapa canônica de voz; não sintetiza voz, nem autoriza publicar. O arquivo de estágio do Claude permanece inalterado. A abertura filmada não é substituída por mapa ou fotografia nem recebe aprovação derivada da expansão Wan.

E443: recuperar o pacote private exact master e enviá-lo apenas ao bot privado já configurado, com CAS por hash de vídeo e destino, sem reenviar após falha ambígua e sem recompressão. Material de laboratório, não prova factual ou aprovação comercial. Os relatórios técnicos do master são preservados (61 quadros, zero bordas pretas evitáveis na métrica e recuperação durável). Entrega só se houver recibo Telegram.

## Protocolo de validação

Um workflow consolidado com testes, TypeScript, prova cartográfica e entrega/recepção de pacotes em jobs independentes. Nenhum novo Wan, VoxCPM2, Gemini de visão ou aquisição do Claude. Não tratar o sucesso de CI como três filmes prontos.

## Alterações artísticas consolidadas

* Câmera ATLAS: inclinação de até 18° e rotação de até 12° sobre raster real, relação geográfica de dois pontos já verificados, cálculo de uma amplitude segura ao longo de todos os quadros, retorno plano caso perca cobertura/ROI. Recibo de câmera capturado da renderização real e vinculado ao MP4 e props; não altera a geometria registrada dos rios e instalações. Relevo 3D e novos tipos de mapas continuam condicionados a dados/licenças, não foram homologados neste bloco.
* Sinalização: círculo, seta, pontilhado, contorno, marcador, medida, proibição, alerta, foto conectada, brilho e texto rastreado. Contrato pós-voz com âncora em fala medida, SHA do ativo, fato e revisão, trajetória de câmera e ROI; a projeção é refeita para cada quadro. Círculo pode derivar da revisão já existente; os demais exigem observações/geométricas explicitamente revisadas, nunca inferência livre. A falta dessa informação não cria marca.
* Áudio: efeitos procedurais originais e gratuitos, selecionados por evento visual efetivamente resolvido, limite de densidade, níveis de fala, proteção de pico e duas atenuações possíveis; o AAC real precisa passar E405/E428 e os pacotes de vídeo devem permanecer idênticos. Se falhar, retorna à narração sem efeito e a entrega canônica exige recibo íntegro. O laboratório local 60,6 s é sintético, não narração VoxCPM2 nem prova comercial.
