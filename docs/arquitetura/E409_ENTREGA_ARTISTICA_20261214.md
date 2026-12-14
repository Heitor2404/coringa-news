# E409 — entrega artística para integração com Claude (14/12/2026)

Base compartilhada anterior: ef99ccc13f0e. Ponta da implementação artística: 7b3edb75597baa085edf62173ab9d7f6218ae629. Branch chatgpt-e409-integracao-20261214. A frente Claude deve continuar independente; integrar uma única vez após a entrega editorial, sem sobrescrever a continuidade ou aplicar alterações por cima de código divergente.

## Comprovantes
- Run 49421188274: 112 testes aprovados, tipografia e legenda com uma instância na fixture, prevenção de legendas duplicadas, zoom fotográfico protegido e cinco segmentos nativos de altitude renderizados e aprovados pelo fiscal técnico. Descida: maior intervalo quase estático 1,5s, antes 6s. A animação usa fixture sem voz, não as durações reais do corte.
- Run 49422247991: mapa original autenticado, 150 quadros decodificados, 1080×1920, 5s, zoom final 12,763, viewport editorial 6200×4800m. Fração máxima de pixels quase pretos 0,0015 (0,15%). Isso não mede nitidez, nem comprova visibilidade da pista. Base Sentinel-2 2016; não afirmar configuração atual.
- Mapa e quadros em resolução original no cofre privado, release draft 482458560: https://github.com/Heitor2404/coringa-cofre/releases/tag/untagged-7be4830967691dfe7365. SHA-256 MP4: 0222369311f47311082fe4c5c542ff97c0f58c3f7dfeb61eec5da2bb87849c4e.

## Superfície de integração
Desde a base compartilhada, as mudanças de produção da arte estão nestes arquivos:
- motor4/remotion/src/formatos/AltitudeComparisonE409.tsx
- motor4/remotion/src/e409-dados-index.tsx
- motor4/remotion/src/formatos/FilmeEditorial.tsx
- src/v4/formatos/portao_visual_e408.py

Testes/diagnósticos: motor4/scripts/qa_e409_caption.mjs, motor4/scripts/qa_e409_native_motion.mjs, tests/test_portao_visual_e408.py, scripts/diagnostico_resumido_e408.py, scripts/qa_e409_mapa_inspecao.py e workflows qa-e409-visual-offline.yml e qa-e409-mapa-inspecao.yml. Manter os contratos de identificação, geometria e voz. Não repetir workflow de inspeção do mapa durante integração sem motivo.

## Portões de integração
1. Registrar SHA da entrega Claude e comparar com a base comum; reconciliar alterações compartilhadas e ambos os registros de continuidade.
2. Confirmar cobertura estrita >=60s, promessa central, identidade das revisões, conflito temporal resolvido, narração existente medida e preservada, sem passagem condicional. O último resultado integrado conhecido permanece 49,2s.
3. Renderizar somente os segmentos nativos nas fronteiras reais do novo corte e aplicar fiscal técnico, revisar a posição das legendas e o mapa já recuperado; confirmar recebimento de props novas e preflight visual.
4. Revisar visualmente o resultado real, incluindo legibilidade, movimento explicativo, ocupação, pista visível no mapa e ausência de duplicação de textos. Não usar aprovação de fixture como aprovação editorial/humana.
5. Produção integral privada apenas quando os portões autorizados passarem. Publicação suspensa até autorização do titular.

Nenhuma nova aquisição, voz, API paga ou render integral é necessária para esta entrega. A estética final continua pendente. Não fazer nova sequência de alterações cosméticas enquanto não existir o corte editorial revisado.
