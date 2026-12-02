import hashlib,zipfile
import pytest
from src.v3 import pacote_biblioteca as P

def test_checkpoint_zip_flat_contract(tmp_path):
    z=tmp_path/'ok.zip'
    with zipfile.ZipFile(z,'w') as f:
        f.writestr('index.json','{}')
        f.writestr('manifesto.jsonl','{}')
        f.writestr('a'*64+'.webm',b'fixture')
    h=P.sha(z);dest=P.extrair_checkpoint(z,tmp_path/'safe',expected_sha256=h)
    assert (dest/('a'*64+'.webm')).read_bytes()==b'fixture'
    with pytest.raises(ValueError,match='E259-ZIP-SHA'):
        P.extrair_checkpoint(z,tmp_path/'wrong',expected_sha256='0'*64)

def test_checkpoint_zip_never_extracts_arbitrary_path(tmp_path):
    z=tmp_path/'bad.zip'
    with zipfile.ZipFile(z,'w') as f:
        f.writestr('index.json','{}');f.writestr('manifesto.jsonl','{}')
        f.writestr('../escape',b'unsafe')
    with pytest.raises(ValueError,match='E259-ZIP-NOME'):
        P.extrair_checkpoint(z,tmp_path/'bad',expected_sha256=P.sha(z))
    assert not (tmp_path/'escape').exists() and not (tmp_path/'bad').exists()


def test_checkpoint_discovery_paginates_past_recent_diagnostics(monkeypatch):
    from scripts import recuperar_checkpoints_documentais as R
    calls=[]
    def api(path):
        calls.append(path)
        return [{'tag_name':str(i)} for i in range(20)] if path.endswith('page=1') else [{'tag_name':'older'}]
    monkeypatch.setattr(R,'api',api)
    assert R.listar_releases(60)[-1]['tag_name']=='older'
    assert len(calls)==2


def test_checkpoint_order_reserves_best_candidate_per_need():
    from scripts import recuperar_checkpoints_documentais as R
    rows=[({'a':1},'tag',{'name':'a1'}),({'a':.9},'tag',{'name':'a2'}),({'b':.4},'tag',{'name':'b1'})]
    assert [x[2]['name'] for x in R.priorizar(rows)]==['a1','b1','a2']
    n=[{'id':'a','necessidade':'registro','evidencia_visual':'movimento','consultas_en':['glacier']}, {'id':'b','necessidade':'registro','evidencia_visual':'estatica','consultas_en':['glacier']}]
    assert R.relevances({'tipo':'foto','titulo':'glacier'},n)=={'b':1}


def test_historical_lead_without_lexical_overlap_is_only_a_candidate():
    from scripts import recuperar_checkpoints_documentais as R
    from src.v4.formatos import reuso_documental as RE
    n={'id':'n','sujeito':'ice','mostrar':'glacier surface','fatos':['f'],'necessidade':'registro','evidencia_visual':'estatica','consultas_en':['glacier']}
    h={'escopo':RE.escopo(n),'sha256':'a'*64,'pagina':'https://example.org/a','tipo':'foto','relatorio':'old','necessidade_anterior':'other','estado':'PISTA_HISTORICA_PENDENTE','publicar':False,'direitos_aprovados':False}
    n['candidatos_historicos']=[h]
    row={'sha256':'a'*64,'url_pagina':h['pagina'],'tipo':'foto','titulo':'IMG001'}
    assert R.relevances(row,[n])=={'n':2}
    assert R.relevances(row,[{**n,'mostrar':'different'}])=={}
    assert R.relevances({**row,'url_pagina':'https://example.org/b'},[n])=={}
    assert R.relevances(row,[{**n,'evidencia_visual':'movimento'}])=={}

def test_discovery_can_use_previous_review_not_metadata():
    from scripts import recuperar_checkpoints_documentais as R
    n={'id':'new','sujeito':'ice','mostrar':'glacier surface','fatos':['newfact'],'necessidade':'registro','evidencia_visual':'estatica','consultas_en':['glacier surface']}
    q={'publicar':False,'sha256_origem':'a'*64,'necessidade_id':'old','mostrar':'glacier surface','pixels_sha256':'b'*64,'revisao_id':'r'}
    d={'estado':'PERTINENTE_PRIVADO','publicar':False,'direitos_aprovados':False,'revisao_id':'r'}
    row={'tipo':'foto','titulo':'IMG001','sha256':'a'*64,'analises':{'x':{'publicar':False,'direitos_aprovados':False,'revisao':q,'decisao':d,'escopo_pesquisa':{**n,'id':'old'}}}}
    assert R.relevances(row,[n])=={'new':1.8}
    assert R.relevances(row,[{**n,'evidencia_visual':'movimento'}])=={}

def test_exact_scope_review_precedes_historical_and_lexical_even_if_not_preferred():
    from scripts import recuperar_checkpoints_documentais as R
    rows=[({'a':2},'old',{'name':'old-a'}),({'a':3},'new',{'name':'new-a'}),({'b':2},'old',{'name':'old-b'}),({'a':3},'new',{'name':'alternative-a'})]
    ordered=R.priorizar(rows)
    assert [x[2]['name'] for x in ordered][:2]==['new-a','alternative-a']
    n={'id':'n','sujeito':'ice','mostrar':'glacier surface','fatos':['f'],'necessidade':'registro','evidencia_visual':'estatica'}
    q={'publicar':False,'sha256_origem':'a'*64,'necessidade_id':'n','mostrar':n['mostrar'],'pixels_sha256':'b'*64,'revisao_id':'r'}
    d={'estado':'PERTINENTE_PRIVADO','publicar':False,'direitos_aprovados':False,'revisao_id':'r'}
    row={'tipo':'foto','titulo':'IMG001','sha256':'a'*64,'analises':{'x':{'publicar':False,'direitos_aprovados':False,'revisao':q,'decisao':d,'escopo_pesquisa':n}}}
    assert R.relevances(row,[n])=={'n':3}
    assert R.relevances(row,[{**n,'fatos':['changed']}])=={'n':1.8}


def test_catalogue_reaches_old_media_after_300_diagnostic_releases(monkeypatch):
    from scripts import recuperar_checkpoints_documentais as R
    rows=[{'tag_name':'review-diagnostic-'+str(i)} for i in range(313)]+[{'tag_name':'review-old-media'}]
    calls=[]
    def api(path):
        import re
        size,page=map(int,re.search(r'per_page=(\d+)&page=(\d+)',path).groups())
        calls.append(page)
        return rows[(page-1)*size:page*size]
    monkeypatch.setattr(R,'api',api)
    assert R.listar_releases()[-1]['tag_name']=='review-old-media'
    assert calls==[1,2,3,4]
def test_unreadable_new_manifest_does_not_hide_older_copy(monkeypatch,tmp_path):
    from scripts import recuperar_checkpoints_documentais as R
    package={'name':'cm-aaaaaaaaaaaa.zip','size':10,'digest':'sha256:'+'0'*64}
    rel=lambda tag:{'tag_name':tag,'draft':True,'assets':[package,{'name':'manifesto-revisoes.jsonl','size':5}]}
    monkeypatch.setattr(R,'api',lambda _: {'private':True,'id':1454059520})
    monkeypatch.setattr(R,'listar_releases',lambda _: [rel('review-new'),rel('review-old')])
    calls=[]
    def dl(tag,a,root):
        calls.append(tag)
        if tag=='review-new':raise ValueError('bad')
        p=tmp_path/'old.jsonl';p.write_text('');return p
    monkeypatch.setattr(R,'verified_download',dl)
    R.discover([],tmp_path)
    assert calls==['review-new','review-old']


def test_same_brief_first_and_same_original_changed_package_is_examined(monkeypatch,tmp_path):
    import json
    from scripts import recuperar_checkpoints_documentais as R
    need={'id':'n','sujeito':'ice','mostrar':'glacier surface','fatos':['f'],'necessidade':'registro','evidencia_visual':'estatica'}
    def rel(tag,digest):
        return {'tag_name':tag,'draft':True,'assets':[{'name':'cm-aaaaaaaaaaaa.zip','size':10,'digest':'sha256:'+digest*64},{'name':'manifesto-revisoes.jsonl','size':5}]}
    old=rel('review-other','1')
    exact=rel('review-e254-coverage-same-case-200-1','2')
    duplicate=rel('review-other-copy','2')
    earlier=rel('review-e254-coverage-same-case-100-1','3')
    monkeypatch.setattr(R,'api',lambda _: {'private':True,'id':1454059520})
    monkeypatch.setattr(R,'listar_releases',lambda _: [old,duplicate,earlier,exact])
    calls=[]
    def download(tag,a,root):
        calls.append((tag,a['name']))
        root.mkdir(parents=True,exist_ok=True)
        p=root/a['name']
        if a['name'].endswith('.jsonl'):
            p.write_text(json.dumps({'id':'cm-aaaaaaaaaaaa','tipo':'foto','sha256':'a'*64})+'\n')
        else:p.write_bytes(b'fixture')
        return p
    monkeypatch.setattr(R,'verified_download',download)
    R.discover([need],tmp_path,case_id='same_case')
    assert [t for t,n in calls if n.endswith('.jsonl')]==[exact['tag_name'],earlier['tag_name'],old['tag_name']]

def test_catalogue_default_does_not_starve_old_manifest_and_reuses_digest(monkeypatch,tmp_path):
    import json
    from scripts import recuperar_checkpoints_documentais as R
    def release(tag,mid,mdig,pdig,size):
        return {'tag_name':tag,'draft':True,'assets':[{'name':mid+'.zip','size':10,'digest':'sha256:'+pdig*64},{'name':'manifesto-revisoes.jsonl','size':size,'digest':'sha256:'+mdig*64}]}
    rows=[release('review-new-a','cm-aaaaaaaaaaaa','1','2',5_000_000),
          release('review-new-b','cm-aaaaaaaaaaaa','1','3',5_000_000),
          release('review-old','cm-bbbbbbbbbbbb','4','5',5_000_000)]
    monkeypatch.setattr(R,'api',lambda _: {'private':True,'id':1454059520})
    monkeypatch.setattr(R,'listar_releases',lambda _: rows)
    calls=[]
    def download(tag,a,root):
        calls.append((tag,a['name']))
        root.mkdir(parents=True,exist_ok=True);p=root/a['name']
        if a['name'].endswith('.jsonl'):
            p.write_text(json.dumps({'id':'cm-bbbbbbbbbbbb' if tag=='review-old' else 'cm-aaaaaaaaaaaa','tipo':'foto','titulo':'glacier' if tag=='review-old' else 'unrelated'})+'\n')
        else:p.write_bytes(b'fixture')
        return p
    monkeypatch.setattr(R,'verified_download',download)
    monkeypatch.setattr(R.P,'extrair_checkpoint',lambda p,dest,**kw: dest)
    need={'id':'n','necessidade':'registro','evidencia_visual':'estatica','consultas_en':['glacier']}
    r=R.discover([need],tmp_path)
    assert r['bytes_manifestos_reservados']==10_000_000
    assert r['manifestos_reutilizados']==1 and len(r['pacotes'])==1
    assert [tag for tag,name in calls if name.endswith('.jsonl')]==['review-new-a','review-old']
    assert r['limite_bytes_manifestos'] is None

def test_current_focal_acquisition_and_review_archives_share_case_priority():
    from scripts import recuperar_checkpoints_documentais as R
    tags=['review-other','review-e254-coverage-same-case-100-1','review-e405-refs-same-case-200-1','review-e405-local-review-same-case-300-1']
    rows=[{'tag_name':t} for t in tags]
    assert [r['tag_name'] for r in R.ordenar_releases(rows,'same_case')]==list(reversed(tags))

def test_same_original_distinct_exact_scopes_are_restored_not_lexical_duplicates(monkeypatch,tmp_path):
    import json
    from scripts import recuperar_checkpoints_documentais as R
    def release(tag,dig):
        return {'tag_name':tag,'draft':True,'assets':[{'name':'cm-aaaaaaaaaaaa.zip','size':10,'digest':'sha256:'+dig*64},{'name':'manifesto-revisoes.jsonl','size':5}]}
    rows=[release('review-a','1'),release('review-b','2'),release('review-c','3'),release('review-a-copy','1')]
    scores={'review-a':{'a':3},'review-b':{'b':2.5},'review-c':{'c':1},'review-a-copy':{'a':3}}
    monkeypatch.setattr(R,'api',lambda _: {'private':True,'id':1454059520})
    monkeypatch.setattr(R,'listar_releases',lambda _: rows)
    def dl(tag,a,root):
        root.mkdir(parents=True,exist_ok=True);p=root/a['name']
        p.write_text(json.dumps({'id':'cm-aaaaaaaaaaaa','tag':tag})+'\n')
        return p
    monkeypatch.setattr(R,'verified_download',dl)
    monkeypatch.setattr(R,'relevances',lambda row,needs:scores[row['tag']])
    monkeypatch.setattr(R.P,'extrair_checkpoint',lambda p,dest,**kw: dest)
    r=R.discover([{'id':i} for i in 'abc'],tmp_path)
    assert r['originais_distintos']==1 and r['pacotes_complementares_por_escopo']==1
    assert [e['tag'] for e in r['eventos'] if e.get('estado')=='PACOTE_LOCAL_VERIFICADO']==['review-a','review-b']
