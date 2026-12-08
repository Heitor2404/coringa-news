"""§739: real brief/native boundary and atomic admission regressions."""
from copy import deepcopy
import json
from pathlib import Path
import pytest
from src.v4.formatos import asset_first_e405 as A
from src.v4 import aquisicao_dirigida_e405 as AQ
from src.v4.formatos.diretor_visual_e202 import triagem_documental

@pytest.mark.parametrize('cid',['estuario','hidro_reversivel','jubartes'])
def test_brief_original_preservado_com_necessidades_dinamicas(cid):
    spec=json.loads((Path(__file__).resolve().parents[1]/'benchmarks/e405/validacao_integral_nova.json').read_text())
    base=next(c for c in spec['cases'] if c['id']==cid)
    case=deepcopy(base)
    tri=triagem_documental(case['necessidades'],case['fatos'],biblioteca={},progressivo=True)
    for n in tri:n['exigir_evidencia_direta']=True
    A.bind_director_scope(case,tri)
    assert A.necessidades_dinamicas(case,tri)
    rep={'case':case,'triagem':tri}
    A.validar_derivacao(base,rep)
    for key,value in [('tema','Outro tema'),('fatos',[])]:
        bad=deepcopy(rep);bad['case'][key]=value
        with pytest.raises(ValueError,match='E405-DERIVACAO'):A.validar_derivacao(base,bad)

def test_proposta_redundante_nao_polui_triagem_nem_politica():
    case={'id':'x','tema':'Baleias','fatos':[{'id':'f','descricao':'Baleias nadam. Baleias fecham cardumes por baixo.','fonte':'https://example.org'}],
          'necessidades':[],'chapters':[], 'editorial_asset_first':{'schema':A.VERSION,'core_units':['f:1'],'motion_units':[],'subject_queries':['whales'],'review_units':{}}}
    tri=[]
    A.necessidades_dinamicas(case,tri)
    cand={'fonte':'commons','source_id':'v','tipo':'video','aquisicao':{'sha256':'c'*64},'revisao':{'inspecao':'Baleias fecham cardumes por baixo.'}}
    amb=AQ.Ambiente(local=lambda n:[],inspecionar=lambda c,n:{},planejar=lambda s:({},{}),pode_continuar=lambda:True,
                   observar=lambda n,c,cob:A.propostas_por_observacao(case,tri,n,c,cobertas=cob,registrar=False))
    d=AQ.DiretorAquisicao(case,tri,amb)
    d.S['dyn-f-2']['fila'].append(cand)
    d._propor(d.S['dyn-f-1'],cand,'REJEITADA')
    assert set(d.S)=={n['id'] for n in tri}=={'dyn-f-1','dyn-f-2'}
    assert set(case['editorial_asset_first']['review_units'])==set(d.S)
    assert len(d.snapshot()['cobertura'])==2
    assert any(x['acao']=='PROPOSTA_REDUNDANTE_IGNORADA' for x in d.log)


def test_diretor_nao_adquire_nem_delega_necessidade_factual_bloqueada():
    n={'id':'n','necessidade':'territorio','fatos':['f'],'sujeito':'rio','mostrar':'mapa','evidencia_visual':'contexto'}
    case={'chapters':[{'speech':'rio','needs':['n']}]}
    amb=AQ.Ambiente(local=lambda n:pytest.fail('busca indevida'),inspecionar=lambda c,n:pytest.fail('visão indevida'),
                   planejar=lambda s:({},{}),pode_continuar=lambda:True)
    d=AQ.DiretorAquisicao(case,[n],amb)
    d.S['n']['bloqueio_factual']=True
    assert d.lacunas()==[]
    assert d.snapshot()['cobertura'][0]['estado']=='LACUNA_PENDENTE'
    assert d.snapshot()['cobertura'][0]['bloqueio_factual'] is True


def test_recuperacao_prevoz_real_retorna_uma_vez_sem_repetir_voz(tmp_path):
    from src.v4 import rota_canonica_e405 as R
    def put(name,data):R._w(tmp_path/name,data)
    put('operacao.json',{'spec_sha256':'a'*64})
    put('integral.json',{'pronto_para_tts':False,'pronto_para_render_privado':False})
    put('lacunas-recuperacao-e405.json',{'schema':'coringa.e405.recuperacao_lacunas.v1','publicar':False,'credito_cobertura':False,'necessidades_prioritarias':['n'],'tempo_faltante_s':40})
    put('revisao.json',{'triagem':[],'cobertura':[],'diretor_aquisicao':{'parada':'PROVEDOR_OU_TEMPO','contadores':{'pendentes_sem_revisao':5,'inspecoes':10,'aprovacoes':1}}})
    chamadas=[]
    def rodar(nome,e):
        chamadas.append(nome)
        assert e['CORINGA_ACQUISITION_ATTEMPT']=='e254-x-123-1-r1'
        if nome=='cobertura_midia':
            put('revisao.json',{'triagem':[{'id':'exp','necessidade':'lacuna_explicativa','proposta_dinamica':True}],'cobertura':[]})
        if nome=='roteiro_e_voz':
            put('integral.json',{'pronto_para_tts':True,'pronto_para_render_privado':True})
    env={'E405_CASE':'x','GITHUB_RUN_ID':'123','GITHUB_RUN_ATTEMPT':'1'}
    R.recuperar_prevoz_real(tmp_path,env,rodar=rodar)
    assert chamadas==['cobertura_midia','inventario_diretor','entregas_nativas','roteiro_e_voz']
    assert R._r(tmp_path/'recuperacao-prevoz-e405.json')['status']=='CONCLUIDA'
    R.recuperar_prevoz_real(tmp_path,env,rodar=rodar)
    assert len(chamadas)==4

def test_recuperacao_sem_ganho_nao_repete_complementos_ou_voz(tmp_path):
    from src.v4 import rota_canonica_e405 as R
    R._w(tmp_path/'operacao.json',{'spec_sha256':'a'*64})
    R._w(tmp_path/'integral.json',{'pronto_para_tts':False,'pronto_para_render_privado':False})
    R._w(tmp_path/'lacunas-recuperacao-e405.json',{'schema':'coringa.e405.recuperacao_lacunas.v1','publicar':False,'credito_cobertura':False,'necessidades_prioritarias':['n']})
    R._w(tmp_path/'revisao.json',{'triagem':[],'cobertura':[],'diretor_aquisicao':{'parada':'PROVEDOR_OU_TEMPO','contadores':{'pendentes_sem_revisao':5,'inspecoes':10,'aprovacoes':1}}})
    chamadas=[]
    R.recuperar_prevoz_real(tmp_path,{'E405_CASE':'x','GITHUB_RUN_ID':'123','GITHUB_RUN_ATTEMPT':'1'},rodar=lambda nome,e:chamadas.append(nome))
    assert chamadas==['cobertura_midia']
    assert R._r(tmp_path/'recuperacao-prevoz-e405.json')['status']=='SEM_GANHO_NOVO'


def test_e406_recuperacao_improdutiva_nao_e_repetida(tmp_path):
    """E406: a second full acquisition pass needs relevant pending work.
    Exhausted first pass, inspections without approvals, or gaps already routed
    to explanatory complements -> no second pass (no bytes, no vision)."""
    from src.v4 import rota_canonica_e405 as R
    base={'schema':'coringa.e405.recuperacao_lacunas.v1','publicar':False,'credito_cobertura':False,'necessidades_prioritarias':['n4_1'],'tempo_faltante_s':12}
    casos=[({'parada':None,'contadores':{'pendentes_sem_revisao':9}},None,'PRIMEIRA_PASSAGEM_SEM_PENDENCIAS_RELEVANTES'),
           ({'parada':'PROVEDOR_OU_TEMPO','contadores':{'pendentes_sem_revisao':0,'pendentes_sem_decodificar':0}},None,'PRIMEIRA_PASSAGEM_SEM_PENDENCIAS_RELEVANTES'),
           ({'parada':'PROVEDOR_OU_TEMPO','contadores':{'pendentes_sem_revisao':40,'inspecoes':84,'aprovacoes':0}},None,'ESTRATEGIA_IMPRODUTIVA_SEM_APROVACOES'),
           ({'parada':'PROVEDOR_OU_TEMPO','contadores':{'pendentes_sem_revisao':40,'inspecoes':30,'aprovacoes':3}},{'schema':'coringa.e406.complementos_derivados.v1','publicar':False,'credito_cobertura':False,'necessidades':[{'necessidade_origem':'n4_1'}]},'LACUNAS_ENCAMINHADAS_A_COMPLEMENTO_EXPLICATIVO')]
    for k,(diretor,derivados,motivo) in enumerate(casos):
        d=tmp_path/str(k);d.mkdir()
        R._w(d/'operacao.json',{'spec_sha256':'a'*64})
        R._w(d/'integral.json',{'pronto_para_tts':False,'pronto_para_render_privado':False})
        R._w(d/'lacunas-recuperacao-e405.json',base)
        R._w(d/'revisao.json',{'triagem':[],'cobertura':[],'diretor_aquisicao':diretor})
        if derivados:R._w(d/'complementos-derivados-e406.json',derivados)
        assert R.recuperar_prevoz_real(d,{'E405_CASE':'x','GITHUB_RUN_ID':'1','GITHUB_RUN_ATTEMPT':'1'},rodar=lambda *a:pytest.fail('passagem repetida'))is None
        m=R._r(d/'recuperacao-prevoz-e405.json')
        assert m['status']=='SEM_PERSPECTIVA_DE_GANHO' and m['motivo']==motivo
