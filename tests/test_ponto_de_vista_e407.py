import pytest
from src.v4 import evidencia_contexto_e407 as E
from src.v4.formatos import diretor_visual_e202 as D, revisao_documental as R

POV = {'plataforma': 'avião', 'termos_fonte': ['plane', 'aircraft', 'flight']}
N = {'id': 'n1', 'necessidade': 'registro', 'papel_visual': 'acao', 'mostrar': 'Ver | Frase factual: Um avião consegue voar acima do Himalaia. | Exigir evidência direta.'}


def test_acao_bloqueia_contexto_sem_ponto_de_vista_e_libera_com_ele():
    assert not E.aceita_contexto(N)
    assert E.aceita_contexto({**N, 'ponto_de_vista': POV})
    assert not E.aceita_contexto({**N, 'ponto_de_vista': POV, 'necessidade': 'territorio'})


def test_procedencia_vem_do_texto_da_fonte_nunca_dos_pixels():
    n = {**N, 'ponto_de_vista': POV}
    assert E.procedencia_ponto_de_vista(n, {'titulo': 'Mount Everest from a plane'})
    assert E.procedencia_ponto_de_vista(n, {'descricao': 'as seen from an A320 aircraft'})
    assert not E.procedencia_ponto_de_vista(n, {'titulo': 'Himalaya timelapse from a hill'})
    assert not E.procedencia_ponto_de_vista(n, {'titulo': 'planetary airplanes'})  # whole word only
    assert E.procedencia_ponto_de_vista(N, {'titulo': 'qualquer'})


def test_triagem_valida_ponto_de_vista_e_referencias_de_foto():
    fatos = [{'id': 'f1', 'descricao': 'x', 'fonte': 'https://a.b/c'}]
    base = {'id': 'n1', 'fatos': ['f1'], 'sujeito': 'Himalaia', 'mostrar': 'Mostrar o Himalaia', 'necessidade': 'registro',
            'evidencia_visual': 'movimento', 'papel_visual': 'acao', 'preferencia_midia': 'video_preferencial', 'consultas_en': ['a b', 'c d']}
    t = D.triagem_documental([{**base, 'ponto_de_vista': POV, 'referencias_fotos_commons': ['File:A b.jpg']}], fatos, biblioteca={}, progressivo=True)
    assert t[0]['ponto_de_vista'] == POV and t[0]['referencias_fotos_commons'] == ['File:A b.jpg']
    with pytest.raises(ValueError, match='PONTO-DE-VISTA'):
        D.triagem_documental([{**base, 'ponto_de_vista': {'plataforma': 'avião'}}], fatos, biblioteca={}, progressivo=True)
    with pytest.raises(ValueError, match='FOTOS-COMMONS'):
        D.triagem_documental([{**base, 'referencias_fotos_commons': ['File:x.webm']}], fatos, biblioteca={}, progressivo=True)


def test_admissao_descarta_pista_sem_procedencia():
    from src.v4 import aquisicao_dirigida_e405 as AQ
    n = {**N, 'ponto_de_vista': POV}
    assert AQ._procedencia_pov(n, {'titulo': 'Everest from a plane'})
    assert not AQ._procedencia_pov(n, {'titulo': 'Everest base camp'})


def test_decisao_de_contexto_exige_procedencia():
    import hashlib
    sha = hashlib.sha256(b'x').hexdigest()
    n = {**N, 'ponto_de_vista': POV, 'evidencia_visual': 'estatica', 'sujeito': 'Himalaia'}
    rev = {'sha256_origem': sha, 'necessidade_id': 'n1', 'revisao_id': 'r', 'aceita_contexto': True,
           'resposta': {'veredito': 'contexto', 'natureza_visual': 'registro_compativel', 'sujeito_visivel': True, 'inspecao': 'x' * 40}}
    bom = {'aquisicao': {'sha256': sha}, 'titulo': 'Himalaya from a plane'}
    ruim = {'aquisicao': {'sha256': sha}, 'titulo': 'Himalaya from a ridge'}
    a = R.decidir(n, bom, rev, tipo='foto'); b = R.decidir(n, ruim, rev, tipo='foto')
    # E408/E409: a platform alone names no referent (an on-board view of any
    # suburb would pass, §840); without the specific editorial verdict the
    # receipt stays insufficient. With declared place terms in the source text,
    # the view is the referent (E409, test_contexto_referente_e409).
    assert a['estado'] == 'INSUFICIENTE' and a['motivo'] == 'E408-CONTEXTO-EDITORIAL-SEM-PROVA'
    nl = {**n, 'ponto_de_vista': {**POV, 'termos_local': ['Himalaya']}}
    a = R.decidir(nl, bom, rev, tipo='foto')
    assert a['estado'] == 'PERTINENTE_PRIVADO' and a['grau_evidencia'] == 'contexto'
    assert b['estado'] != 'PERTINENTE_PRIVADO' and b['motivo'] == 'PONTO_DE_VISTA_SEM_PROCEDENCIA'


def test_lacuna_explicativa_nunca_aceita_contexto():
    assert not E.aceita_contexto({'necessidade': 'lacuna_explicativa', 'papel_visual': 'comparacao', 'mostrar': 'Comparar altitudes'})


def test_termos_local_exigem_o_lugar_no_texto_da_fonte():
    n = {**N, 'ponto_de_vista': {**POV, 'termos_local': ['Himalaya', 'Everest']}}
    assert E.procedencia_ponto_de_vista(n, {'titulo': 'Mount Everest from a plane'})
    assert not E.procedencia_ponto_de_vista(n, {'titulo': 'Airplane flying over the Alps'})
