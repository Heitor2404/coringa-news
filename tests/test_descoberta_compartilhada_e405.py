from copy import deepcopy
from src.v4.descoberta_compartilhada_e405 import Discovery,seed_for,editorial_diagnostic
from src.v4.formatos.plano_adaptativo_e405 import choose
from src.v4.fontes_catalogos_e405 import marine_pages,NOAA
from src.v4 import acervo_v4 as A

def need(i,query):
    return {'id':i,'sujeito':'whale','mostrar':query,'fatos':['f'+i],
            'necessidade':'registro','evidencia_visual':'movimento',
            'preferencia_midia':'video_preferencial',
            'pesquisa':{'consultas_en':[query],'consultas':[]}}

def raw(i):
    return {'titulo':'Humpback whale swimming diving','descricao':'Humpback whale swimming diving in ocean',
            'url':f'https://upload.wikimedia.org/test{i}.webm',
            'pagina':f'https://commons.wikimedia.org/wiki/File:Test{i}.webm',
            'source_id':i,'credito':'Example (CC BY 4.0)','licenca':'CC BY 4.0',
            'w':1920,'h':1080,'dur':20}

def test_cache_and_pool_reuse_cross_need_without_approval():
    d=Discovery();calls=[]
    def source(q):
        calls.append(q);return [raw(1),raw(2)]
    routes=lambda kind:[('commons_video',source)]
    a=need('a','humpback whale swimming')
    b=need('b','humpback whale diving')
    first=A.pesquisar_cobertura(a,fontes=routes,progressivo=True,max_buscas=1,discovery=d)
    assert len(first['candidatos'])==2 and calls==['humpback whale swimming']
    pool=d.candidates(b)
    assert len(pool)==2 and all(c['publicar'] is False and c['estado']=='CANDIDATO_NAO_INSPECIONADO' for c in pool)
    pool[0]['decisao']={'estado':'PERTINENTE_PRIVADO'}
    assert not any('decisao' in c for c in d.pool.values())
    assert d.candidates(b)==[]
    repeated=A.pesquisar_cobertura({**a,'id':'c'},fontes=routes,progressivo=True,max_buscas=1,discovery=d)
    assert len(calls)==1 and repeated['buscas'][0]['cache_metadados']
    assert d.report()['provider_stats']['commons_video']['hits']==1

def test_full_commons_batch_keeps_metadata_beyond_three(monkeypatch):
    from src import midia
    pages=[{'pageid':i,'title':f'File:IMG_{i}.webm','videoinfo':[{'url':f'https://upload.wikimedia.org/test{i}.webm','descriptionurl':f'https://commons.wikimedia.org/wiki/File:IMG_{i}.webm',
        'width':1920,'height':1080,'duration':20,'mime':'video/webm','size':1000,
        'extmetadata':{'LicenseShortName':{'value':'CC BY 4.0'},'Artist':{'value':'Example'},'ImageDescription':{'value':'Humpback whale swimming'}}}]} for i in range(1,7)]
    monkeypatch.setattr(midia,'_commons',lambda *args,**kwargs:pages)
    assert midia.candidatos_arquivo('humpback whale swimming',estrito=True,preferir_vertical=True)==[]
    assert len(midia.candidatos_arquivo('humpback whale swimming',estrito=True,preferir_vertical=True,discovery_pool=True))==6

def test_source_priority_and_seed_and_scan():
    d=Discovery()
    ns=[need(str(i),'humpback whale '+x) for i,x in enumerate(['swimming','feeding','breaching'])]
    n=ns[0]
    assert seed_for(d,n,ns)=='humpback whale'
    assert seed_for(d,ns[1],ns) is None
    assert d.priority(n,'video','noaa_pagina','humpback whale')<d.priority(n,'video','nasa_video','humpback whale')
    d.record('video','commons_video','whale',[])
    assert d.get('video','commons_video',' Whale ')==[]
    d.record('video','noaa_pagina','bad',[],error=True)
    assert d.get('video','noaa_pagina','bad') is None
    calls=[]
    assert d.scan('sha',lambda:calls.append(1) or {'scan':True})==d.scan('sha',lambda:calls.append(2))
    assert calls==[1] and d.report()['technical_scan_reuses']==1

def test_editorial_diagnostic_does_not_claim_atlas_or_search_lead():
    case={'necessidades':[{'id':'a','fatos':['f1']},{'id':'b','fatos':['f2']}],
          'chapters':[{'needs':['a','b']}]}
    r=editorial_diagnostic(case,[{'necessidade_id':'a','estado':'CANDIDATO_PRIVADO_REVISADO'},{'necessidade_id':'b','estado':'DELEGAR_ATLAS'}])
    assert r['chapters'][0]['facts_without_reviewed_media']==['f2']
    assert r['render_authorized'] is False

def test_adaptive_plan_requires_explicit_optional_and_preserves_speech_facts_and_gate():
    core={'id':'a','fatos':['f1'],'papel_visual':'acao','necessidade':'registro','evidencia_visual':'movimento'}
    optional={'id':'b','fatos':['f1'],'papel_visual':'detalhe','necessidade':'registro','evidencia_visual':'estatica'}
    case={'necessidades':[core,optional],'chapters':[{'needs':['a','b'],'speech':'same speech'}],'editorial_optional_needs':['b']}
    report={'case':case,'triagem':[core,optional],'cobertura':[{'necessidade_id':'a'},{'necessidade_id':'b'}]}
    def bridge(r,c):
        return {'a':{}},{'pronto_para_tts':len(c['necessidades'])==1,'capacidade_s':60}
    _,new,_,gate,audit=choose(report,case,bridge)
    assert audit['applied'] and gate['pronto_para_tts'] and new['chapters'][0]['speech']=='same speech'
    assert new['chapters'][0]['needs']==['a'] and len(case['necessidades'])==2
    for changed in ({**case,'editorial_optional_needs':[]},
                    {**case,'necessidades':[core,{**optional,'fatos':['f2']}]},
                    {**case,'necessidades':[core,{**optional,'evidencia_visual':'movimento'}]}):
        assert not choose(report,changed,bridge)[4]['applied']
    assert not choose(report,case,lambda r,c:({'a':{}},{'pronto_para_tts':len(c['necessidades'])==1,'capacidade_s':59}))[4]['applied']

def test_catalogue_only_returns_official_broll_leads():
    html='<a href="/detail/video/123/b-roll-whale">B-Roll: Humpback whale swimming</a><a href="https://example.com/detail/video/456/a">B-Roll: Humpback whale</a><a href="/detail/video/789/a">Humpback whale narrative</a><a href="?page=2">Next Page</a>'
    leads,next_page=marine_pages(html,NOAA,['humpback whale swimming'])
    assert len(leads)==1 and leads[0]['coverage_credit'] is False and not leads[0]['publish']
    assert next_page==NOAA+'?page=2'


def test_description_can_signal_provider_yield_without_title_match():
    from src.v4.prioridade_fontes_e369 import candidato_promissor
    n=need('a','humpback whale swimming')
    assert candidato_promissor(n,{'titulo':'IMG_1234','descricao':'Humpback whale swimming offshore','tipo':'video'})
    assert not candidato_promissor(n,{'titulo':'IMG_1234','descricao':'whale','tipo':'video'})


def test_nps_individual_receipt_and_quarantine():
    import pytest
    from src.v4.fontes_catalogos_e405 import nps_receipt,NPS,NPS_SEED_ITEMS,acquisition_leads,nps_candidates
    from src.v4.formatos import ponte_cobertura_filme as P
    ident=next(iter(NPS_SEED_ITEMS));page=NPS+'/AssetDetail/'+ident
    url=NPS+'/GetAsset/'+ident+'/proxyhires'
    html=f'<p>Asset ID: {ident}</p><p>PhotoCredit: NPS Video</p><p>Constraints Information: Public domain:Full Granting Rights</p><p>Resource Type: Video</p><a href="{url}">1280x720, 20 sec</a><a href="https://evil.example/GetAsset/{ident}/original">1920x1080</a>'
    class T:
        def __init__(self,h):self.h=h
        def get(self,*a):return self.h.encode()
    r=nps_receipt(page,T(html))
    assert len(r['variantes'])==1 and r['variantes'][0]['url']==url
    c={'fonte':'nps_gallery','pagina':page,'licenca':'Public domain','credito':'NPS Video','recibo_nps':r}
    a={'sha256':'a'*64,'url_adquirida':url,'bytes':1234}
    assert P.licenca_documental(c,a)['rights_status']=='REVIEW_PENDING'
    assert P.licenca_documental({k:v for k,v in c.items() if k!='recibo_nps'},a) is None
    with pytest.raises(ValueError):nps_receipt(page,T(html.replace('Full Granting Rights','Restricted')))
    leads=nps_candidates(['peregrine falcons wildlife'])
    assert len(list(acquisition_leads({'leads':leads})))==1


def test_noaa_download_stays_quarantined_and_fws_shot_log_scoped():
    from src.v4.fontes_catalogos_e405 import marine_receipt,fws_shot_logs,FWS_LOGS
    class T:
        def get(self,*a):return b'<p>B-roll packages are in the public domain</p><a href="https://media.fisheries.noaa.gov/whale.mp4">Download</a>'
    rec=marine_receipt('https://videos.fisheries.noaa.gov/detail/video/123/b-roll-whale',T())
    assert rec['status']=='SLATE_REVIEW_REQUIRED' and not rec['coverage_credit']
    rows=fws_shot_logs('<p><a href="https://fws.rev.vbrick.com/video/1">Birds 1</a></p><ul><li>bald eagle flying</li></ul><p><a href="https://fws.rev.vbrick.com/video/2">Birds 2</a></p><ul><li>mallard duck</li></ul>',FWS_LOGS[0],['bald eagle flying'])
    assert len(rows)==1 and rows[0]['title']=='Birds 1' and not rows[0]['coverage_credit']


def test_fact_first_context_requires_exact_fact_and_same_referent():
    from src.v4.formatos.plano_adaptativo_e405 import factual_context_options
    a={'id':'a','fatos':['f'],'papel_visual':'acao','necessidade':'registro','evidencia_visual':'movimento','sujeito':'river'}
    b={'id':'b','fatos':['f'],'papel_visual':'contexto','necessidade':'registro','evidencia_visual':'contexto','sujeito':'river'}
    case={'editorial_fact_first':True,'fatos':[{'id':'f','descricao':'A river flows.','fonte':'https://example.org/source'}],'necessidades':[a,b],
          'chapters':[{'needs':['a','b'],'speech':'A river flows.','source':'https://example.org/source'}]}
    assert factual_context_options(case,{'a':{'kind':'video'}})==['b']
    assert factual_context_options({**case,'necessidades':[a,{**b,'sujeito':'different location'}]},{'a':{'kind':'video'}})==[]
    assert factual_context_options({**case,'necessidades':[a,{**b,'exigir_evidencia_direta':True}]},{'a':{'kind':'video'}})==[]
    assert factual_context_options({**case,'chapters':[{**case['chapters'][0],'speech':'Different claim.'}]},{'a':{'kind':'video'}})==[]


def test_cache_miss_does_not_exhaust_semantic_search():
    from src.v4.formatos import revisao_documental as R
    n=need('x','humpback whale swimming');st={'lotes_negativos':3,'lotes_vazios':3,'vistos':{('old','id')}}
    R.reabrir_pendentes(st,novo_estagio=True)
    assert not st.get('lotes_negativos') and not st.get('lotes_vazios') and ('old','id') in st['vistos']
    # Several cache-only turns cannot masquerade as rejected visual evidence.
    count=[0]
    def search(n,limit,attempted):
        count[0]+=1
        return {'id':n['id'],'buscas':[{'fonte':'local'}],'candidatos':[{'fonte':'biblioteca_v3','source_id':count[0],'tipo':'video','titulo':'whale','url':str(count[0])}]}
    r=R.cobertura_progressiva(n,search,lambda c,n:{'estado':'ORCAMENTO','motivo':'ANALISE_COMPATIVEL_NAO_DISPONIVEL'},pode_buscar=lambda:count[0]<4,pode_inspecionar=lambda:False,pode_reusar=lambda c:True,max_buscas=8,estado=st,parar_sem_progresso=True)
    assert not st.get('lotes_negativos') and r['diagnostico']['parada']!='REPLANEJAR_SEM_GANHO_DE_COBERTURA'


def test_same_fact_separate_reviewed_actions_not_duplicate():
    from src.v4.formatos import reserva_janelas_e313 as R,ponte_cobertura_filme as P
    a={'review':'r1','request':'show animal surfacing','action':'Animal rises toward the surface','pixels':['a','b','c']}
    b={'review':'r2','request':'show animal diving','action':'Animal descends below the surface','pixels':['d','e','f']}
    x={'id':'a','fatos':['f'],'sha256':'sha','pagina':'page','inicio':0,'fim':3.8,'action_receipt':a}
    y={**x,'id':'b','inicio':4,'fim':7.8,'action_receipt':b}
    assert P.distinct_action_receipts(a,b) and R.compativel(y,{'a':x})
    assert not R.compativel({**y,'inicio':3}, {'a':x})
    assert not R.compativel({**y,'action_receipt':{**b,'pixels':['a','e','f']}},{'a':x})
    assert not R.compativel({**y,'action_receipt':None},{'a':x})
    assert not R.compativel({**y,'action_receipt':{**b,'action':a['action']}},{'a':x})
    assert R.janela_elegivel({'id':'b','fatos':['f'],'mostrar':'show animal diving','evidencia_visual':'movimento'},'sha','page',{'inicio_s':4,'duracao_s':3.8},{'a':x})


def test_latest_recovery_rebinds_to_verified_private_release(monkeypatch,tmp_path):
    from scripts import recuperar_run_e405 as R
    import pytest
    called=[]
    def api(path):
        called.append(path)
        if not path:return {'private':True,'id':1454059520}
        return {'id':R.LATEST_RELEASES['jubartes'],'draft':True,'tag_name':'wrong'}
    monkeypatch.setattr(R.R,'api',api)
    with pytest.raises(ValueError,match='RELEASE-SCOPE'):
        R.recover('jubartes',tmp_path,source_run=R.LATEST_RUN)
    assert called==['','/releases/466731570']
    with pytest.raises(ValueError,match='RECOVERY-RUN'):
        R.recover('jubartes',tmp_path,source_run=1)


def test_low_unique_yield_no_longer_monopolizes_search():
    d=Discovery();n=need('a','humpback whale swimming')
    for i in range(5):
        d.record('video','noaa_pagina',str(i),[raw(1)])
        d.yield_result('noaa_pagina',int(d.add({'fonte':'noaa_pagina','source_id':1})))
    assert d.stats['noaa_pagina']['productive_calls']==1
    assert d.priority(n,'video','figshare','humpback whale swimming')<d.priority(n,'video','noaa_pagina','humpback whale swimming')
    assert d.priority(n,'video','archive_video','humpback whale swimming')<d.priority(n,'video','noaa_pagina','humpback whale swimming')

def test_category_hints_are_generic_and_cannot_inject_search():
    from src.v4.formatos.asset_first_e405 import category_queries
    import pytest
    c={'editorial_asset_first':{'subject_queries':['river delta'],'commons_video_categories':['Videos of River delta']}}
    assert category_queries(c,[{'categories':'Videos of River delta|Videos of River delta in Europe|Videos of unrelated subject'}])==['incategory:"Videos of River delta"','incategory:"Videos of River delta in Europe"']
    c['editorial_asset_first']['commons_video_categories']=['bad" OR filetype:bitmap']
    with pytest.raises(ValueError):category_queries(c,[])


def test_acquisition_report_never_equates_raw_capacity_with_readiness():
    from scripts.qa_aquisicao_isolada_e405 import evaluate
    r={'publish':False,'cobertura':[]};d={'publicar':False,'provider_calls':76}
    e={'publish':False,'verified_capacity_s':80,'applied':False,'missing_core_units':['f1:1']}
    assert evaluate(r,e,d)['status']=='ACQUISITION_NOT_READY'
    e.update(applied=True,missing_core_units=[],after_capacity=60)
    assert evaluate(r,e,d)['status']=='ACQUISITION_READY'
    assert evaluate(r,e,d)['voice_called'] is False


def test_weak_providers_rotate_instead_of_transfer_monopoly():
    d=Discovery();n=need('a','humpback whale swimming')
    for name,calls in [('noaa_pagina',23),('archive_video',24),('figshare',3)]:
        for i in range(calls):
            d.record('video',name,str(i),[])
            d.yield_result(name,0)
    assert d.priority(n,'video','figshare','humpback whale swimming')<d.priority(n,'video','archive_video','humpback whale swimming')
    assert d.priority(n,'video','figshare','humpback whale swimming')<d.priority(n,'video','noaa_pagina','humpback whale swimming')


def test_noaa_audit_does_not_release_download_without_slate():
    from src.v4.fontes_catalogos_e405 import audit_marine_downloads
    class T:
        def get(self,*a):return b'<p>B-roll packages are in the public domain</p><a href="https://media.fisheries.noaa.gov/whale.mp4">Download</a>'
    result=audit_marine_downloads({'leads':[{'source':'noaa_fisheries_broll','title':'Humpback whale behavior','page':'https://videos.fisheries.noaa.gov/detail/video/123/b-roll-whale'}]},['humpback whale'],T())
    assert result[0]['receipt']['status']=='SLATE_REVIEW_REQUIRED' and not result[0]['coverage_credit']


def test_categoria_compartilhada_no_diretor_reaproveita_cache_sem_credito_visual():
    d=Discovery(diretor=True)
    case={'editorial_asset_first':{'subject_queries':['river delta'],'commons_video_categories':['Videos of River delta']}}
    queries=[]
    def search(q):
        queries.append(q)
        return [{'source_id':'clip'}]
    def normalize(item,source,kind):
        return {**item,'fonte':source,'tipo':kind,'titulo':'river delta aerial','publicar':False}
    row=d.discover_category(case,search,normalize)
    assert row['novos']==1 and row['publicar'] is False
    assert d.discover_category(case,search,normalize) is None
    restored=Discovery(diretor=True)
    restored.cache.update(d.cache)
    for c in d.pool.values():restored.add(c)
    assert restored.discover_category(case,search,normalize) is None
    assert queries==['incategory:"Videos of River delta"']
    assert restored.report()['leads_are_evidence'] is False



def test_marine_catalogue_follows_advertised_specialty_gallery():
    from src.v4.fontes_catalogos_e405 import discover_marine,NOAA
    gallery='https://videos.fisheries.noaa.gov/category/videos/b-roll-whales'
    item='https://videos.fisheries.noaa.gov/detail/video/123/b-roll-whale-behavior'
    class T:
        def __init__(self):self.calls=[]
        def get(self,url,hosts,cap):
            self.calls.append(url)
            return ('<a href="'+gallery+'">B-Roll Whales</a>' if url==NOAA else '<a href="'+item+'">B-Roll Whales Behavior</a>').encode()
    t=T();r=discover_marine(['whales behavior'],t)
    assert t.calls==[NOAA,gallery]
    assert any(x['page']==item and not x['coverage_credit'] for x in r['leads'])


def test_e406_rendimento_aprendido_persiste_entre_execucoes():
    """The search state carries the learned yield; a restored session keeps an
    unproductive source deprioritized (not banned) instead of starting blind."""
    from src.v4.descoberta_compartilhada_e405 import Discovery
    a=Discovery(diretor=True)
    a.rendimento.registrar('archive_video','registro',consultas=12,aprovados=0)
    a.rendimento.registrar('commons_video','registro',consultas=3,aprovados=2,segundos_uteis=7.6)
    estado={'rendimento':a.rendimento.resumo()}
    b=Discovery(diretor=True)
    for fonte,nats in estado['rendimento'].items():
        for nat,m in nats.items():b.rendimento.registrar(fonte,nat,**{k:v for k,v in m.items() if k in b.rendimento.CAMPOS})
    class P:
        def __init__(s,n):s.nome=n;s.especialidades=()
    assert b.rendimento.prioridade(P('commons_video'),'registro',20)>b.rendimento.prioridade(P('archive_video'),'registro',20)
    assert b.rendimento.prioridade(P('figshare'),'registro',20)[1]==1.0   # unexplored source keeps exploration
