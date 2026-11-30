# Referência visual do proprietário — 30/11/2026

Escopo: escala e composição, NÃO aprovação de conteúdo, voz ou publicação.
Dois MP4 encaminhados pelo proprietário, ambos 512×910, 240 quadros, 30 fps, 8 s. Nove amostras de cada examinadas. Coordenadas abaixo em canvas de trabalho 720×1280; a composição original ScientificExactE4013 (ramo não-clean) coincide com a geometria das referências. Não inferir aprovação de outros elementos.

| Componente | Geometria de referência |
|---|---|
| DNA (5766644415151189881.mp4; SHA256 c386e52389ec9dcef649989ec8dd449b41c82622835b5ff5b544b87d58b40d99) | canvas nativo integral 720×1280, câmera original FOV 35°, enquadramento geral original (distância de fit ×1,5), zoom progressivo de 36% após frame 144; fundo contínuo com degradê local de contraste. Não recortar em palco horizontal. |
| Ondas (3186547562272970655.mp4; SHA256 581b4b8f91915c1c7b2cf5ddfb3b1e03e84945921dd984b0cff026cb829e7cdb) | painel x36..684, y329..889; 90% da largura, 43,75% da altura. Medida observada no MP4: x~26..486, y~234..632. Eixos y430,590,780; preservação da proporção e margens. Não esticar para 760px. |
| Identidade | x44, marca y185, linha y230, card y247; tamanhos 30/27px no renderer original. |
| Legenda | x44, y946, largura 620, tamanho 41px (equivale a 61,5 em 1080); branca, 1 palavra amarela, contraste local. Pode sobrepor DNA/mídia; não deslocar automaticamente para faixa preta extra. |
| Crédito | x44, y1070, discreto; nunca sobre o detalhe essencial. |

Checklist obrigatório:
1. Escolher geometria conforme forma do conteúdo, não usar um palco único para tudo.
2. Preservar composição original antes de ajustar textos; sobreposição é aceitável fora da região essencial para compreender a ação.
3. Plano geral DNA não pode virar miniatura; zoom deve continuar orgânico e preservar o par explicado. Comparar quadros com referência, não apenas altura do canvas.
4. Gráfico deve conservar proporção de referência, não esticar altura/amplitude por estética; verificar curva, rótulo e resultado.
5. Medir texto, contraste e colisão com ROI crítica; não tratar todo o frame como região proibida. Na dúvida, reposicionar texto ou dividir frase, nunca reduzir automaticamente a mídia.
6. Sem entrega de regressões antigas. Próxima entrega útil: montagem documental integrada, não nova série de testes isolados.
7. Referências não homologam a voz nem a publicação. Verificar UI de redes em revisão humana. Não alterar main.

Implementação: exportar no ramo original do renderer, retirar somente marca/subtítulo/legenda/crédito rasterizados, preservar degradê e rótulos científicos (par A–T real). Depois admitir apenas os hashes verificados em perfil de composição nativo, com texto independente e sobreposição localizada. Não registrar automaticamente nem tratar como novo template.
