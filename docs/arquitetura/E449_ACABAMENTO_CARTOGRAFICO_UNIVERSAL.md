# E449 — acabamento universal sobre a E448 funcional

## Decisão do proprietário (21/12/2026)
As duas provas E448 cumprem sua função, explicam o assunto, ocupam a tela e são compreensíveis. O proprietário gostou e concordou com a avaliação de que a base funcional está aprovada, não o acabamento comercial. Não substituir o contrato fonte→mapa→revisão; melhorar a composição e integrar som/plano.

## Base geográfica
- Fundo regional WMS Blue Marble Shaded Relief Bathymetry da NASA GIBS (imagem JPEG original 1620×2880, EPSG:3857, BBOX idêntico ao dado científico). Contexto estático do relevo/batimetria, **não** imagem da data do fenômeno. O produto é mosaico satelital e relevo sombreado, não um DEM tridimensional em tempo real. URL canônica, bytes originais SHA-256, cache persistente por URL/hash, crédito e licença vinculados ao source. Sem interpolação física; gradação apenas do fundo.
- Na ausência de base registrada, preserva fallback Natural Earth (baixa resolução explicitada no crédito); não mascarar falha de um fundo expressamente solicitado. Natural Earth dados de contexto públicos, arquivo 50m populated places simple v5.1.2 original fixado por SHA-256, cidades escolhidas por escala, visibilidade e espaçamento, jamais interpretadas como cidades atingidas. Rótulos de referência separados de marcadores de evento, com coordenadas amarradas à fonte, sem inventar relação causal.
- Dados e termos: https://science.nasa.gov/earth/earth-observatory/blue-marble-next-generation/topography-bathymetry-maps/ ; https://nasa-gibs.github.io/gibs-api-docs/#data-use-guidance-and-acknowledgements ; https://www.naturalearthdata.com/about/terms-of-use/ ; https://naturalearth.s3.amazonaws.com/50m_cultural/ne_50m_populated_places_simple.zip .

## Composição e fiscalização
- Novo perfil E449 de câmera compartilhada por raster, amostras e ancoragem geográfica. Inclinação e rotação moderadas, zoom progressivo dentro dos limites de recorte conhecidos, sem pintar pixels além da fonte nem simular deslocamento de fenômenos. Preservação exata do perfil legado E448 para provas já aprovadas. Linha temporal mostra progresso pelos instantes reais (não uma escala física contínua), rótulos ancorados com verificação de colisão e hierarquia; campo mantém amostras discretas, paleta e qualificação.
- Recibos de composição vinculam o perfil e hash da cartografia; provas reconstruídas por pixel. Som associado a instantes/eventos visuais verificados, não à intensidade ou ocorrência imaginada; reutiliza o sintetizador e proteção de voz E444. O fluxo factual e aprovação independente E448 são preservados.
- O novo handoff aceita apenas metadados estruturados e evidência factual revisada; não inventa produto, área, datas, nem realiza aquisição caso a entrada esteja ausente. Reuso do cache condicionado a escopo e fatos. Não altera o planejador ou branch Claude.

## Limites
Duas cenas de diagnóstico, não documentários integrais. Nenhuma aprovação independente nova pode ser assumida; catálogo científico inicial IMERG/VIIRS, não existe um campo de onda Tonga no pacote. Mosaico estático não é prova do evento; relevo 3D verdadeiro exigirá DEM e renderer próprios onde apropriado. Não há nova GPU, geração Wan, voz ou API paga; sem publicação pública. Homologação comercial só após documentários completos e revisão do proprietário.
