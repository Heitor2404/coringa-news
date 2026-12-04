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
