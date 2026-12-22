"""Structured handoff unit tests. Synthetic documents never imply coverage."""
import copy,hashlib,json
from pathlib import Path
import pytest
from scripts import geo_temporal_handoff_e449 as H,geo_temporal_catalog_e448 as C
from src.v4.formatos import geo_temporal_intake_e448 as I

def write(p,obj):
    p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(H.raw(obj))

@pytest.fixture
def reviewed(tmp_path):
    root=tmp_path;url='https://example.gov/fact';product='https://gpm.nasa.gov/data/imerg'
    fact='A chuva estimada avançou na faixa costeira.'
    need={'id':'n','necessidade':'territorio','fatos':['f'],'mostrar':'Evolução da chuva estimada','geo_temporal_kind':'OBSERVED_FIELD'}
    case={'id':'fixture','fatos':[{'id':'f','descricao':fact,'fonte':url}], 'necessidades':[need]}
    report={'publish':False,'case':case,'triagem':[copy.deepcopy(need)],'cobertura':[{'necessidade_id':'n','estado':'DELEGAR_ATLAS'}]}
    scope=I.obligation(need,case)
    q={'schema':'coringa.geo.temporal.request.e448.v1','publish':False,'coverage_credit':False,'id':'fixture',
       'product':'precipitation_rate','required_kind':'OBSERVED_FIELD','title':'Chuva estimada',
       'bbox':[0,0,900000,1600000],'times':['2022-01-01T00:00:00Z','2022-01-01T00:30:00Z','2022-01-01T01:00:00Z'],'duration_s':6}
    area='Coastal geographic area described in this source';time='Observations at 00:00, 00:30 and 01:00 UTC on 2022-01-01'
    docs={};ld=root/'documentos-factuais';ld.mkdir()
    for i,(u,txt) in enumerate([(url,area+'; '+time),(product,'IMERG satellite precipitation estimation at thirty minute cadence')]):
        p=ld/f'raw{i}.html';p.write_text('<p>'+txt+'</p>');t=ld/f'text{i}.txt';t.write_text(txt)
        docs[u]={'origem':'REDE','estado':'OBTIDO','publicar':False,'arquivo':str(p.relative_to(root)),'texto':str(t.relative_to(root)),
                 'sha256':I.sha(p),'texto_sha256':I.sha(t)}
    write(ld/'indice.json',{'publicar':False,'documentos':docs})
    ev={'url':url,'origem':'REDE','documento':docs[url]['texto'],'sha256':docs[url]['texto_sha256'],
        'documento_original_sha256':docs[url]['sha256'],'trecho':area,'contexto':area+'; '+time}
    write(root/'verificacao-factual.json',{'publicar':False,'afirmacoes':[{'id':'f','texto':fact,'fonte':url,
        'estado_verificacao':'VERIFICADA_DOCUMENTALMENTE','publicar':False,'evidencia_documental':[ev]}]})
    def anchor(u,excerpt,value,**extra):
        return {'source':u,'original_sha256':docs[u]['sha256'],'text_sha256':docs[u]['texto_sha256'],'excerpt':excerpt,'value':value,**extra}
    meta={'schema':H.SCHEMA,'publish':False,'scope':scope,'request':q,
          'review':{'origin':'CURADORIA_DOCUMENTAL_E405','publish':False,'selection_sha256':H.digest({'scope':scope,'request':q}),
                    'basis':'Synthetic independent selection fixture, not an actual geographic or scientific claim.',
                    'anchors':{'product':anchor(product,'IMERG satellite precipitation estimation',{'product':q['product'],'kind':q['required_kind']}),
                               'area':anchor(url,area,q['bbox'],fact_id='f'),
                               'time':anchor(url,time,q['times'],fact_id='f')}}}
    report[H.FIELD]={'n':meta}
    return root,report,meta

def test_no_field_no_files(tmp_path):
    assert H.prepare(tmp_path,{'case':{'id':'none'},'publish':False})==[]
    assert not list(tmp_path.iterdir())

def test_candidate_compiles_and_reuses_without_touching_manual(reviewed):
    root,report,meta=reviewed
    manual={'some':'manual E448 input preserved byte-for-byte'}
    write(root/H.REQUESTS,{'schema':H.INDEX,'publish':False,'case_id':'fixture','items':{'manual':manual}})
    s=H.prepare(root,report)
    assert s[0]['status']=='E449_CANDIDATE_REQUESTED' and s[0]['coverage_credit'] is False
    q=H.read(root/H.REQUESTS);assert q['items']['manual']==manual
    actual=q['items']['n'];assert actual['bbox']==meta['request']['bbox'] and actual['times']==meta['request']['times']
    assert actual['background']=='NASA_BLUE_MARBLE' and actual['context_labels'] is True
    assert actual['handoff_e449']==H.digest(meta)
    t=(root/H.REQUESTS).stat().st_mtime_ns
    assert H.prepare(root,report)==s and (root/H.REQUESTS).stat().st_mtime_ns==t

@pytest.mark.parametrize('broken', ['changed_date','changed_bbox','unsupported_product','fake_excerpt','tampered_original','fact_blocked','triage_changed','unverified_fact','no_receipt'])
def test_fact_and_selection_fail_closed(reviewed,broken):
    root,report,meta=reviewed
    if broken=='changed_date':meta['request']['times']=['2022-01-02T00:00:00Z','2022-01-02T00:30:00Z','2022-01-02T01:00:00Z']
    if broken=='changed_bbox':meta['request']['bbox']=[100,100,900100,1600100]
    if broken=='unsupported_product':meta['request']['product']='guessed_layer'
    if broken=='fake_excerpt':meta['review']['anchors']['time']['excerpt']='an excerpt that does not appear'
    if broken=='tampered_original':(root/'documentos-factuais/raw0.html').write_text('not the verified source')
    if broken=='fact_blocked':report['cobertura'][0]['bloqueio_factual']=True
    if broken=='triage_changed':report['triagem'][0]['mostrar']='different action'
    if broken=='unverified_fact':
        p=root/'verificacao-factual.json';v=H.read(p);v['afirmacoes'][0]['estado_verificacao']='EVIDENCIA_INSUFICIENTE';write(p,v)
    if broken=='no_receipt':meta.pop('review')
    s=H.prepare(root,report)
    assert s[0]['status']=='E449_REQUEST_BLOCKED' and not H.read(root/H.REQUESTS)['items']

def test_revoke_derived_envelope_when_evidence_removed(reviewed):
    root,report,meta=reviewed;H.prepare(root,report)
    p=root/H.ENVELOPES
    write(p,{'schema':'coringa.geo.temporal.index.e448.v1','publish':False,'case_id':'fixture','items':{
        'n':{'kind':I.KIND,'publish':False,'proof':'stage_documental/fixture/proof.json','handoff_e449':H.digest(meta)},
        'manual':{'kind':I.KIND,'publish':False,'proof':'stage_documental/manual/proof.json'}}})
    (root/'documentos-factuais/raw0.html').write_text('corrupt archive')
    assert H.prepare(root,report)[0]['status']=='E449_REQUEST_BLOCKED'
    assert H.read(p)['items'].keys()=={'manual'}
    assert H.read(root/H.REQUESTS)['items']=={}

def test_stale_proof_removed_before_new_candidate(reviewed,monkeypatch):
    root,report,meta=reviewed;H.prepare(root,report);monkeypatch.chdir(root)
    p=root/H.ENVELOPES
    write(p,{'schema':'coringa.geo.temporal.index.e448.v1','publish':False,'case_id':'fixture',
             'items':{'n':{'kind':I.KIND,'publish':False,'proof':'stage_documental/old/proof.json'}}})
    monkeypatch.delenv('CORINGA_RECUPERACAO_STORE',raising=False)
    monkeypatch.setattr(I,'verify_envelope',lambda *a:pytest.fail('stale proof must not be reused'))
    assert C.process_requests(root,report['case'],network=False)[0]['status']=='E448_CANDIDATE_BLOCKED'
    assert H.read(p)['items']=={}
