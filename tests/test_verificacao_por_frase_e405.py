"""§737 B1 — fonte alternativa/verificação por frase, sem aceitar URL, trecho
não pertinente ou contradição. Fronteira HTTP simulada; nenhum documento real."""
from src.v4 import verificacao_factual_e405 as VF
from src.v4 import contratos_editoriais_e405 as CE

SAL = 'https://a.example.gov/sea-water'
CIRC = 'https://b.example.gov/circulation'
ALT = 'https://c.example.edu/salinity'
DOCS = {
    SAL: b'<p>Seawater contains about 35 grams of dissolved salts in each liter.</p>',
    CIRC: b'<p>Fresh river water floats on top of the heavier seawater in many estuaries.</p>',
    ALT: b'<p>On average ocean water holds 35 grams of dissolved salts per kilogram.</p>',
}
TXT = 'A água do mar contém sais dissolvidos. Em muitos estuários, a água mais salgada pode avançar por baixo da menos salgada.'


def _acervo(tmp_path, fora=()):
    def obter(url):
        if url in fora or url not in DOCS:
            raise OSError('HTTP 503')
        return DOCS[url], 'text/html', {'status': 200}
    return VF.AcervoDocumental(tmp_path, obter=obter)


def _fato(frases=True, alternativa=False):
    s = {'url': SAL, 'ancoras': ['grams of dissolved salts']}
    c = {'url': CIRC, 'ancoras': ['floats on top of the heavier seawater']}
    if frases:
        s['frases'], c['frases'] = [1], [2]
    if alternativa:
        s['alternativas'] = [{'url': ALT, 'ancoras': ['grams of dissolved salts']}]
    return {'id': 'f2', 'texto': TXT, 'fonte': CIRC,
            'curadoria_documental': {'texto_revisado': TXT, 'estado': 'REVISADA', 'fontes': [s, c]}}


def test_todas_as_fontes_disponiveis_verifica_o_fato_inteiro(tmp_path):
    v = VF.verificar_curadoria_rede(_fato(), _acervo(tmp_path))
    assert CE.sustentavel(v) and v['unidades_verificadas'] == []


def test_fonte_indisponivel_libera_apenas_a_frase_sustentada_por_outra(tmp_path):
    v = VF.verificar_curadoria_rede(_fato(), _acervo(tmp_path, fora={SAL}))
    assert not CE.sustentavel(v)
    assert v['estado_verificacao'] == 'VERIFICADA_PARCIALMENTE_POR_FRASE'
    assert v['unidades_verificadas'] == ['f2:2']
    assert v['evidencia_por_unidade']['f2:2'][0]['url'] == CIRC
    u = VF.unidades_sustentadas({'afirmacoes': [v]})
    assert set(u) == {'f2:2'} and u['f2:2'][1].startswith('Em muitos estuários')


def test_sem_declaracao_de_frases_o_contrato_conjunto_continua(tmp_path):
    v = VF.verificar_curadoria_rede(_fato(frases=False), _acervo(tmp_path, fora={SAL}))
    assert v['estado_verificacao'] == 'EVIDENCIA_INSUFICIENTE' and v['unidades_verificadas'] == []


def test_alternativa_independente_restaura_o_fato_inteiro(tmp_path):
    v = VF.verificar_curadoria_rede(_fato(alternativa=True), _acervo(tmp_path, fora={SAL}))
    assert CE.sustentavel(v)
    assert any(d.get('alternativa_de') == SAL for d in v['verificacao_documental']['documentos'])


def test_alternativa_do_mesmo_host_nao_e_independente(tmp_path):
    f = _fato(alternativa=True)
    f['curadoria_documental']['fontes'][0]['alternativas'] = [{'url': 'https://a.example.gov/outra', 'ancoras': ['grams of dissolved salts']}]
    v = VF.verificar_curadoria_rede(f, _acervo(tmp_path, fora={SAL}))
    assert not CE.sustentavel(v)
    assert any('ALTERNATIVA_NAO_INDEPENDENTE' in m for m in v['verificacao_documental']['motivos'])


def test_trecho_nao_pertinente_nao_vira_prova(tmp_path):
    f = _fato()
    f['curadoria_documental']['fontes'][1]['ancoras'] = ['salt wedge advances below']    # not in the document
    v = VF.verificar_curadoria_rede(f, _acervo(tmp_path, fora={SAL}))
    assert v['estado_verificacao'] == 'EVIDENCIA_INSUFICIENTE' and v['unidades_verificadas'] == []


def test_url_sozinha_nunca_verifica_e_frases_invalidas_bloqueiam(tmp_path):
    f = _fato()
    f['curadoria_documental']['fontes'][1]['frases'] = [3]
    v = VF.verificar_curadoria_rede(f, _acervo(tmp_path))
    assert not CE.sustentavel(v) and v['unidades_verificadas'] == []


def test_relatorio_e_fala_aceitam_so_a_frase_verificada():
    from src.v4.formatos import asset_first_e405 as A
    verif = {'afirmacoes': [{'id': 'f2', 'texto': TXT, 'estado_verificacao': 'VERIFICADA_PARCIALMENTE_POR_FRASE', 'unidades_verificadas': ['f2:2']}]}
    tri = [{'id': 'n1', 'necessidade': 'registro', 'fatos': ['f2']}, {'id': 'n2', 'necessidade': 'registro', 'fatos': ['f2']}]
    case = {'tema': 'T', 'fatos': [{'id': 'f2', 'descricao': TXT, 'fonte': CIRC}],
            'chapters': [{'title': 'x', 'speech': TXT, 'needs': ['n1', 'n2']}], 'necessidades': tri}
    rep = {'case': case, 'triagem': tri, 'cobertura': [{'necessidade_id': 'n1'}, {'necessidade_id': 'n2'}],
           'asset_first': {'schema': A.VERSION, 'publish': False, 'options': [{'id': 'n1', 'unit': 'f2:1'}, {'id': 'n2', 'unit': 'f2:2'}]}}
    r, c, diag = VF.restringir_relatorio(rep, verif)
    assert [o['id'] for o in r['asset_first']['options']] == ['n2']
    assert diag['unidades_parciais_verificadas'] == ['f2:2'] and not diag['roteiro_vazio']
    frase2 = TXT.split('. ', 1)[1]
    ok = {'chapters': [{'speech': frase2, 'needs': ['n2'], 'claims': [{'unit': 'f2:2', 'text': frase2, 'needs': ['n2']}]}]}
    assert VF.fala_verificada(ok, r, verif) == []
    frase1 = TXT.split('. ', 1)[0] + '.'
    ruim = {'chapters': [{'speech': frase1, 'needs': ['n2'], 'claims': [{'unit': 'f2:1', 'text': frase1, 'needs': ['n2']}]}]}
    assert VF.fala_verificada(ruim, r, verif)
    sem_claims = {'chapters': [{'speech': frase2, 'needs': ['n2']}]}
    assert VF.fala_verificada(sem_claims, r, verif), 'fato parcial sem vínculo por frase não pode ser narrado'
