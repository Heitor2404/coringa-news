"""E408: a negative principal review must not erase other reviewed windows."""
from src.v4.formatos import ponte_cobertura_filme as P,narrativa_evidencia_e406 as N
from src.v4.formatos import revisao_documental as R,direcao_eventos as D

def fixture():
    n={'id':'need','mostrar':'same obligation','fatos':['f']}
    h='a'*64
    d={'estado':'PERTINENTE_PRIVADO','necessidade_id':'need','revisao_id':'good'}
    q={'revisao_id':'good'}
    pk={'revisao_id':'good','necessidade':'same obligation','fato_id':'f','sha256_origem':h,'revisao_assistida':q}
    c={'tipo':'video','aquisicao':{'sha256':h,'duration_s':9,'width':1280,'height':720},'decisao':{'estado':'INSUFICIENTE','necessidade_id':'need','revisao_id':'bad'},'janelas':[{'pacote':pk,'decisao':d}]}
    return n,c,d

def test_independent_window_survives_primary_refusal(monkeypatch):
    n,c,d=fixture()
    monkeypatch.setattr(R,'decidir',lambda *a,**k:d)
    monkeypatch.setattr(D,'candidato_revisado',lambda *a,**k:{'estado':'CANDIDATO_PERTINENTE','revisao_id':'good'})
    v=list(P.variantes_janelas_revisadas(n,c))
    assert len(v)==1 and v[0]['decisao']['revisao_id']=='good'
    assert v[0]['alternativa_janela_revisada']
    assert c['decisao']['estado']=='INSUFICIENTE'
    assert list(P.variantes_janelas_revisadas({**n,'mostrar':'different'},c))==[]
    monkeypatch.setattr(R,'decidir',lambda *a,**k:{'estado':'INSUFICIENTE'})
    assert list(P.variantes_janelas_revisadas(n,c))==[]

def test_slot_capacity_counts_independent_bound_windows():
    n,c,d=fixture()
    r={'necessidade_id':'need','rodadas':[{'pesquisa':{'candidatos':[c]}}]}
    assert N._aprovados(r)=={('a'*64,'good')}
    d['necessidade_id']='other'
    assert not N._aprovados(r)

def test_merge_preserves_only_bound_contiguous_geometry():
    sha='a'*64
    def option(start,rid):
        a={'sha256':sha,'width':1920,'height':1080}
        f={'modo':'relacao_observada','sha256_origem':sha,'inspecao':'Observação concreta do objeto visível nos quadros originais.',
           'pontos':[{'at':t,'fonte_s':start+t,'elementos':[{'nome':'objeto','bbox':[.44,.3,.55,.5]}]} for t in (0.,1.5,2.7)]}
        w={'revisao_id':rid,'source_in_seconds':start,'duracao_s':3.,'video_framing':f}
        return {'candidato':{'aquisicao':a,'decisao':{'revisao_id':rid}},'reserva':{'range':(start,start+3.),'_w':w}}
    a,b=option(0.,'a'),option(3.,'b')
    merged=P.enquadramento_mesclado([a,b],0.,6.)
    assert merged and [p['at'] for p in merged['pontos']]==[0.,1.5,2.7,3.,4.5,5.7]
    assert P.enquadramento_mesclado([a,option(3.1,'c')],0.,6.1) is None
    b['reserva']['_w'].pop('video_framing')
    assert P.enquadramento_mesclado([a,b],0.,6.) is None
