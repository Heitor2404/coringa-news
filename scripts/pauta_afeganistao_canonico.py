"""Actual canonical reconnection for the Afghanistan episode.
Restores assets, renders its native map, and runs the existing editorial gates.
Unresolved evidence/rights stays blocked. No new compositor or TTS."""
import json,hashlib,shutil,subprocess,base64,math,os
from pathlib import Path
from io import BytesIO
from PIL import Image,ImageDraw
from scripts import qa_documentario_geografia_e219 as G
from scripts import qa_clean_compositor_e4022 as Q
from scripts.qa_e4024_mixed import acquire
from src.v4.formatos import gate_filme_completo as Gate,filme_editorial as F,ponte_biblioteca as B,qa_area_segura,ponte_mapa_atlas as M
ROOT=Path('stage_documental/afeganistao_canonico')
PUBLIC=Q.PUBLIC
NEWS='https://www.afintl.com/en/202611306917'
EDU='https://www.unicef.org/afghanistan/press-releases/more-half-primary-school-age-children-afghanistan-outside-formal-education-unesco'
UN='https://brasil.unwomen.org/pt-br/stories/noticia/2026/11/briefing-de-imprensa-afeganistao'
def write(name,data):(ROOT/name).write_text(json.dumps(data,ensure_ascii=False,indent=2))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    ROOT.mkdir(parents=True,exist_ok=True)
    assert Q.gh('api','repos/'+Q.COFRE,'--jq','.private and (.id == 1454059520)')=='true'
    vf='afeganistao-voice-46524006276-1';v=Q.read(vf,'voice.json')
    wav=acquire(vf,'voz.wav',v['audio_sha256'],ROOT/'voice')
    assert sha(Path('docs/pautas/2026-11-30-afeganistao-voz.json'))==v['script_sha256']
    # Preserve actual reported speech times and existing voice, no regenerated audio.
    dur=math.ceil(v['duration_s']*30)/30
    recovered={}
    for key,folder,digest in [
      ('kabul','afeganistao-voa-escola-46531297764-1','d509d9fa166b16ffc67483e655e6aec03e91891f69179ebb0e6c5ba80f0b8e9a'),
      ('herat','afeganistao-voa-trabalho-46531297764-1','6cf801ba86d9793ffd058d3b743b4194f4e7fcb55ca8468757a7b247a25a1b72'),
      ('hospital','afeganistao-hospital-46527907027-1','e5c5e1a4e0b62c3bf8e3cc77377b06c50a9ae0ec340ad04781d26fb7803584c3'),
      ('school','afeganistao-farah-46524006276-1','9e8bef7242c0d777bb091a2acd0cab1ce0a3a9158c321615016171acba83924d')]:
        a=Q.read(folder,'acquisition.json');assert a['sha256']==digest and a['decode'] and not a['errors']
        p=acquire(folder,a['file'],digest,ROOT/'sources'/key);assert p.stat().st_size==a['bytes']
        recovered[key]={**a,'local_source':str(p),'status':'CANDIDATE_NOT_CATALOG_APPROVED'}
    write('recovered.json',recovered)
    # Restore native ATLAS from the same source and bridge used by E219/E390.
    # Map locates Balkh, not the hospital in the allegation. No fallback.
    G.MAP=Path('stage_atlas/afeganistao_canonico');G.PUBLIC=PUBLIC
    start=round(v['tempos'][1][0]*30)/30;end=round(v['tempos'][1][1]*30)/30
    ch={'title':'Norte do Afeganistão','atlas':{'roi':[62,32,72,39.5],'label':'Balkh','lonlat':[67.1,36.7],'raster':'bmng_asia_continente'}}
    map_record={'status':'PENDING','start':start,'end':end}
    try:
        if os.environ.get('AFEGANISTAO_FULL_REQUEST')=='1':
            folder='afeganistao-canonico-46535166865-1'
            receipt=Q.read(folder,'map.json')
            assert receipt['status']=='AUTHENTICATED'
            digest='67dfdbae086506ab94a731d567d24b732aee2d47438adb6b34ffe896b5d2330b'
            assert receipt['sha256']==digest
            mp=acquire(folder,'mapa.mp4',digest,G.MAP)
            subprocess.run(['gh','release','download','review-'+folder,'--repo',Q.COFRE,'--pattern','comprovante_atlas.json','--dir',str(G.MAP)],check=True)
            pr=G.MAP/'comprovante_atlas.json'
        else:
            p=G.mapplan(ch,end-start)
            violations=[x for x in G.A.validar(p) if x['gravidade']=='erro']
            write('map-preflight.json',{'roi':ch['atlas']['roi'],'errors':violations,'camera':G.A.camera_em(p['palco'],end-start-.05)})
            if violations:raise ValueError('ATLAS original: '+json.dumps(violations,ensure_ascii=False))
            mp,pr=G.mapclip(ch,end-start,plano_resolvido=p,documentary_layout=True)
        problems=M.validar_comprovante({'local_source':str(mp),'atlas_proof':str(pr),'expected_sha256':sha(mp)})
        if problems:raise ValueError('ATLAS comprovante: '+'; '.join(problems))
        map_record.update(status='AUTHENTICATED',clipe=str(mp),prova=str(pr),sha256=sha(mp))
        for i,t in enumerate([.5,(end-start)*.5,end-start-.2]):
            b=subprocess.check_output(['ffmpeg','-v','error','-ss',str(t),'-i',str(mp),'-frames:v','1','-f','image2pipe','-vcodec','png','-'])
            im=Image.open(BytesIO(b)).convert('RGB');im.thumbnail((360,640));im.save(ROOT/f'atlas-{i}.jpg',quality=90)
            write(f'atlas-{i}-envelope.json',{'mime':'image/jpeg','base64':base64.b64encode((ROOT/f'atlas-{i}.jpg').read_bytes()).decode()})
    except Exception as e:
        map_record.update(status='BLOCKED_NO_FALLBACK',error=type(e).__name__+': '+str(e)[:1200])
    write('map.json',map_record)
    print('ATLAS',json.dumps(map_record,ensure_ascii=False),flush=True)
    # The actual speech, not the old slide plan, specifies the evidence obligations.
    # Pending slots are deliberately unresolved rather than relabeled as proven.
    rows=[
      ('opening',0,6.49,'MOSTRAR','Relatos sobre nomes em registros médicos em Balkh; prova jornalística atribuída, sem prontuário inventado','video',None,NEWS,'Falta registro pertinente; não usar stock como prova'),
      ('location',6.49,12.93,'LOCALIZAR','Localizar Balkh no norte do Afeganistão','atlas_map',None,NEWS,'Mapa original obrigatório'),
      ('term',12.93,16.47,'MOSTRAR','Explicar o significado da expressão Bibi no contexto relatado','video',None,NEWS,'Manter mídia pertinente em vez de cartão'),
      ('reports',16.47,20.89384615384615,'MOSTRAR','Relatos de substituição em receitas e anotações médicas','video',None,NEWS,'Registro de saúde relacionado ainda ausente'),
      ('uncertainty',20.89384615384615,27.113076923076918,'CONECTAR','Distinguir orientação verbal alegada e iniciativa de profissionais, sem afirmar origem comprovada','mechanism',None,NEWS,'Relação explicativa não demonstrada'),
      ('denial',27.113076923076918,30.19307692307692,'MOSTRAR','Negativa oficial da determinação, explicitamente atribuída','video',None,NEWS,'Não usar entrevista histórica como negativa atual'),
      ('risk',30.19307692307692,36.59,'DEMONSTRAR','Demonstrar risco hipotético de confundir duas identidades, sem inventar caso real','mechanism',None,NEWS,'Capacidade visual adequada ainda não comprovada'),
      ('context',36.59,39.97682352941177,'MOSTRAR','Restrições mais amplas, contexto de trabalho feminino em Herat 2023','video','herat',UN,'Candidato VOA; janela e direitos ainda pendentes'),
      ('education',39.97682352941177,50.03,'CONECTAR','Contexto educação 2021 e magnitude de mais de 2,6 milhões, gráfico nativo ancorado na fala','video','kabul',EDU,'Janela sem rosto e atribuição precisam conferência; gráfico pós-voz, não substituir prova'),
      ('health',50.03,57.35451127819549,'MOSTRAR','Restrições à formação profissional e ao atendimento de mulheres','video',None,UN,'Falta filmagem de saúde/treinamento pertinente'),
      ('payoff',57.35451127819549,dur,'REVELAR','Consequência verificável para identidade e acesso a saúde, sem alegar erro médico observado','video',None,NEWS,'Falta desfecho audiovisual, não slogan')
    ]
    contract={'versao':1,'id':'afeganistao-bibi-canonico','formato':'filme_editorial','tipo':'PRE_PRODUCAO_PRIVADA','titulo':'Por que mulheres afegãs estão sendo chamadas de Bibi?','duracao_planejada_s':dur,'base_narracao':{'motor':'gemini','voz':'Charon','fallback':'bloquear','arquivo_wav':str(wav),'sha256_wav':sha(wav),'texto_sha256':v['script_sha256']},'rubrica_editorial':{'mapa_evidencia_real_obrigatorio':True,'max_fracao_fotos_estaticas':.4,'min_videos_reais_independentes':2},'politica':{'publicar':False,'telegram':'NAO_ENVIAR_SE_BLOQUEADO'},'cenas':[]}
    catalog=B.catalogo()
    plan={'formato':'filme_editorial','tipo':'DOCUMENTARIO_PRIVADO','publicar':False,'titulo':contract['titulo'],'duracao':dur,'safe_area_profile':qa_area_segura.PERFIL,'narrador':{'motor':'gemini','voz':'Charon','fallback':'bloquear','sha256_voz':sha(wav),'aprovacao_humana':False},'contrato_integral':contract,'media':{},'shots':[]}
    headlines={'opening':'Relatos sobre nomes em registros médicos','location':'Balkh, norte do Afeganistão','term':'O significado de Bibi','reports':'Relatos sobre receitas e registros médicos','uncertainty':'Origem da orientação não confirmada','denial':'Talibã nega determinação','risk':'Risco hipotético de confusão de identidade','context':'Restrições ao trabalho feminino','education':'Mais de 2,6 milhões de meninas sem ensino secundário','health':'Restrições à formação médica','payoff':'Identidade e acesso à saúde'}
    for cid,a,b,action,promise,typ,key,url,why in rows:
        m={'tipo':typ,'identidade':'explicativa' if typ in ('mechanism','atlas_map') else 'representativa','fonte_factual':url}
        if typ=='atlas_map':
            m.update({k:map_record.get(k) for k in ('clipe','prova','sha256')})
        elif key:
            m['asset_id']='candidato:afeganistao:'+key
        contract['cenas'].append({'id':cid,'inicio':a,'fim':b,'acao':action,'promessa':promise,'midia':m,'estado':'ATLAS_AUTHENTICATED' if typ=='atlas_map' and map_record['status']=='AUTHENTICATED' else 'PENDENTE_REVISAO','lacuna':why})
        typ_en={'video':'video','atlas_map':'atlas_map','mechanism':'mechanism'}[typ]
        shot={'id':cid,'start':a,'end':b,'type':typ_en,'headline':headlines[cid],'lead':headlines[cid],'subject':promise,'evidence':'explainer' if typ_en in ('atlas_map','mechanism') else 'representative','cues':[]}
        if typ=='atlas_map' and map_record['status']=='AUTHENTICATED':
            plan['media']['atlas']={'local_source':map_record['clipe'],'atlas_proof':map_record['prova'],'expected_sha256':map_record['sha256'],'media_type':'video','license':'Natural Earth PD','page':'https://www.naturalearthdata.com/','credit':'NASA Blue Marble / Natural Earth'}
            shot.update(asset='atlas',cues=[{'at':.5,'label':'Balkh'}])
        elif key:
            shot['asset']=key
            z=recovered[key]
            plan['media'][key]={'local_source':z['local_source'],'expected_sha256':z['sha256'],'catalog_asset_id':m['asset_id'],'media_type':'video','license':'REVIEW_PENDING','rights_status':'REVIEW_PENDING','page':z['page'],'credit':z['credit']}
        plan['shots'].append(shot)
    write('contract.json',contract);write('plan.json',plan)
    gate=Gate.avaliar(contract,catalog);write('gate-integral.json',gate)
    check=F.avaliar(plan);write('gate-film.json',check)
    # Do not certify readiness on the basis of a passing map or recovered sources.
    write('status.json',{'publish':False,'map':map_record['status'],'integral_ready':gate['pronto_para_render'],'film_ready':check['pronto'],'blocked':not(gate['pronto_para_render'] and check['pronto']),'render_started':False,'delivery':False,'existing_routes':['E219/ATLAS','gate_filme_completo','F.avaliar','ponte_biblioteca'],'missing_evidence':[{'scene':x[0],'reason':x[-1]} for x in rows if x[0]!='location']})
    if map_record['status']!='AUTHENTICATED':raise SystemExit('ATLAS_BLOCKED_NO_FALLBACK')
    if os.environ.get('AFEGANISTAO_FULL_REQUEST')=='1':
        # Full request, not another map-only proof. Both unchanged production
        # gates must pass before preparing the actual master timeline.
        if not (gate['pronto_para_render'] and check['pronto']):
            raise SystemExit('FILME_COMPLETO_BLOQUEADO: '+str(gate['cenas_com_bloqueios_locais'])+' cenas; consultar relatórios')
        from src.v4.formatos import diretor_visual_e202 as D
        out=Path('qa_e4022');out.mkdir(exist_ok=True)
        result=F.preparar(plan,out,PUBLIC)
        props=json.loads(Path(result['props']).read_text())
        caps=[]
        for group in v['captions']:
            g={**group,'words':[dict(w) for w in group['words']]}
            if caps and g['start']<caps[-1]['end']:caps[-1]['end']=g['start']
            if not any(w.get('hl') for w in g['words']):max(g['words'],key=lambda w:len(w['w']))['hl']=True
            caps.append(g)
        voice='e202/'+sha(wav)+'.wav';(PUBLIC/'e202').mkdir(exist_ok=True);shutil.copyfile(wav,PUBLIC/voice)
        props=D.anexar_audio_documental(props,voice,caps,PUBLIC,'PALAVRAS_MEDIDAS')
        props['documentary_text_probe']=True
        (out/'props.json').write_text(json.dumps(props,ensure_ascii=False,indent=2))
        write('status.json',{'publish':False,'blocked':False,'render_started':False,'ready_for_full_render':True,'delivery':False,'duration':dur})
if __name__=='__main__':main()
