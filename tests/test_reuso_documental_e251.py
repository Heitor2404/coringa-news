from PIL import Image
import pytest
from src.v3.biblioteca import Biblioteca
from src.v4.formatos import reuso_documental as R
from src.v4.formatos import revisao_documental as V

def need(ev='estatica'):
    return {'id':'n','necessidade':'registro','evidencia_visual':ev,'pesquisa':{'consultas_en':['glacier']},'mostrar':'glacier'}

def test_reuse_real_local_bytes_and_no_motion_in_photo(tmp_path):
    b=Biblioteca(tmp_path/'db',tmp_path/'files')
    f=tmp_path/'a.jpg';Image.new('RGB',(800,600),'blue').save(f)
    try:
        d=b.ingerir(f,{'titulo':'glacier','url':'https://example.org/a.jpg'})
        c=R.candidatos(b,need())[0]
        assert R.candidatos(b,need('movimento'))==[]
        m,im,p=R.amostra(b,c)
        assert m['sha256']==d['sha256'] and m['reuso_biblioteca'] and not m['direitos_aprovados']
        assert im.size==(800,600)
        verdict=V.decidir(need(),{**c,'aquisicao':m},{},tipo='foto')
        assert verdict['estado']=='INSUFICIENTE'
        p.write_bytes(b'bad')
        assert R.candidatos(b,need())==[]
        with pytest.raises(ValueError,match='E251-BYTES'):R.amostra(b,c)
    finally:b.fechar()

def test_library_candidate_is_not_automatic_coverage():
    c={'fonte':'biblioteca_v3','source_id':'cm-x','tipo':'foto'}
    result=V.fila_cobertura(need(),[c],lambda c,n:{'estado':'INSUFICIENTE','motivo':'SEM_PERTINENCIA'})
    assert result['estado']=='LACUNA_PENDENTE'


def test_explanatory_need_reuses_real_media_before_animation(tmp_path):
    b=Biblioteca(tmp_path/'db',tmp_path/'files')
    f=tmp_path/'a.jpg';Image.new('RGB',(800,600),'blue').save(f)
    try:
        d=b.ingerir(f,{'titulo':'glacier','url':'https://example.org/a.jpg'})
        n={**need(),'necessidade':'lacuna_explicativa','lacuna':'detalhe não mostrado'}
        c=R.candidatos(b,n)
        assert c and c[0]['sha_catalogo']==d['sha256'] and c[0]['publicar'] is False
        assert R.candidatos(b,{**n,'evidencia_visual':'movimento'})==[]
        assert R.candidatos(b,{**n,'necessidade':'territorio'})==[]
    finally:b.fechar()


def test_metadata_without_bytes_does_not_consume_local_quota(tmp_path):
    b=Biblioteca(tmp_path/'db',tmp_path/'files')
    try:
        for i in range(6):
            f=tmp_path/f'{i}.jpg';Image.new('RGB',(900-i*20,600),(i*30,0,0)).save(f)
            d=b.ingerir(f,{'titulo':'glacier','url':f'https://example.org/{i}.jpg'})
            if i<5:b.caminho(d['sha256'],'.jpg').unlink()
        assert [c['sha_catalogo'] for c in R.candidatos(b,need(),limite=1)]==[d['sha256']]
    finally:b.fechar()


def test_historical_lead_is_local_pending_and_scope_bound(tmp_path):
    b=Biblioteca(tmp_path/'db',tmp_path/'files')
    try:
        f=tmp_path/'a.jpg';Image.new('RGB',(800,600),'blue').save(f)
        d=b.ingerir(f,{'titulo':'IMG001','pagina':'https://example.org/a'})
        n=need()
        n['candidatos_historicos']=[{'escopo':R.escopo(n),'sha256':d['sha256'],'pagina':'https://example.org/a','tipo':'foto','relatorio':'old','necessidade_anterior':'other','estado':'PISTA_HISTORICA_PENDENTE','publicar':False,'direitos_aprovados':False}]
        c=R.candidatos(b,n)[0]
        assert c['sha_catalogo']==d['sha256'] and c['pista_historica']['estado']=='PISTA_HISTORICA_PENDENTE'
        assert V.decidir(n,c,{},tipo='foto')['estado']=='INSUFICIENTE'
        assert R.candidatos(b,{**n,'mostrar':'different'})==[]
        assert R.candidatos(b,{**n,'evidencia_visual':'movimento'})==[]
        b.caminho(d['sha256'],'.jpg').unlink()
        assert R.candidatos(b,n)==[]
    finally:b.fechar()

def test_memory_positive_is_hint_and_bound_to_source(tmp_path):
    import hashlib
    b=Biblioteca(tmp_path/'db',tmp_path/'files')
    try:
        f=tmp_path/'a.jpg';Image.new('RGB',(800,600),'blue').save(f)
        d=b.ingerir(f,{'titulo':'IMG001'})
        n=need()
        q={'publicar':False,'sha256_origem':d['sha256'],'necessidade_id':'n','mostrar':'glacier','pixels_sha256':'b'*64,'revisao_id':'r'}
        dec={'estado':'PERTINENTE_PRIVADO','publicar':False,'direitos_aprovados':False,'revisao_id':'r'}
        rec={'publicar':False,'direitos_aprovados':False,'revisao':q,'decisao':dec,'escopo_pesquisa':{**R.escopo(n),'consultas_en':['glacier']}}
        b.gravar_analise(d['sha256'],'documental:'+'a'*64,rec)
        c=R.candidatos(b,n)[0]
        assert c['pista_memoria_semantica'] and V.decidir(n,c,{},tipo='foto')['estado']=='INSUFICIENTE'
        assert R.candidatos(b,need('movimento'))==[]
        assert R.prioridade_memoria(n,{'tipo':'foto','sha256':'c'*64,'analises':{'r':rec}})==0
        rec['decisao']['estado']='INSUFICIENTE'
        assert R.prioridade_memoria(n,{'tipo':'foto','sha256':d['sha256'],'analises':{'r':rec}})==0
    finally:b.fechar()

def test_negative_sample_is_not_a_global_blacklist():
    import hashlib
    im=Image.new('RGB',(800,600),'blue')
    n=need()
    h={'escopo':R.escopo(n),'sha256':'a'*64,'pagina':'https://example.org/a','tipo':'foto','relatorio':'old','necessidade_anterior':'other','estado':'PISTA_HISTORICA_PENDENTE','publicar':False,'direitos_aprovados':False,
       'observacao_visual':{'estado':'INCOMPATIVEL_NA_AMOSTRA','publicar':False,'relatorio_amostra':'board','motivo':'different subject','px':list(im.size),'pixels_sha256':hashlib.sha256(im.tobytes()).hexdigest()}}
    n['candidatos_historicos']=[h]
    c={'tipo':'foto','sha_catalogo':'a'*64,'pagina':h['pagina'],'pista_historica':h}
    assert R.negativa_observada(n,c,im)
    assert R.negativa_observada(n,c,Image.new('RGB',im.size,'red')) is None
    assert R.negativa_observada({**n,'mostrar':'different'},c,im) is None

def test_replay_thumbnail_rounding_uses_original_square_bounds():
    import hashlib
    im=Image.new('RGB',(3001,2000))
    # Nonconstant pixels ensure size matching alone cannot pass.
    im.paste((255,0,0),(0,0,1500,1000))
    expected=im.copy();expected.thumbnail((1280,1280))
    old={'px':list(expected.size),'pixels_sha256':hashlib.sha256(expected.tobytes()).hexdigest()}
    restored=R.reproduzir_amostra_foto(im,old)
    assert restored is not None and restored.size==expected.size and restored.tobytes()==expected.tobytes()
    assert R.reproduzir_amostra_foto(im,{**old,'pixels_sha256':'0'*64}) is None
    assert R.reproduzir_amostra_foto(im,{**old,'px':[1281,853]}) is None

def test_video_memory_requires_observed_motion_for_motion_hint():
    n={'id':'new','sujeito':'planet','mostrar':'planet rotation','necessidade':'registro','evidencia_visual':'movimento'}
    sha='a'*64
    d={'estado':'PERTINENTE_PRIVADO','publicar':False,'direitos_aprovados':False,'revisao_id':'r','prova_de_acao_continua':False}
    obs={'sha256_origem':sha,'necessidade_id':'old','publicar':False,'resposta_observada':{'mudanca_observada':True,'indices_mudanca':[0,2],'descricao_mudanca':'Visible change across the sampled frames'}}
    rec={'publicar':False,'direitos_aprovados':False,'escopo_pesquisa':{**n,'id':'old'},'janelas':[{'pacote':{'revisao_id':'r','revisao_assistida':obs},'decisao':d}]}
    row={'tipo':'video','sha256':sha,'analises':{'x':rec}}
    assert R.prioridade_memoria(n,row)==1.8
    obs['resposta_observada']['mudanca_observada']=False
    assert R.prioridade_memoria(n,row)==0
    obs['resposta_observada']['mudanca_observada']=True
    assert R.prioridade_memoria({**n,'mostrar':'different action'},row)==0

def test_pending_acquisition_is_scoped_retrieval_hint_not_approval():
    n={'id':'n','sujeito':'ice','mostrar':'glacier surface','fatos':['f'],'necessidade':'registro','evidencia_visual':'estatica'}
    row={'tipo':'foto','sha256':'a'*64,'url_pagina':'https://example.org/a'}
    rec={'publicar':False,'direitos_aprovados':False,'escopo_pesquisa':n,'pista_aquisicao_pendente':{'sha256':row['sha256'],'pagina':row['url_pagina'],'tipo':'foto','estado':'BYTES_VERIFIED_SEMANTICS_PENDING','publicar':False}}
    row['analises']={'x':rec}
    assert R.prioridade_memoria(n,row)==2.5
    assert R.prioridade_memoria({**n,'fatos':['other']},row)==0
    assert R.prioridade_memoria({**n,'evidencia_visual':'movimento'},row)==0
    assert R.prioridade_memoria(n,{**row,'url_pagina':'https://example.org/b'})==0


def test_exact_review_outranks_large_metadata_score_and_metadata_is_not_review(tmp_path,monkeypatch):
    b=Biblioteca(tmp_path/'db',tmp_path/'files')
    try:
        n=need()
        f=tmp_path/'a.jpg';Image.new('RGB',(800,600),'blue').save(f)
        a=b.ingerir(f,{'titulo':'glacier'})
        f=tmp_path/'b.jpg';Image.new('RGB',(800,600),'red').save(f)
        z=b.ingerir(f,{'titulo':'glacier'})
        q={'publicar':False,'sha256_origem':a['sha256'],'necessidade_id':'n','mostrar':'glacier','pixels_sha256':'b'*64,'revisao_id':'r'}
        dec={'estado':'PERTINENTE_PRIVADO','publicar':False,'direitos_aprovados':False,'revisao_id':'r'}
        b.gravar_analise(a['sha256'],'documental:'+'a'*64,{'publicar':False,'direitos_aprovados':False,'revisao':q,'decisao':dec,'escopo_pesquisa':R.escopo(n)})
        monkeypatch.setattr(b,'buscar',lambda *args,**kwargs:[{**b.obter(z['id']),'pontos':100}] if kwargs.get('tipo')=='foto' else [])
        rows=R.candidatos(b,n)
        assert [c['sha_catalogo'] for c in rows]==[a['sha256'],z['sha256']]
        assert rows[0]['pista_revisao_mesmo_escopo'] is True
        assert rows[1]['pista_revisao_mesmo_escopo'] is False
        assert rows[1]['pista_memoria_semantica'] is False
    finally:b.fechar()

def test_pending_local_candidate_has_distinct_flag(tmp_path):
    b=Biblioteca(tmp_path/'db',tmp_path/'files')
    try:
        n=need()
        f=tmp_path/'a.jpg';Image.new('RGB',(800,600),'blue').save(f)
        d=b.ingerir(f,{'titulo':'IMG001','pagina':'https://example.org/a'})
        b.gravar_analise(d['sha256'],'documental:'+'a'*64,{'publicar':False,'direitos_aprovados':False,'escopo_pesquisa':R.escopo(n),'pista_aquisicao_pendente':{'sha256':d['sha256'],'pagina':b.obter(d['id'])['url_pagina'],'tipo':'foto','estado':'BYTES_VERIFIED_SEMANTICS_PENDING','publicar':False}})
        c=R.candidatos(b,n)[0]
        assert c['pista_aquisicao_mesmo_escopo'] and not c['pista_memoria_semantica'] and not c['pista_revisao_mesmo_escopo']
    finally:b.fechar()


def test_video_related_action_memory_is_hint_not_topic_only():
    from types import SimpleNamespace
    import sqlite3,json
    sha='a'*64
    n={'id':'new','sujeito':'humpback whale','mostrar':'whale feeding in groups','necessidade':'registro','evidencia_visual':'movimento','fatos':['new-fact'],'pesquisa':{'consultas_en':['humpback whale group feeding']}}
    scope={**n,'id':'old','mostrar':'whale feeding together','fatos':['old-fact'],'consultas_en':['humpback whale group feeding']}
    obs={'sha256_origem':sha,'necessidade_id':'old','publicar':False,'resposta_observada':{'mudanca_observada':True,'indices_mudanca':[0,2],'descricao_mudanca':'Whales visibly move together while feeding'}}
    dec={'estado':'PERTINENTE_PRIVADO','publicar':False,'direitos_aprovados':False,'revisao_id':'r'}
    pk={'sha256_origem':sha,'inicio_s':12.34567,'revisao_id':'r','revisao_assistida':obs}
    rec={'publicar':False,'direitos_aprovados':False,'escopo_pesquisa':scope,'janelas':[{'pacote':pk,'decisao':dec}]}
    row={'tipo':'video','sha256':sha,'analises':{'x':rec}}
    assert R.prioridade_memoria(n,row)==1.4
    assert R.prioridade_memoria({**n,'mostrar':'whale jumping'},row)==0
    with sqlite3.connect(':memory:') as con:
        con.execute('CREATE TABLE analises (sha256 TEXT,tipo TEXT,conteudo TEXT)')
        con.execute('INSERT INTO analises VALUES (?,?,?)',(sha,'documental:old',json.dumps(rec)))
        bib=SimpleNamespace(con=con,por_sha=lambda h:row if h==sha else None)
        assert R.inicios_memoria(bib,n,sha)=={12.3457:[12.34567]}
        assert R.inicios_memoria(bib,{**n,'mostrar':'whale jumping'},sha)=={}
        pk['sha256_origem']='b'*64
        con.execute('UPDATE analises SET conteudo=?',(json.dumps(rec),))
        assert R.inicios_memoria(bib,n,sha)=={}
