"""Rehydrate an assisted review from exact original pixels and run canonical E254.
No provider vision, TTS, origin downloads, new render or publication."""
import base64,copy,hashlib,json,io,tempfile
from PIL import Image
from pathlib import Path
from scripts import qa_clean_compositor_e4022 as Q
from scripts.qa_e4024_mixed import acquire
from scripts.qa_documentario_geografia_e219 import frame,probe
from src.v4.formatos import diretor_visual_e202 as D, direcao_eventos as DE, revisao_documental as R, amostragem_documental as AD, ponte_cobertura_filme as P

def check(ok,reason):
    if not ok:raise ValueError(reason)

def rebind_split_fact(pk,frames,midia,need,config,receipt,facts):
    """A narrower factual obligation from the same source may reuse observed
    pixels, but never an old review identifier or an unrelated source."""
    prev=config.get('previous_fact_id')
    if not prev:return pk
    current=need['fatos'][0]
    check(pk['fato_id']==prev and config['fact_id']==current and prev!=current,'E403-FACT-SPLIT')
    check(facts[prev]['fonte']==facts[current]['fonte']==receipt['page']==config['scope_split_source'],'E403-FACT-SPLIT-SOURCE')
    check(facts[prev]['descricao']!=facts[current]['descricao'],'E403-FACT-SPLIT-DISTINCT')
    new=DE.pacote_observacao(midia,pk['inicio_s'],pk['duracao_s'],frames,fato_id=current,
        necessidade=need['mostrar'],fracoes=tuple(a['at']/pk['duracao_s'] for a in pk['amostras']))
    check(new['amostras']==pk['amostras'] and new['revisao_id']!=pk['revisao_id'],'E403-FACT-SPLIT-PIXELS')
    return new

def bind_review(need,config,review,receipt,src,*,facts=None):
    check(config['publish'] is False and review['publish'] is False and receipt['publish'] is False,'E403-PRIVATE')
    pk=copy.deepcopy(review['packet']);h=config['sha256']
    check(pk['revisao_id']==config['review_id'] and pk['sha256_origem']==review['acquisition_sha256']==receipt['sha256']==h,'E403-REVIEW-SHA')
    check(review['need_id']==config['need_id']==need['id'] and pk['necessidade']==need['mostrar'] and pk['fato_id']==config.get('previous_fact_id',need['fatos'][0]),'E403-REVIEW-SCOPE')
    check(pk['inicio_s']==config['source_in_seconds'] and pk['duracao_s']==config['duration_s'],'E403-REVIEW-TIME')
    check(review['page']==receipt['page'] and review['credit']==receipt['credit'] and receipt['decode'] is True and not receipt['errors'],'E403-RECEIPT')
    check(src.stat().st_size==receipt['bytes'] and P.sha(src)==h,'E403-ORIGINAL')
    w,z,d=probe(src)
    check([w,z]==receipt['dimensions'] and abs(d-receipt['duration_s'])<.1,'E403-DIMENSIONS')
    scan=review['temporal_scan']
    check(AD.continuidade_janela(scan,pk['inicio_s'],pk['duracao_s'])['estado']=='SEM_CORTE_DETECTADO','E403-CONTINUITY')
    midia={'expected_sha256':h,'duration_s':d,'width':w,'height':z}
    frames=[frame(src,a['fonte_s'],width=a['px'][0]) for a in pk['amostras']]
    base={k:pk[k] for k in ('sha256_origem','inicio_s','duracao_s','fato_id','necessidade','amostras')}
    check(hashlib.sha256(json.dumps(base,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()==pk['revisao_id'],'E403-REVIEW-ID')
    original_review_id=pk['revisao_id']
    pk=rebind_split_fact(pk,frames,midia,need,config,receipt,facts or {})
    # Existing parser validates exact pixels and attaches indices. Injected local
    # response is an actual assisted observation, not a provider vision call.
    q=DE.revisar_janela_visao(pk,frames,lambda prompt,images:copy.deepcopy(config['response']),permitir_chamada=True,evidencia_visual=need['evidencia_visual'],exigir_evidencia_direta=True)
    q.update(sha256_origem=h,necessidade_id=need['id'],provedor='inspecao_assistida_folha',chamadas_logicas=0)
    if pk['revisao_id']!=original_review_id:q['reviewed_packet_before_fact_split']=original_review_id
    pk['revisao_assistida']=q
    a={k:receipt[k] for k in ('sha256','bytes','width','height','duration_s','url_adquirida')}
    candidate={'fonte':'usgs_pagina','source_id':receipt['page'],'url':receipt['page'],'pagina':receipt['page'],'tipo':'video',
        'credito':receipt['credit'],'licenca':'Public domain','recibo_usgs':receipt['receipt'],'aquisicao':a,'local_source':str(src),
        'exploracao_temporal':{'varredura_local':scan}}
    decision=R.decidir(need,candidate,q,tipo='video')
    check(decision['estado']=='PERTINENTE_PRIVADO','E403-SEMANTIC '+str(decision))
    selection=DE.candidato_revisado(pk,midia,fato_id=need['fatos'][0])
    check(selection['estado']=='CANDIDATO_PERTINENTE' and selection.get('video_framing') is None,'E403-WINDOW')
    # No ROI crop authorization from contact-sheet inspection. Preserve the
    # full image by default; no claim of verified vertical reframing.
    candidate.update(decisao=decision,selecao_janela=selection,janelas=[{'pacote':pk,'decisao':decision}])
    return candidate

def git_blob(raw):
    return hashlib.sha1(('blob '+str(len(raw))).encode()+bytes(1)+raw).hexdigest()

def reproduce_photo_contact(preview):
    # Acquisition first saves a 1280px quality-90 JPEG. The private mirror
    # then decodes, resizes to 1080x1800 and recompresses via its real helper.
    # Comparing the first JPEG to the mirrored blob was incorrect.
    from scripts.espelhar_revisao_cofre import image_bytes
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)/'contact.jpg'
        preview.save(p,format='JPEG',quality=90)
        return image_bytes(p)

def read_photo_contact(config):
    folder=config['asset_folder']
    check(folder.startswith('e403-media-') and '/' not in folder and '..' not in folder,'E403-PHOTO-FOLDER')
    data=json.loads(Q.gh('api',f'repos/{Q.COFRE}/contents/revisoes/{folder}/contact.jpg?ref=revisao-privada'))
    check(data['encoding']=='base64' and 0<data['size']<=850_000 and data['sha']==config['contact_blob'],'E403-PHOTO-CONTACT-REF')
    raw=base64.b64decode(data['content'])
    check(len(raw)==data['size'] and git_blob(raw)==config['contact_blob'],'E403-PHOTO-CONTACT-BLOB')
    index=Q.read(folder,'index.json')
    rows=[r for r in index['arquivos'] if r['arquivo']=='contact.jpg']
    check(index['publicar'] is False and index['id']==folder and len(rows)==1 and rows[0]['sha256']==hashlib.sha256(raw).hexdigest(),'E403-PHOTO-CONTACT-MANIFEST')
    return raw

def bind_photo(need,config,receipt,src):
    check(config.get('publish') is False and receipt.get('publish') is False,'E403-PHOTO-PRIVATE')
    h=config['sha256']
    check(need['id']==config['need_id']==receipt['need_id'] and need['mostrar']==config['mostrar'] and need['fatos']==config['fatos'] and need['evidencia_visual']=='estatica','E403-PHOTO-SCOPE')
    check(receipt['sha256']==h and receipt['decode'] is True and not receipt['errors'] and receipt['media_type']=='photo','E403-PHOTO-RECEIPT')
    check(src.stat().st_size==receipt['bytes'] and P.sha(src)==h,'E403-PHOTO-ORIGINAL')
    with Image.open(src) as im:
        im.load()
        check(list(im.size)==receipt['dimensions'],'E403-PHOTO-DIMENSIONS')
        preview=im.copy().convert('RGB');preview.thumbnail((1280,1280))
        raw=read_photo_contact(config)
        check(reproduce_photo_contact(preview)==raw,'E403-PHOTO-CONTACT-REPLAY')
        # Canonical review binds the original thumbnail; the exact inspected
        # mirrored JPEG is separately authenticated. No crop or motion claim.
        q=R.revisar_foto({'expected_sha256':h},preview,need,lambda prompt,images:copy.deepcopy(config['response']))
    q.update(provedor='inspecao_assistida_foto',chamadas_logicas=0,contact_blob=config['contact_blob'])
    a={k:receipt[k] for k in ('sha256','bytes','width','height','duration_s','url_adquirida')}
    candidate={'fonte':'usgs_pagina','source_id':receipt['page'],'url':receipt['page'],'pagina':receipt['page'],'tipo':'foto',
        'credito':receipt['credit'],'licenca':'Public domain','recibo_usgs':receipt['receipt'],'aquisicao':a,'local_source':str(src),'revisao':q}
    decision=R.decidir(need,candidate,q,tipo='foto')
    check(decision['estado']=='PERTINENTE_PRIVADO','E403-PHOTO-SEMANTIC '+str(decision))
    candidate['decisao']=decision
    return candidate

def main():
    import sys
    config=json.loads(Path(sys.argv[1]).read_text())
    case=next(c for c in json.loads(Path('benchmarks/e403/documentarios.json').read_text())['cases'] if c['id']==config['case_id'])
    tri=D.triagem_documental(case['necessidades'],case['fatos'],progressivo=True)
    for n in tri:n.update(exigir_evidencia_direta=True,exigir_legibilidade=True)
    need=next(n for n in tri if n['id']==config['need_id'])
    check(Q.gh('api','repos/'+Q.COFRE,'--jq','.private and (.id == 1454059520)')=='true','E403-COFRE')
    receipt=Q.read(config['asset_folder'],'acquisition.json')
    review=Q.read(config['review_folder'],config['packet_name'])
    src=acquire(config['asset_folder'],'original.mp4',config['sha256'],Path('stage_documental/e403-reviewed')/config['need_id'])
    facts={f['id']:f for f in case['fatos']}
    candidate=bind_review(need,config,review,receipt,src,facts=facts)
    candidates={need['id']:candidate}
    originals={config['sha256']:src}
    for video in config.get('videos',[]):
        n=next(n for n in tri if n['id']==video['need_id'])
        check(n['id'] not in candidates,'E403-DUPLICATE-NEED')
        receipt=Q.read(video['asset_folder'],'acquisition.json')
        review=Q.read(video['review_folder'],video['packet_name'])
        h=video['sha256']
        if h not in originals:
            originals[h]=acquire(video['asset_folder'],'original.mp4',h,Path('stage_documental/e403-reviewed')/n['id'])
        candidates[n['id']]=bind_review(n,video,review,receipt,originals[h],facts=facts)
    for photo in config.get('photos',[]):
        n=next(n for n in tri if n['id']==photo['need_id'])
        check(n['id'] not in candidates,'E403-DUPLICATE-NEED')
        receipt=Q.read(photo['asset_folder'],'acquisition.json')
        check(receipt['filename'] in ('original.jpg','original.png','original.webp'),'E403-PHOTO-FILENAME')
        src=acquire(photo['asset_folder'],receipt['filename'],photo['sha256'],Path('stage_documental/e403-reviewed')/n['id'])
        candidates[n['id']]=bind_photo(n,photo,receipt,src)
    rows=[]
    for n in tri:
        if n['id'] in candidates:
            candidate=candidates[n['id']]
            rows.append({'necessidade_id':n['id'],'estado':'CANDIDATO_PRIVADO_REVISADO','selecionado':[candidate['fonte'],candidate['source_id']],'rodadas':[{'pesquisa':{'candidatos':[candidate]}}]})
        else:rows.append({'necessidade_id':n['id'],'estado':'DELEGAR_ATLAS' if n['necessidade']=='territorio' else 'LACUNA_PENDENTE'})
    report={'publish':False,'case':case,'triagem':tri,'cobertura':rows}
    root=Path('qa_archive_review');root.mkdir(exist_ok=True)
    (root/'revisao.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
    atlas={}
    if len(sys.argv)>2:
        deliveries=json.loads(Path(sys.argv[2]).read_text())
        atlas=deliveries['atlas']
        check(not set(atlas)&set(candidates),'E403-ROUTES-CONFLICT')
        (root/'entregas_verificadas.json').write_text(json.dumps({'atlas':atlas},ensure_ascii=False,indent=2))
    chosen,gate=P.preparar_cobertura(report,case,atlas=atlas)
    (root/'coverage.json').write_text(json.dumps(gate,ensure_ascii=False,indent=2))
    expected=config['duration_s']+sum(v['duration_s'] for v in config.get('videos',[]))+3.8*len(config.get('photos',[]))+sum(json.loads(Path(m['atlas_proof']).read_text())['duracao_s'] for m in atlas.values())
    check(set(chosen)==set(candidates)|set(atlas) and abs(gate['capacidade_s']-expected)<.001 and not gate['pronto_para_tts'],'E403-COVERAGE '+str(gate['lacunas']))
    check(chosen[need['id']]['kind']=='video','E403-ROUTE')
    print('E403 AUTHENTICATED MULTIMEDIA COVERAGE',gate['capacidade_s'],flush=True)
if __name__=='__main__':main()
