"""Selective E409 timing diagnosis: manifest-verified JSON only, no media or replay.
The known recording is bound through the original checkpoint SHA.
"""
import json,os,tempfile
from pathlib import Path
from scripts.qa_recuperar_cofre_e405 import LeituraExata,TransporteHistorico,C
from scripts.retomar_lancamento_e406 import localizar_por_tag
from src.v4.checkpoint_incremental_e405 import ObjetosPersistentes
from src.v4.formatos import asset_first_e405 as AF,duracoes_medidas_e407 as DM
from scripts.refinar_duracoes_e409 import refine
from scripts.qa_e409_instalacao_real import guard
from src import voz
PREFIX='stage_documental/e254/'
def select(client,root,run,commit,names):
    tag=f'review-objetos-e405-rota-tibete-avioes-{run}-{commit}'
    rel=localizar_por_tag(client,tag,paginas=10)
    o=ObjetosPersistentes(TransporteHistorico(client,rel,tag),raiz=root,limites=[root/PREFIX])
    if o.invalidos:raise ValueError('E409-MANIFEST')
    all_entries=dict(o.mapa)
    selected={k:v for k,v in all_entries.items() if k.startswith(PREFIX) and Path(k).name in names
              and type(v.get('bytes')) is int and 0<v['bytes']<=15_000_000}
    o._carregar=lambda:selected
    o.mapa=selected
    o.restaurar(root)
    return all_entries,{k:json.loads((root/k).read_text()) for k in selected}
def main():
    guard();cl=LeituraExata()
    m=cl.get('/repos/'+C.REPO)
    if m.get('private') is not True or m.get('id')!=1454059520:raise ValueError('E409-PRIVATE')
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        orig,docs=select(cl,root/'original',48637421190,'33a6ceeb21a3',{'revisao.json','duracoes-medidas-e407.json','narracao-palavras-medidas.json'})
        report=docs[PREFIX+'revisao.json']
        if report.get('publish') is not False:raise ValueError('E409-REPORT')
        wavs={v['sha256'] for k,v in orig.items() if k.startswith(PREFIX) and Path(k).name=='narracao48k-raw.wav'}
        if not wavs:raise ValueError('E409-WAV-MANIFEST')
        def valid(d):
            return d.get('audio_sha256') in wavs
        def pick(all_docs):
            dm=[d for d in all_docs.values() if d.get('schema')==DM.SCHEMA and d.get('medicao')=='PALAVRAS_MEDIDAS' and d.get('publicar') is False and valid(d)]
            words=[d for d in all_docs.values() if d.get('schema')=='coringa.e407.palavras_medidas.v1' and valid(d)
                   and voz._medidor_aceito(d.get('medidor') or {})]
            return next(((d,w) for d in dm for w in words if d['audio_sha256']==w['audio_sha256']),None)
        p=pick(docs)
        if p is None:
            _,backup=select(cl,root/'measure',48622138653,'40042852ed5f',{'duracoes-medidas-e407.json','narracao-palavras-medidas.json'})
            p=pick({**docs,**backup})
        if p is None:raise ValueError('E409-MEASUREMENT-NOT-BOUND')
        d,w=p;diag=[]
        _,changes=refine(AF.units(report['case']),d['por_texto'],w['palavras'],normalize=voz._norm,diagnostic=diag)
        rows=[x for x in diag if any(k.startswith('f2:') for k in x['units'])]
        result={'publish':False,'source_run':48637421190,'status':'SPLIT_AVAILABLE' if changes else 'NO_SAFE_REFINEMENT',
                'words':len(w['palavras']),'duration_keys':len(d['por_texto']),'target_pairs':rows,
                'changes':changes,'new_voice':False,'media_restored':False,'replan':False}
        print('E409 TIMING DIAG '+json.dumps(result,ensure_ascii=True),flush=True)
        # A negative diagnostic is a valid result, not a crashed pipeline.
        if os.getenv('GITHUB_OUTPUT'):
            with open(os.environ['GITHUB_OUTPUT'],'a') as f:f.write('has_split='+('true' if changes else 'false')+'\n')
if __name__=='__main__':main()
