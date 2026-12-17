"""Independent E414 guard: malformed aliases must not promote visual evidence."""
import pytest
from src.v4.formatos import especificidade_movimento_e331 as M

@pytest.mark.parametrize("bad",[None,False,42,[],{}, "parcial","DIRETA",""])
def test_alias_conflitante_invalido(bad):
    x={"estado":"direta","classe":bad,"referente":"Mar de Aral",
       "mudanca":"Redução visível da área alagada","referencia_estavel":"Linha de costa original"}
    assert M.avaliar({"correspondencia_acao":x})["estado"]=="FORMATO_INVALIDO"

def test_alias_duplicado_identico():
    x={"estado":"direta","classe":"direta","referente":"Mar de Aral",
       "mudanca":"Redução visível da área alagada","referencia_estavel":"Linha de costa original"}
    assert M.avaliar({"correspondencia_acao":x})["estado"]=="DIRETA_DECLARADA"
