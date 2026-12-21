import json,copy
from pathlib import Path
import pytest
from scripts.entregas_integral_e405 import review_scope,prepare
from scripts import formatos_raster as R

def fixture():
    case=next(c for c in json.loads(Path('benchmarks/e405/validacao_integral_nova.json').read_text())['cases'] if c['id']=='estuario')
    from src.v4.formatos.diretor_visual_e202 import triagem_documental
    tri=triagem_documental(case['necessidades'],case['fatos'],progressivo=True)
    report={'publish':False,'case':case,'triagem':tri,'cobertura':[{'necessidade_id':n['id'],'estado':'DELEGAR_ATLAS' if n['necessidade']=='territorio' else 'LACUNA_PENDENTE'} for n in tri]}
    return case,report

def test_scoped_map_intake_and_unmatched_animations(tmp_path):
    case,report=fixture();calls=[]
    def map_producer(n,m,root,op):calls.append(n['id']);return {'fixture':True}
    def no_fetch(*a):pytest.fail('unreviewed animation must not download')
    deliveries,audit=prepare(report,{'publish':False,'case_id':'estuario','authorization':{'mode':'private_validation'}},tmp_path,map_producer=map_producer,fetch=no_fetch)
    assert calls==['n1_2','n4_1','n6_3']
    assert set(deliveries['atlas'])==set(calls)
    assert deliveries['complementos_revisados']==[] and not audit['render_authorized']
    assert all(x['status']=='SEM_ACAO_REGISTRADA' for x in audit['restauracao_complementos'])

def test_wrong_objective_or_fact_refused():
    case,report=fixture();m=case['atlas_reviews'][0];n=next(n for n in report['triagem'] if n['id']==m['need_id'])
    review_scope(n,m,case['id'])
    for patch in ({'fatos':['wrong']},{'publish':True},{'case_id':'wrong'},{'objective':'relevo'}):
        with pytest.raises(ValueError):review_scope(n,{**m,**patch},case['id'])
    with pytest.raises(ValueError):review_scope({**n,'solicitacao_atlas':{'objetivo':'relevo'}},m,case['id'])

def test_scoped_raster_cannot_fall_back_to_unmetered(monkeypatch):
    from PIL import Image
    import io
    raw=io.BytesIO();Image.new('RGB',(256,256)).save(raw,format='PNG')
    class Transport:
        def __init__(self):self.calls=[]
        def get(self,url,hosts,lim):self.calls.append((url,hosts,lim));return raw.getvalue()
    t=Transport()
    monkeypatch.setattr(R.requests,'get',lambda *a,**k:pytest.fail('unmetered GET'))
    with R.transporte_documental(t):
        assert R.baixar('https://tiles.maps.eox.at/test.jpg').size==(256,256)
        assert len(t.calls)==1 and 'tiles.maps.eox.at' in t.calls[0][1]
    assert R._documentary_transport.get() is None

def test_relief_requires_comparable_sourced_levels_and_actual_dem():
    from src.v4.formatos import relevo_documental as RD
    case=next(c for c in json.loads(Path('benchmarks/e405/validacao_integral_nova.json').read_text())['cases'] if c['id']=='hidro_reversivel')
    from src.v4.formatos.diretor_visual_e202 import triagem_documental
    n=next(x for x in triagem_documental(case['necessidades'],case['fatos'],progressivo=True) if x['id']=='n1_2')
    m=case['atlas_reviews'][0];review_scope(n,m,case['id'])
    p={'duracao':5.5}
    data=RD.bind(p,m['elevation_review'],m['atlas']['roi'])
    assert data['difference_m']==366.674 and len(p['rotulos'])==2
    assert all('máx.' in x['nome'] for x in p['rotulos'])
    assert p['rotulos'][0]['t0']<p['rotulos'][1]['t0']
    proof={'relief_comparison':{**data,'need_id':n['id'],'facts':n['fatos'],'show':n['mostrar']},'mapeamento':{'rasters_ativos':[{'dataset':RD.DATASET}]}}
    RD.check(proof,n)
    with pytest.raises(ValueError):RD.check({**proof,'mapeamento':{'rasters_ativos':[{'dataset':'s2_2016'}]}},n)
    with pytest.raises(ValueError):RD.check({**proof,'relief_comparison':{**proof['relief_comparison'],'difference_m':999}},n)
    with pytest.raises(ValueError):RD.validate({**m['elevation_review'],'datum':''},m['atlas']['roi'])
    with pytest.raises(ValueError):RD.validate(m['elevation_review'],[-5,38,-4,39])

def test_relief_raster_uses_dem_native_pixels(tmp_path,monkeypatch):
    from PIL import Image
    from src.v4.formatos import relevo_documental as RD
    bbox=[-79.84,38.19,-79.8,38.24]
    def mosaic(modelo,b,z,modo):
        assert modelo==R.DEM
        x0,y0=R.tile_xy(b[0],b[3],z);x1,y1=R.tile_xy(b[2],b[1],z)
        im=Image.new('RGB',(256*(int(x1)-int(x0)+1),256*(int(y1)-int(y0)+1)),(130,0,0))
        im.paste((131,0,0),(0,0,im.width//2,im.height))
        w,n=R.tile_lonlat(int(x0),int(y0),z);e,s=R.tile_lonlat(int(x1)+1,int(y1)+1,z)
        return im,[[w,n],[e,n],[e,s],[w,s]]
    monkeypatch.setattr(R,'mosaico',mosaic)
    m=R.registrar_base_regional('relief_fixture',bbox,11,RD.DATASET,saida=tmp_path)
    assert m['tipo']=='fisico' and m['dem_range_m']==[512,768] and len(m['dem_pixels_sha256'])==64
    assert m['dataset']==RD.DATASET
    with pytest.raises(ValueError,match='GEO-DEM-REGIAO'):R.registrar_base_regional('wrong',[-5,38,-4,39],11,RD.DATASET,saida=tmp_path)


def test_animation_leads_are_scoped_and_never_literal_or_coverage():
    from scripts.entregas_integral_e405 import animation_leads
    n={'id':'n1','necessidade':'lacuna_explicativa','sujeito':'pulmao',
       'mostrar':'troca gasosa','fatos':['f1'],'pesquisa':{'consultas_en':['gas exchange','alveolar diffusion']}}
    report={'triagem':[n,{**n,'id':'n2'},{**n,'id':'n3'},{**n,'id':'n4','necessidade':'registro'}],
        'cobertura':[{'necessidade_id':i,'estado':s} for i,s in
            [('n1','LACUNA_PENDENTE'),('n2','LACUNA_PENDENTE'),('n3','CANDIDATO_PRIVADO_REVISADO'),('n4','LACUNA_PENDENTE')]]}
    c={'titulo':'Gas exchange animation','descricao':'Animation of diffusion',
       'source_id':21,'source_title':'File:Gas exchange animation.webm',
       'pagina':'https://commons.wikimedia.org/wiki/File:Gas_exchange_animation.webm',
       'url':'https://upload.wikimedia.org/test.webm','url_master':'https://upload.wikimedia.org/test.webm',
       'credito':'Example author (CC BY 4.0), Wikimedia Commons','licenca':'CC BY 4.0',
       'w':1080,'h':1920,'dur':10}
    calls=[]
    def search(q):
        calls.append(q)
        return [c,{**c,'source_id':22,'licenca':'CC BY-NC 4.0','credito':'Author (CC BY-NC 4.0)'},
            {**c,'source_id':23,'url':'https://example.org/file.webm'},
            {**c,'source_id':24,'credito':'autor desconhecido (CC BY 4.0)'},
            {**c,'source_id':25,'restricoes':'permission required'},
            {**c,'source_id':26,'titulo':'Gas exchange footage','descricao':'observed footage','source_title':'File:Footage.webm'}]
    audit=animation_leads(report,{'n2':{'existing':True}},search)
    assert calls==['gas exchange animation','gas exchange simulation',
                   'alveolar diffusion animation','alveolar diffusion simulation']
    assert audit[0]['consultas']==calls
    assert len(audit)==1 and audit[0]['id']=='n1'
    assert audit[0]['status']=='REVISAR_ANIMACAO_EXISTENTE'
    assert [x['source_id'] for x in audit[0]['candidatos']]==[21]
    assert audit[0]['candidatos'][0]['natureza_preliminar']=='REPRESENTACAO_DECLARADA'
    assert audit[0]['candidatos'][0]['literal_identity'] is False
    assert not audit[0]['credita_cobertura'] and not audit[0]['autoriza_geometria']


def test_animation_discovery_stops_on_provider_failure():
    from scripts.entregas_integral_e405 import animation_leads
    n={'id':'n1','necessidade':'lacuna_explicativa','sujeito':'rotor',
       'mostrar':'movimento','fatos':['f'],'pesquisa':{'consultas_en':['rotor','turbine']}}
    report={'triagem':[n,{**n,'id':'n2'}],
            'cobertura':[{'necessidade_id':i,'estado':'LACUNA_PENDENTE'} for i in ('n1','n2')]}
    calls=[]
    def blocked(q):
        calls.append(q)
        raise RuntimeError('provider unavailable')
    audit=animation_leads(report,{},blocked)
    assert calls==['rotor animation']
    assert all(x['status']=='BUSCA_INTERROMPIDA' and not x['autoriza_geometria'] for x in audit)


def test_animation_discovery_does_not_change_integral_deliveries(tmp_path):
    case,report=fixture()
    op={'publish':False,'case_id':'estuario','authorization':{'mode':'private_validation'}}
    kw={'map_producer':lambda *a:{'fixture':True},'fetch':lambda *a:pytest.fail('unexpected restore')}
    before,_=prepare(report,op,tmp_path,**kw)
    after,audit=prepare(report,op,tmp_path,**kw,animation_search=lambda q:[])
    assert before==after
    assert audit['descoberta_animacoes_prontas']
    assert all(x['status']=='AMPLIAR_BUSCA_OU_REVISAR_ATIVO_EXISTENTE' for x in audit['descoberta_animacoes_prontas'])


def test_explanatory_search_does_not_inherit_footage_exclusions(monkeypatch):
    from src import midia
    from scripts.entregas_integral_e405 import commons_animation_search
    page={'title':'File:Hydraulic diagram animation.webm','pageid':123,'videoinfo':[{
        'url':'https://upload.wikimedia.org/example.webm','descriptionurl':'https://commons.wikimedia.org/wiki/File:Hydraulic_diagram_animation.webm',
        'width':1280,'height':720,'duration':8,'size':1024,'mime':'video/webm',
        'extmetadata':{'LicenseShortName':{'value':'CC BY 4.0'},'Artist':{'value':'Example Author'},
            'ImageDescription':{'value':'Animated hydraulic diagram'}}}]}
    monkeypatch.setattr(midia,'_commons',lambda *a,**k:[page])
    assert midia.candidatos_arquivo('hydraulic animation',estrito=True,preferir_vertical=True)==[]
    rows=commons_animation_search('hydraulic animation')
    assert len(rows)==1 and rows[0]['source_id']==123



def test_registered_autonomous_reuse_requires_current_pixels(monkeypatch,tmp_path):
    from scripts import entregas_integral_e405 as M,complemento_autonomo_e405 as N
    from src.v4.formatos import ponte_animacao_editorial as B,fiscal_progressao as FP
    n={'id':'n1','mostrar':'ação exata','fatos':['f1'],'lacuna':'mecanismo','necessidade':'lacuna_explicativa'}
    unit={'text':'frase factual','source':'https://example.org/fact'}
    report={'cobertura':[{'necessidade_id':'n1','estado':'LACUNA_PENDENTE'}]}
    digest='a'*64
    entry={'status':'CANDIDATO','clean_layout':'E402_REFERENCE_NATIVE_PRIVATE','review_folder':'private-folder','reference_sha256':digest,'allowed_actions':[n['mostrar']]}
    monkeypatch.setitem(M.PA.POLICY,'external_candidates',{'wrong':{**entry,'allowed_actions':['outra ação']},'match':entry})
    monkeypatch.setattr(N,'obligations',lambda r,p:[] if 'n1' in p else [(n,unit,True)])
    monkeypatch.setattr(M.E,'source_path',lambda x:Path(x))
    monkeypatch.setattr(B,'verificar',lambda k,p:{'sha256':digest,'frames':180,'fps':30,'duration_s':6,'source':'https://example.org/asset'})
    monkeypatch.setattr(FP,'diagnosticar_nativo',lambda *a:{'status':'OK'})
    calls=[]
    def fetch(folder,name,h,dest):
        calls.append(folder)
        return dest/name
    monkeypatch.setattr(M.E,'entrega',lambda n,r,p,**kw:calls.append('bridge'))
    review={'status':'PASS','publish':False,'review_version':N.ART_REVIEW_VERSION,'sha256':digest,'need_id':'n1','fact':unit['text'],'source':unit['source'],'rules':{k:'PASS' for k in N.RULES},'observation':'A ação exata está visível e claramente demonstrada na representação.'}
    out,audit=M.reusar_registrados_autonomo(report,{},tmp_path,fetch,review=lambda *a:review)
    assert out['n1']['renderer']=='match' and calls==['private-folder','bridge']
    assert audit[0]['status']=='REUSO_REGISTRADO_VERIFICADO'
    calls.clear()
    out,audit=M.reusar_registrados_autonomo(report,{},tmp_path,fetch,review=lambda *a:{**review,'fact':'outra frase'})
    assert not out and calls==['private-folder']
    assert audit[0]['status']=='REVISAO_ARTISTICA_NAO_APROVADA'
    with pytest.raises(RuntimeError,match='provider'):
        def blocked(*a):raise RuntimeError('provider')
        M.reusar_registrados_autonomo(report,{},tmp_path,fetch,review=blocked)


def test_blocked_atlas_never_renders(tmp_path):
    case,report=fixture()
    for row in report['cobertura']:
        if row['estado']=='DELEGAR_ATLAS':row['bloqueio_factual']=True
    result,_=prepare(report,{'publish':False,'case_id':'estuario','authorization':{'mode':'private_validation'}},tmp_path,
        map_producer=lambda *a:pytest.fail('blocked fact cannot render'),
        fetch=lambda *a:pytest.fail('unexpected restore'))
    assert result['atlas']=={}
