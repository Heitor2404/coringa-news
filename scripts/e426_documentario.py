"""UM comando -> documentário factual planejado, revisado e medido (prévia muda), para qualquer assunto.
python -m scripts.e426_documentario "Quero um vídeo sobre X" <saida> [minutos]
E411 (pesquisa, roteiro verificável, acervo) -> revisão local homologada -> recuperação de lacunas -> planejador
canônico, mapas, tela e prévia. Para em BLOQUEADO com as frases que faltam; nunca baixa o mínimo de 60 s,
nunca gera voz e nunca publica."""
import json,sys,time
from pathlib import Path
from scripts.e426_recuperar import gravar,ler,recuperar
MIN_S=60.
def relatorio_inicial(case,pasta):
    from src.v4.formatos import diretor_visual_e202 as D,asset_first_e405 as AF
    from scripts.revisao_dirigida_pauta_e409 import relatorio
    tri=D.triagem_documental(case['necessidades'],case['fatos'],progressivo=True)
    for n in tri:n.update(exigir_evidencia_direta=True,exigir_legibilidade=True,preferir_imersao_vertical=True)
    AF.bind_director_scope(case,tri);return relatorio(case,tri,{},Path(pasta))
def estado_final(editorial,gate):
    """Só o planejador canônico libera; a duração é a da FALA com prova, não a soma das imagens."""
    s=float(editorial.get('speech_words') or 0)/2.6;falta=[]
    if editorial.get('missing_core_units'):falta.append('NUCLEO:'+','.join(editorial['missing_core_units']))
    if s<MIN_S:falta.append(f'FALA_COM_PROVA:{s:.1f}s<{MIN_S:.0f}s')
    if not gate.get('pronto_para_tts'):falta.append(str(gate.get('motivo') or 'PLANEJADOR'))
    return {'estado':'PRONTO_PARA_VOZ_APROVADA' if not falta else 'BLOQUEADO','faltas':falta,'fala_s':round(s,1),'publicar':False,'custo_usd':0}
def executar(comando,saida,minutos=140):
    from src.v4.autonomia_e411.motor import executar as e411
    from scripts import e413_consolidar as C
    t0=time.monotonic();saida=Path(saida);a=e411(comando,saida/'e411');b=saida/'e411/brief.json';caso=ler(b).get('caso') if b.is_file() else None
    if not caso:
        r={'estado':'BLOQUEADO','faltas':a.get('bloqueios') or ['SEM_ROTEIRO_VERIFICAVEL'],'publicar':False,'custo_usd':0};gravar(saida/'estado.json',r);return r
    est=saida/'estagio';est.mkdir(parents=True,exist_ok=True);(est/'originais').mkdir(exist_ok=True);rep=relatorio_inicial(caso,est)
    pf=saida/'e411/portfolio-revisavel-e412.json';sem=[x['candidate'] for x in (ler(pf)['assets'] if pf.is_file() else [])]
    rec=recuperar(rep,est,caso['editorial_asset_first']['subject_queries'][0],max(300,minutos*60-(time.monotonic()-t0)),pauta=caso['id'],sementes=sem)
    con=C.executar(est,saida/'previa',rede=True)
    r={**estado_final(ler(saida/'previa/editorial.json'),ler(saida/'previa/strict-gate.json')),'caso':caso['id'],'provados':rec['provados'],'faltam':[x['unidade'] for x in rec['depois']],'previa':con.get('duration_s'),'tempo_s':round(time.monotonic()-t0)}
    gravar(saida/'estado.json',r);print('E426-DOCUMENTARIO',json.dumps(r,ensure_ascii=False),flush=True);return r
if __name__=='__main__':executar(sys.argv[1],sys.argv[2],float(sys.argv[3]) if len(sys.argv)>3 else 140)
