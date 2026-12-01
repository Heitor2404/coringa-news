import pytest
from scripts.qa_e403_archive_review import license_from_receipt,compact_scan
from src.v4.formatos.amostragem_documental import continuidade_janela

def test_license_compatibility_no_inference():
    assert license_from_receipt({'license':'Public domain'})=='Public domain'
    assert license_from_receipt({'license_declared':'Public Domain','receipt':{'licenca_declarada':'Public Domain'}})=='Public Domain'
    for r in ({},{'license_declared':'Public Domain','receipt':{'licenca_declarada':'CC BY'}},{'license':''}):
        with pytest.raises(ValueError,match='ARCHIVE_LICENSE'):license_from_receipt(r)

def test_compact_scan_retains_cut_and_uncertainty():
    raw={'modo':'continuo','fps':4,'planos':[[0,4],[4,9]],'transicoes':[],'maior_lacuna_s':.25,'duracao_varrida_s':9,
         'pares':[{'t':4,'corte':True},{'t':6,'corte':False}]}
    packed=compact_scan(raw)
    assert continuidade_janela(packed,3,2)['estado']=='CORTE_OU_TRANSICAO'
    assert continuidade_janela(packed,5,2)['estado']=='SEM_CORTE_DETECTADO'
    assert continuidade_janela(packed,5,2)['prova_semantica'] is False
