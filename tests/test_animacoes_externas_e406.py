import json
import pytest
from scripts import animacoes_externas_e406 as A
from src import midia

def candidate():
    return {'natureza_preliminar':'REPRESENTACAO_DECLARADA','direitos':'DECLARACAO_INDIVIDUAL_PENDENTE_AUDITORIA','pagina':'https://commons.wikimedia.org/wiki/File:Example.webm','url':'https://upload.wikimedia.org/example.webm','source_id':42,'autor_integral':'Example author','credito':'Example author (CC BY 4.0)','licenca':'CC BY 4.0','licenca_url':'https://creativecommons.org/licenses/by/4.0/','restricoes':''}

def test_license_fail_closed():
    c=candidate()
    assert A.licensed(c)
    for patch in ({'licenca':'CC BY-SA 4.0'},{'licenca':'CC BY-NC 4.0'},{'autor_integral':'unknown'},
                  {'licenca_url':'https://example.org/'},{'restricoes':'permission required'},
                  {'pagina':'https://example.org/File:Example.webm'},{'url':'https://example.org/v.webm'},
                  {'natureza_preliminar':'PENDENTE_INSPECAO'},{'autor_integral':None}):
        assert not A.licensed({**c,**patch})

def test_metadata_search_uses_transport(monkeypatch):
    calls=[]
    class Transport:
        def get(self,url,hosts,limit):
            calls.append((url,hosts,limit))
            return json.dumps({'query':{'pages':[]}}).encode()
    monkeypatch.setattr(midia.requests,'get',lambda *a,**k:pytest.fail('unaccounted metadata GET'))
    assert midia.candidatos_arquivo('hydraulic animation',estrito=True,preferir_vertical=True,explicativo=True,transport=Transport())==[]
    assert len(calls)==1 and calls[0][1]=={'commons.wikimedia.org'}

def test_preserved_mode_is_explicit():
    from pathlib import Path
    assert "'--autonomo', '--preservado'" in Path('scripts/integral_preservado_e406.py').read_text()
    assert "'--preservado' not in sys.argv[2:]" in Path('scripts/entregas_integral_e405.py').read_text()


def test_real_adapter_and_canonical_bridge_offline(monkeypatch,tmp_path):
    """Actual FFmpeg bytes and E314; artificial source and fake vision are NOT
    artistic or documentary approval."""
    import shutil,subprocess
    from pathlib import Path
    from scripts.qa_pixels_finais_e405 import sha
    from src.v4.formatos import politica_animacao as PA,complemento_integral_e314 as E
    source=tmp_path/'source.mp4'
    subprocess.run(['ffmpeg','-v','error','-y','-f','lavfi','-i','testsrc2=size=640x640:rate=30:duration=5','-c:v','libx264','-pix_fmt','yuv420p',str(source)],check=True,timeout=90)
    monkeypatch.chdir(tmp_path)
    policy=tmp_path/'motor4/remotion/src/formatos/animation-policy.json'
    policy.parent.mkdir(parents=True)
    monkeypatch.setattr(PA,'ROOT',tmp_path)
    monkeypatch.setitem(PA.POLICY,'external_candidates',{})
    policy.write_text(json.dumps(PA.POLICY))
    root=Path('stage_documental/e254');root.mkdir(parents=True)
    n={'id':'n1','necessidade':'lacuna_explicativa','sujeito':'test','mostrar':'ação demonstrada','fatos':['f1'],'lacuna':'mecanismo','pesquisa':{'consultas_en':['test animation']}}
    u={'text':'frase factual de teste','source':'https://example.gov/fact'}
    report={'publish':False,'triagem':[n],'cobertura':[{'necessidade_id':'n1','estado':'LACUNA_PENDENTE'}]}
    monkeypatch.setattr(A,'obligations',lambda *a:[(n,u,True)])
    c=candidate()
    raw={**c,'titulo':'Test animation','descricao':'Animation test','dur':5,'w':640,'h':640,'url_master':c['url']}
    class Transport:
        def get_file(self,url,hosts,lim,dest):
            assert url==c['url'] and hosts=={'upload.wikimedia.org'}
            shutil.copyfile(source,dest)
            return {'sha256':sha(dest),'bytes':dest.stat().st_size}
    def review(n,u,c,video,frames,ask):
        return {'publish':False,'review_version':A.ART_REVIEW_VERSION,'sha256':sha(video),'need_id':n['id'],'fact':u['text'],'source':u['source'],'external_page':c['pagina'],'rules':{k:'PASS' for k in A.RULES},'observation':'Resultado simulado exclusivamente para o teste do contrato e dos bytes reais.','status':'PASS'}
    result,audit=A.select(report,{},root,Transport(),search=lambda q:[raw],reviewer=review,run=123)
    packet=result['n1']
    assert packet['external_origin']['original_sha256']==sha(source)
    shot=E.entrega(n,report['cobertura'][0],packet,canonical=True)
    assert shot['animation_proof']['frames']==150 and shot['end']==5
    assert shot['evidence']=='explainer' and not shot.get('literal_identity')
    assert audit['routes'][0]['candidates'][0]['status']=='CANDIDATO_PRIVADO_VERIFICADO'
    bad={**packet,'external_origin':{**packet['external_origin'],'author':'Alterado'}}
    with pytest.raises(ValueError,match='E406-EXTERNAL-REVIEW-BINDING'):
        E.entrega(n,report['cobertura'][0],bad,canonical=True)


def test_long_source_needs_reviewed_window_and_preserves_real_timestamps(tmp_path,monkeypatch):
    import subprocess
    source=tmp_path/'long.mp4';dest=tmp_path/'portrait.mp4'
    subprocess.run(['ffmpeg','-v','error','-y','-f','lavfi','-i','testsrc2=size=640x640:rate=30:duration=12','-c:v','libx264','-pix_fmt','yuv420p',str(source)],check=True,timeout=90)
    with pytest.raises(ValueError,match='WINDOW-REQUIRED'):
        A.adapt(source,dest)
    calls=[]
    def ask(prompt,images):
        calls.append(len(images))
        return {'window_id':1,'observation':'A janela sintética foi escolhida apenas para teste de corte autenticado.'}
    n={'id':'n','mostrar':'fixture'};u={'text':'fixture factual'}
    w=A.choose_reviewed_window(source,n,u,ask)
    assert calls==[6] and w['selected']['start']==6 and w['selected']['duration']==6
    frames,q=A.adapt(source,dest,window=w)
    assert frames==180 and q['sha256']==A.sha(dest)
    with pytest.raises(ValueError,match='WINDOW-BINDING'):
        A.adapt(source,dest,window={**w,'original_sha256':'0'*64})
    with pytest.raises(ValueError,match='NO-RELEVANT-WINDOW'):
        A.choose_reviewed_window(source,n,u,lambda *args:{'window_id':None,'observation':'Nenhuma das janelas tem conteúdo apropriado para essa necessidade.'})
    with pytest.raises(ValueError,match='WINDOW-REVIEW-FORMAT'):
        A.choose_reviewed_window(source,n,u,lambda *args:{'window_id':99,'observation':'Identificador inválido mesmo que a observação tenha comprimento.'})


def test_real_source_rectangle_not_padded_portrait():
    assert A.source_rect(1920,1080)==[0,456,1080,1062]
    assert A.source_rect(800,600)==[0,456,1080,1266]
    l,t,r,b=A.source_rect(600,1200)
    assert (l,t,r,b)==(318,456,762,1344)
