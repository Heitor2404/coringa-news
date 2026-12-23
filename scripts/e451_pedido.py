import json,sys
# uso: pedido.py rodada rotulo=slug=run_anterior|-
T={'niagara':'as Cataratas do Niágara','grandcanyon':'o Grand Canyon','kilauea':'o vulcão Kilauea','yellowstone':'o Parque Nacional de Yellowstone','goldengate':'a Ponte Golden Gate','perseverance':'o rover Perseverance em Marte','apollo11':'a missão Apollo 11','artemis':'a missão Artemis I','hoover':'a Represa Hoover'}
r=sys.argv[1];ts=[]
for a in sys.argv[2:]:
    s,ant=a.split('=');e=f'stage_documental/e451-{s}'
    c=[] if ant=='-' else [{'tag':ant,'arquivo':'estagio.zip','em':s}]
    ts.append({'rotulo':f'{r}-{s}','modelo':'4B','node':'1','redator':'1','limite':355,'cache':s,'cofre':c,'arquivar':e,
     'comando':f'python -m scripts.e451_documentario "Quero um vídeo sobre {T[s]}" {e} 285 --cache cache-e444/{s}'+(f' --retomar entrada/{s}' if c else '')+f'; rm -rf {e}/prevoo; for f in estado.json roteiro-e451.json diario-e451.json caso.json; do cp {e}/$f out/ 2>/dev/null; done; for f in candidate.mp4 contact.jpg editorial.json strict-gate.json consolidado.json props.json inspecao-tela.json; do cp {e}/previa/$f out/ 2>/dev/null; done; test -f out/estado.json'})
json.dump({'rodada':'e451-'+r,'tarefas':ts},open('.github/e426/pedido.json','w'),ensure_ascii=False,indent=1)
