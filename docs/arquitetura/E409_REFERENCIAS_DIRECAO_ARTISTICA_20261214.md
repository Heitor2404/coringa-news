# E409 — Referências e contrato de direção artística (14/12/2026)

Base: d041324037c08f33c63c796c7599834b1a4b9fd5 (E408 §853). Frente ChatGPT independente de claude-e409-operacao-comercial-20261214. A autorização do Heitor nesta sessão é implementar as técnicas discutidas, não publicar nem repetir a integral do Tibete.

## Referências aprovadas para estudo

- Vox, Short sobre Vancouver (90,4 s): frase estável, palavra ativa preta sobre amarelo, título/card, identificação, mapa e explicação causal progressiva.
- Neo, Why Our Ocean Maps Are Terrible (59,0 s): gancho, quebra de expectativa, investigação visual, aproximação até detalhe/pixel, comparação de escalas, mecanismo sonar e retorno à imagem inicial. Timbre/atuação vocal ainda não verificados por escuta direta.
- The B1M, New Orleans May Need to be FULLY RELOCATED (76,1 s): recorte vertical de filmagens, manchetes e marca-texto, traçado cartográfico, dados na imagem.
- Taiwan continua como identidade, não copiar branding de terceiros. Referências são para estudo de técnicas; os arquivos de terceiros não são insumos de publicação e não serão adicionados ao repo público.

A análise anterior decodificou quadros para diferenças visuais e usou amostragem semântica. Não atribuir métricas de retenção, contagem exata de cortes ou autoria de áudio a essa análise.

## Contrato de execução, sem reescrever componentes existentes

| Frente | Técnica | Critério para homologação |
| --- | --- | --- |
| E409.1 | Maior área útil, recorte protegido, acompanhamento do sujeito, texto sobre mídia | Comparação de pixels reais com E408, sem remover a região essencial, sem colisão com legenda, sem blur contado como evidência. Proteger originais com informação distribuída; se não couber, composição complementar ou material distinto. |
| E409.2 | Zoom-in/out motivado, pan, escala, transições com aceleração/desaceleração, progressão intraplano | Intenção editorial + alvo/intervalo verificado + trajetória segura em todos os quadros; não autorizar movimentos decorativos nem contabilizá-los como progressão. Preservar tempo suficiente para a leitura. |
| E409.3 | Setas, círculos, contornos, linhas, pulsos, medidas, identificadores, comparações, marca-texto | Âncora de fala, geometria ligada à fonte e visibilidade, sem encobrir evidência. Números e traçados factuais exigem fonte; simulações explicitamente ilustrativas. Reutilizar ObservedFocus, focusViewport, MotionSupplement, MotionEditorial e ATLAS. |
| E409.4 | Aquisição de animações existentes, integração; 2D reutilizável e cartografia própria | Preferir material adequado com permissão de uso; contrato de procedência, janela e revisão; não criar 3D complexo por padrão. |
| E409.5 | Legendas Vox, hierarquia tipográfica, cards, números, profundidade, seleção contextual | Frase estável, destaque único quando medido, texto preto em amarelo, leitura em celular, sem saltos de layout, sem texto sobre evidência. Não inventar informação ou destacar palavra sem marca temporal; manter identidade Taiwan. |
| E409.6 | Fiscalização da contribuição visual | Receipts por quadro, teste negativo e comparação com referência; qualidade técnica não substitui avaliação humana. |
| E409.7 | Eficiência | Renderizar trechos isolados, restaurar checkpoints, não repetir IA/TTS/download, comparar tempos reais. |
| E409.8 | Prova integrada | Prévia curta com mídia autenticada e voz preservada, seguida de revisão humana; integral somente depois de viabilidade editorial/artística. |

## Interface com Claude

Roteiro: gancho demonstrável, quebra de expectativa, investigação, explicação, revelação, consequência e encerramento conectado ao início, quando pertinente; não impor molde idêntico a toda pauta. Pedir medição da voz existente, pausas e mixagem antes de trocar a voz. Não gerar voz do Tibete novamente. Não relaxar portas semânticas nem promover limites de duração sem progressão verificada. Claude controla aquisição/roteiro/planejamento/tempo de produção; alterações em contratos compartilhados devem ser alinhadas por commit, não por sobrescrita de branches.

## Primeira implementação

bd15c646185d: todos os cinco pontos de legenda documental do compositor chamam um único helper. No contrato canônico, com exatamente um hl=true, a palavra usa fundo GOLD e texto #111; espaçamento, peso, fonte e geometria não variam. A legenda sem destaque ou com múltiplas marcas mantém a aparência anterior; sem inferir índice de fala. MeasuredDocText continua medindo fit e colisão. A continuidade temporal do texto depende dos grupos já gerados no upstream; esta alteração não prova que todas as frases reais permaneçam estáveis.

cebfdbca1e62: controle de navegador com imagem sintética da E408, WAV silencioso e intervalos de laboratório (não fala medida), três quadros, verificação de posição/fonte da frase, pixel amarelo móvel e glifo escuro. Sem vídeo integral, API, cofre, voz real ou mídia de referência. CI ainda a executar. Não declarar homologação real.

Próximas intervenções: verificar CI, corrigir somente falhas novas; comparar legenda com amostras reais do motor e upstream; agrupar enquadramento + movimento + destaques com evidência autenticada; entregar prévia curta antes da integração. Não abrir mais subprojetos de renderização.
