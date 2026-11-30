# Auditoria de desconexão — pauta Afeganistão, 30/11/2026

**REPROVADO pelo proprietário. Não publicar, não repetir render.** Run 46531963269, mensagem Telegram 812, SHA f5b27af6c78eac69d5e75a7a3243d781db16e65cc32d434086679a6a952249f8, 1928 quadros, 64,2667s. A folha de 17 quadros do filme e a folha de 20 amostras das janelas VOA foram abertas e inspecionadas. Voz não foi ouvida nesta auditoria; não alegar aprovação auditiva.

## Causa raiz comprovada

Não houve evidência de troca de branch ou de uso do renderer antigo: o workflow executou FilmeEditorial na branch experimental. Porém **o script de pauta montou props diretamente, sem passar pelo contrato/preflight editorial que já existia**. Em scripts/pauta_afeganistao_montagem.py, a função panel() (linha 67) desenha PNGs com PIL; add() trata-os como fotos representativas; o trecho final chama apenas D.anexar_audio_documental (linha 149). Não chama F.avaliar/F.preparar, nem gate_filme_completo, direcao_eventos, fiscal_progressao, composição adaptativa por ROI, ou intake/postvoice quantitativo. Contraste: scripts/qa_documentario_geografia_e219.py linha 587 chama F.preparar; scripts/qa_integral_e390.py exige base auditada READY_PRIVATE, atlas_binding e preserva rotas por cena. O relatório Taiwan de 19/11 já proibia exatamente substituir provas por cartões.

A tentativa ATLAS importou scripts/qa_documentario_geografia_e219.py e falhou com No module named 'bs4'. O except Exception substituiu o mapa por um PNG de texto, registrando map-fallback.json, sem impedir render/entrega. Não se concluiu que corrigir bs4 basta para obter mapa: o fiscal cartográfico ainda precisa passar. A composição E390 usa mapa autenticado, não fallback de texto. 

## O que de fato saiu

| Classe | Segundos |
|---|---:|
| Cartões estáticos autorais | 36,93 |
| Gráfico numérico | 3,53 |
| Stock de escrita | 7,73 |
| Arquivo VOA | 13,10 |
| Foto hospitalar 2009 | 2,97 |
| ATLAS | 0 |

40,47s (63%) em cartões ou gráfico; 13,10s (20%) de vídeo real do país. Entre 20,90 e 36,60s foram quatro cartões seguidos. A abertura é cartão, não a prova audiovisual prometida. O encerramento é cartão de 6,93s. Escrita de escritório reaparece e não mostra prontuário. Os horizontais VOA foram marcados cena_integral e documentary_integral_required, sem ROI/enquadramento dirigido; aparecem como pequenas faixas centrais, embora a tipografia Taiwan esteja presente. Não se deve remover marca de atribuição; procurar outra janela/mídia quando o enquadramento não for viável. A folha de janelas mostra que o corte de Cabul 9–12,1s sai de mãos escrevendo para rosto de estudante, contrariando a própria curadoria: não associar à denúncia nem expor sem revisão. A costura e o caminhão de rua apenas contextualizam. A foto de hospital 2009 não representa o caso atual.

## QA e entrega

27 testes passaram, mas eram regressões de política/animação científica e composição, não a validação editorial desse episódio. qa.json: technical_gate true, text_errors [], visual_approval PENDING, rights_review PENDING, voice_approval PENDING. A função finalizar() enviava automaticamente quando não havia erro de texto; não exigia portão editorial, prova de mapa, cobertura ou inspeção do filme. Logo o verde do CI não atesta qualidade. Recebimento 812 comprovado, não homologação.

## Contenção e retorno à rota existente

- Quarentena dos dois workflows específicos de montagem: somente dispatch, bloqueio explícito antes da montagem; finalizador não envia mais Telegram. Preservar scripts e arquivos para auditoria, não apagar ativos ou motor.
- Não fabricar novo template/renderer de pauta, não contornar gate com PROVA_VISUAL_PRIVADA para entregar filme supostamente postável.
- Recuperar WAV autenticado e mídias já adquiridas, manter fontes e direitos pendentes; priorizar aquisição de evidência relacionada a saúde/educação, não vídeos genéricos.
- Próxima montagem: plano canônico por necessidades/fatos e janelas de voz, media no catálogo/recibos verificáveis, F.avaliar/F.preparar e gate integral existentes; mapa PalcoMapa original com dependências explícitas e comprovante, sem fallback textual; enquadramento por ROI/identidade Taiwan; explicação visual com movimento e âncora na fala, gráfico existente, nenhuma bateria de PNGs; se não houver prova ou capacidade homologada, bloquear a cena e revisar a pauta.
- Antes de entrega, relatório de cobertura editorial, quadros de cada trecho, checagem de sincronia e áudio; aprovação visual e direitos individualizados, não inferidos de CI. Não reativar a rota rejeitada. Não gerar TTS novamente. Sem main, publicação, API paga, retomada E403.

A correção nesta rodada é contenção e diagnóstico da integração, NÃO um novo vídeo corrigido.
