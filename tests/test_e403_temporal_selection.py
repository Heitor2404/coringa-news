"""Known-cut rejection across live selection, replay and director interval gate."""
from src.v4.formatos import amostragem_documental as A

def scan():
    return {'modo':'continuo','fps':4,'maior_lacuna_s':.25,'planos':[[0,4],[4,10]],'tempos_cortes':[4],'transicoes':[]}

def row(start,span=2):
    return {'inicio_s':start,'duracao_s':span,'diagnostico':{'quadros_grafismo_suspeito':0},'contraste_min':20,'mudanca_px':10,'pares_alterados':2}

def test_cut_and_safe_interval():
    v=scan()
    assert A.continuidade_janela(v,3,2)['estado']=='CORTE_OU_TRANSICAO'
    assert A.continuidade_janela(v,5,2)['estado']=='SEM_CORTE_DETECTADO'
    assert A.continuidade_janela(v,4.05,2)['estado']=='CORTE_OU_TRANSICAO'
    assert A.continuidade_janela(v,9,2)['estado']=='FORA_PLANO'

def test_sparse_and_legacy_not_proof():
    v={**scan(),'modo':'ancoras'}
    assert A.continuidade_janela(v,5,2)['estado']=='NAO_VERIFICADA'
    assert A.continuidade_janela(None,5,2)['prova_semantica'] is False
    assert not A.janela_acao_admissivel({'varredura_local':v},3,2)

def test_motion_filter_and_cached_retry():
    e={'duracao_origem_s':10,'varredura_local':scan(),'janelas':[row(3),row(5)]}
    assert [r['inicio_s'] for r in A.selecionar(e,priorizar_movimento=True)]==[5]
    assert len(A.selecionar(e,priorizar_movimento=False))==2
    assert not A.ha_janelas_promissoras(e,{5},priorizar_movimento=True,gratuitas={3})

def test_inferred_and_transition():
    v={**scan(),'tempos_cortes':[],'planos':[[0,10]],'pares':[{'t':4,'corte':False,'corte_inferido':True}]}
    assert A.continuidade_janela(v,3,2)['estado']=='CORTE_OU_TRANSICAO'
    v={**v,'pares':[],'transicoes':[[4,4.5]]}
    assert A.continuidade_janela(v,3,2)['estado']=='CORTE_OU_TRANSICAO'
