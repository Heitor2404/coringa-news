# E411 — interface entre aquisição e arte

A saída do Claude hoje contém apenas JSON. O trabalho de arte não recebe os bytes que o runner descartou. Antes de finalizar o job produtor, na versão integrada (não modificar a branch Claude sem coordenação):

```bash
python -m scripts.e411_source_checkpoint stage_documental/e411 /tmp/e411-selected
python -m scripts.e411_source_checkpoint stage_documental/e411 /tmp/e411-selected --verify
```

O checkpoint agrupa os originais efetivamente selecionados por SHA, preserva o vínculo ao plano e não baixa nada. O diretório deve ser entregue somente ao armazenamento privado autorizado; não enviar a redes ou liberar direitos. O revisor canônico deve verificar a pertinência e os direitos, registrar ROI/janelas verificadas, e só depois entregar ao compositor existente. O código não abre livros nem concede aprovação. Não substituir a recuperação por novo download geral.

A arte já aceita os metadados do E411 com `scripts.e411_art_handoff`, e a fila factual é `scripts.e411_art_review_queue`. Esquemas proporcionais explícitos podem ser produzidos por `scripts.e411_proportion`; apenas diagnósticos sem aprovação semântica. Para mecanismos e relações sem valores explicitamente ancorados, fornecer grafo/elementos/ações e fonte, não preencher a lacuna com texto ou forma decorativa. A geometria, duração medida da voz e fiscal final continuam sendo do fluxo canônico.
