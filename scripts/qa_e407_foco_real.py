"""Private, silent real-source adaptation demonstration, no production credit.
Reuse archived original bytes and explicitly selected sampled windows.
The actual shared external adapter and E213 compositor run unmodified.
"""
import json,os,subprocess,time
from pathlib import Path
from scripts.qa_e407_recibos_artistica import open_tag
from scripts.qa_recuperar_cofre_e405 import LeituraExata,C
from scripts.animacoes_externas_e406 import adapt
from scripts.qa_pixels_finais_e405 import sha
from src.v4.formatos import ponte_animacao_editorial as B,politica_animacao as PA
ROOT=Path('qa_e407_foco_real')
PUBLIC=Path('motor4/remotion/public')
TAG='review-e407-fontes-reais-48408468991-1'
EXPECTED={'hidreletrica-convencional':'abe45bf5693545e3fad70019dcba43496450e41ea71b818498937a30b625d610','turbina-tyson':'c515860b06b010eb87b5ddbbca4b28b370536386978d59b97e63a9367105220b'}
SELECTIONS={'hidreletrica-convencional':[(3,'Percurso da água','A água percorre a tubulação.','E atravessa o conjunto da turbina.','tubulação.','turbina.')]}
def write(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2))
def prepare():
    if os.environ.get('GITHUB_REF')!='refs/heads/chatgpt-direcao-artistica-20261209' or os.environ.get('CAIXA_TETO_USD')!='0':raise ValueError('E407-SCOPE')
    ROOT.mkdir(exist_ok=True);client=LeituraExata();meta=client.get('/repos/'+C.REPO)
    if meta.get('private') is not True or meta.get('id')!=1454059520:raise ValueError('E407-COFRE')
    vault=open_tag(client,TAG);vault.baixar('sources.json',ROOT/'sources.json')
    report=json.loads((ROOT/'sources.json').read_text())
    if report.get('publish') is not False or report.get('art_approval') is not False:raise ValueError('E407-SOURCE-SCOPE')
    rows={r['id']:r for r in report['sources']}
    policy_path=Path('motor4/remotion/src/formatos/animation-policy.json')
    policy=json.loads(policy_path.read_text());audit=[]
    for sid,selections in SELECTIONS.items():
        row=rows[sid];out=ROOT/sid;out.mkdir(exist_ok=True)
        raw=out/(sid+'.original');vault.baixar(raw.name,raw)
        if sha(raw)!=EXPECTED[sid] or row['original_sha256']!=EXPECTED[sid] or row['status']!='AMOSTRAS_REAIS_DISPONIVEIS':raise ValueError('E407-ORIGINAL')
        props={'shots':[],'duracao':0.,'preview':True,'private_review_only':True}
        groups=[]
        for idx,title,cap1,cap2,hl1,hl2 in selections:
            win=next(w for w in row['windows'] if w['id']==idx)
            # Manual editorial choice from previously inspected exact samples;
            # never claim an AI approval or automatic search.
            receipt={'publish':False,'original_sha256':sha(raw),'source_duration':row['duration'],'selected':win,'reviewed_windows':row['windows'],'origin':'ASSISTANT_MANUAL_SOURCE_REVIEW','observation':'Janela identificada por inspeção direta das amostras enviadas; qualidade integral ainda pendente.'}
            # Source-relative boxes observed in the owner-supplied 12s preview:
            # source fills x=0..512, y=216..504. This stable second scene
            # shows the blue conduit and the turbine assembly. Pointer marks
            # the conduit, not an unverified flow vector.
            focus={'publish':False,'source_sha256':sha(raw),'source_start':win['start'],'frames':180,
                   'origin':'INSPECAO_ASSISTIDA_PRIVADA','timing':'EDITORIAL_QA_SEM_VOZ',
                   'cues':[{'start_frame':12,'end_frame':88,'bbox':[.50,.36,.88,.59],'label':'tubulação','mark':'pointer','zoom':1.35,
                            'observation':'Trecho azul da tubulação visível à direita em amostras 6 a 8,25 s da prévia recebida.'},
                           {'start_frame':90,'end_frame':168,'bbox':[.275,.31,.435,.63],'label':'conjunto da turbina','mark':'ellipse','zoom':1.95,
                            'observation':'Conjunto vertical, eixo e rotor acima da curva azul visíveis nas amostras 9 a 11,9 s.'}]}
            clip=out/f'window-{idx}.mp4';frames,q=adapt(raw,clip,window=receipt,focus_plan=focus)
            digest=sha(clip);key='qa_e407_real_'+digest[:24]
            action=title+' — demonstração conceitual da fonte externa'
            entry={'status':'CANDIDATO','reference_sha256':digest,'reference_run':int(os.environ['GITHUB_RUN_ID']),'frames':frames,'fps':30,'dimensions':[1080,1920],'clean_layout':'E402_EXPANDED_TAIWAN_PRIVATE','source':row['page'],'credit':row['author']+' · '+row['license'],'allowed_actions':[action],'external_source_rect_1080':q['external_source_rect_1080']}
            # Local lab registry only, no routing_actions or E314 approval.
            PA.POLICY['external_candidates'][key]=entry;policy['external_candidates'][key]=entry
            start=props['duracao'];shot=B.preparar(key,clip,PUBLIC,cid=sid+'-'+str(idx),acao=action,lacuna='Prova privada de adaptação de fonte real, sem homologação.',motivo_lacuna='IMPOSSIVEL_FILMAR',midia_adequada=False,start=start)
            shot['lead']=title;shot['headline']=title;shot['subject']=title
            props=B.inserir(props,shot,len(props['shots']),PUBLIC)
            for j,(cap,hl) in enumerate(((cap1,hl1),(cap2,hl2))):
                groups.append({'start':start+j*3,'end':start+(j+1)*3,'words':[{'w':w,'hl':w==hl} for w in cap.split()]})
            audit.append({'source':sid,'window':win,'clip_sha256':digest,'source_sha256':sha(raw),'source_rect':q['external_source_rect_1080'],'frames':frames,'technical':q,'publish':False})
        props.update(documentary_captions=groups,documentary_caption_origin='TEMPOS_EDITORIAIS_QA_SEM_VOZ',documentary_text_probe=True)
        write(out/'props.json',props)
    write(policy_path,policy)
    write(ROOT/'adaptacao.json',{'publish':False,'art_approval':False,'production_approval':False,'new_tts':False,'new_vision':False,'source_selection':'MANUAL','source_run':48408468991,'clips':audit})
def finish():
    import sys
    from src.v3 import previa_telegram as T
    from src.v4 import entrega_estado_e405 as E
    report=json.loads((ROOT/'adaptacao.json').read_text());results=[]
    chat,_=T.chat_autorizado()
    for sid in SELECTIONS:
        out=ROOT/sid;v=out/'previa.mp4';p=json.loads((out/'props.json').read_text());probe=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(v)]))
        video=next(x for x in probe['streams'] if x['codec_type']=='video')
        if (video['width'],video['height'])!=(540,960) or abs(float(probe['format']['duration'])-p['duracao'])>.12:raise ValueError('E407-RENDER-FORMAT')
        text=json.loads((out/'text-probe.json').read_text())
        if not text or any(x.get('fits') is not True or x.get('evidenceCollision') for x in text):raise ValueError('E407-TEXT-LAYOUT')
        digest=sha(v);key=E.chave(digest,E.destino_sha(chat));book=E.Livro(E.armazem(ROOT,key),key,digest,E.destino_sha(chat))
        lv=book.registrar_intencao()
        if lv['estado'] in E.FINAIS_ENTREGUES:receipt=lv['recibo']
        else:
            pre={'video_sha256':digest,'sent_sha256':digest,'publicado':False,'file':sid+'.mp4','review_run':int(os.environ['GITHUB_RUN_ID'])}
            tid=book.iniciar_envio(pre)
            try:
                result=T._api('sendVideo',{'chat_id':chat,'caption':'CORINGA EXPLICA | PROVA PRIVADA DE FOCO EXPLICATIVO | '+sid+' | Zoom, seta e destaque na parte citada. Sem voz, nao homologado. Hidreletrica convencional, nao reversivel.' if sid.startswith('hidreletrica') else 'CORINGA EXPLICA | PROVA PRIVADA DE ADAPTACAO REAL | Turbina Tyson | Sem voz, nao homologado.','supports_streaming':'true'},('video',v),retry_ambiguous=False)
                if not isinstance(result,dict) or not result.get('message_id') or not result.get('video'):raise ValueError('E407-SEM-RECIBO')
            except Exception:
                book.ambigua(tid,'TRANSPORTE_SEM_CONFIRMACAO');raise RuntimeError('E407-TELEGRAM-AMBIGUO') from None
            receipt={**pre,'enviado':True,'message_id':result['message_id']};book.confirmar(tid,result['message_id'],receipt)
        results.append({'source':sid,'duration':p['duracao'],'sha256':digest,'text_samples':len(text),'delivery':receipt})
        report['results']=results;write(ROOT/'adaptacao.json',report)
        print('E407 REAL ADAPTATION '+json.dumps(results[-1]),flush=True)
if __name__=='__main__':
    import sys
    if sys.argv[1:]==['prepare']:prepare()
    elif sys.argv[1:]==['finish']:finish()
    else:raise ValueError('E407-MODE')
