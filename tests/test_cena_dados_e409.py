"""E409 — data scene (ChatGPT component) wired into the canonical planner, and
whole-sentence cut of the preserved narration (no new voice)."""
import json
import hashlib
import subprocess
from pathlib import Path
import pytest
from src.v4.formatos import cena_dados_e409 as CD, asset_first_e405 as AF, corte_voz_e409 as CV, complemento_integral_e314 as E

Y = 'https://a.org/y';U = 'https://b.org/u'


def _case():
    fatos = [{'id': 'f1', 'descricao': 'Os aviões voam alto.', 'fonte': Y, 'curadoria_documental': {'fontes': [{'url': Y, 'ancoras': ['cruise A']}]}},
             {'id': 'f2', 'descricao': 'Mas tudo muda.', 'fonte': Y},
             {'id': 'f3', 'descricao': 'Aí, é preciso descer.', 'fonte': U, 'curadoria_documental': {'fontes': [{'url': U, 'ancoras': ['descend B']}]}},
             {'id': 'f4', 'descricao': 'E aí está o problema. O chão está acima disso. Descer pode não dar.', 'fonte': U}]
    return {'id': 'c', 'fatos': fatos, 'necessidades': [], 'chapters': [{'title': 'f1', 'speech': 'Os aviões voam alto.', 'needs': ['n1']}],
            'editorial_asset_first': {'schema': AF.VERSION, 'core_units': ['f1:1'], 'motion_units': [], 'subject_queries': ['x y'], 'complement_units': {}}}


def _cena(**kw):
    c = {'id': 'perfil', 'componente': 'altitude_comparison_e409', 'unidades': ['f2:1', 'f3:1', 'f4:1', 'f4:2', 'f4:3'],
         'valores': [{'exibido': True, 'fonte': Y, 'ancora': 'cruise A'}, {'exibido': True, 'fonte': U, 'ancora': 'descend B'}],
         'dados': {'publish': False, 'sources': [Y, U]}}
    c.update(kw);return c


def _reg(tmp, cena):
    p = tmp / 'reg.json'
    p.write_text(json.dumps({'schema': CD.SCHEMA, 'publicar': False, 'casos': {'c': [cena]}}))
    return p


def test_valores_exigem_ancora_curada_e_unidades_consecutivas():
    c = _case()
    CD.validar(c, _cena())
    with pytest.raises(ValueError, match='SEM-ANCORA'):
        CD.validar(c, _cena(valores=[{'exibido': True, 'fonte': Y, 'ancora': 'inventada'}]))
    with pytest.raises(ValueError, match='CONSECUTIVAS'):
        CD.validar(c, _cena(unidades=['f1:1', 'f3:1', 'f4:1', 'f4:2', 'f4:3']))


def test_aplicar_materializa_obrigacoes_reaproveita_complemento_e_e_idempotente(tmp_path):
    c = _case()
    tri = [{'id': 'n1', 'necessidade': 'registro', 'fatos': ['f1'], 'mostrar': 'm'},
           {'id': 'nx', 'necessidade': 'lacuna_explicativa', 'fatos': ['f4'], 'mostrar': 'comparar', 'lacuna': 'l'}]
    c['editorial_asset_first']['complement_units'] = {'nx': 'f4:2'}
    c['chapters'].append({'title': 'f4', 'speech': '', 'needs': ['nx']})
    rep = {'publish': False, 'case': c, 'triagem': tri, 'cobertura': [{'necessidade_id': 'n1', 'estado': 'X'}, {'necessidade_id': 'nx', 'estado': 'LACUNA_PENDENTE'}]}
    reg = _reg(tmp_path, _cena())
    r = CD.aplicar(rep, reg)
    viz = r['cenas_dados_e409'][0]['necessidades']
    assert viz['f4:2'] == 'nx' and len(set(viz.values())) == 5
    by = {n['id']: n for n in r['triagem']}
    assert all(by[i]['cena_dados_e409']['cena'] == 'perfil' for i in viz.values())
    assert r['case']['editorial_asset_first']['complement_units'][viz['f3:1']] == 'f3:1'
    assert rep['triagem'] == tri and 'cenas_dados_e409' not in rep          # input untouched
    r2 = CD.aplicar(r, reg)
    assert len(r2['triagem']) == len(r['triagem']) and len(r2['cobertura']) == len(r['cobertura'])


def test_opcao_e_elastica_dentro_do_limite_jl_e_exige_palavras_medidas(tmp_path, monkeypatch):
    c = _case();reg = _reg(tmp_path, _cena())
    rep = CD.aplicar({'publish': False, 'case': c, 'triagem': [], 'cobertura': []}, reg)
    n = next(x for x in rep['triagem'] if x['cena_dados_e409']['unidade'] == 'f3:1')
    assert CD.opcao(n, rep) is None                                          # no measured narration
    from src.v4.formatos import duracoes_medidas_e407 as DM
    m = tmp_path / 'dm.json'
    m.write_text(json.dumps({'schema': DM.SCHEMA, 'medicao': 'PALAVRAS_MEDIDAS', 'por_texto': {DM.chave('Aí, é preciso descer.'): 2.0}}))
    monkeypatch.setenv(DM.ENV, str(m));DM._CACHE.clear()
    o = CD.opcao(n, rep)
    assert o['kind'] == 'animation_clip' and round(o['cap'] * 30) == 96 and round(o['min'] * 30) == 24 and o['cena_dados']['quadros_medidos'] == 60


def test_origem_deterministica_so_vale_para_o_prefixo_com_recibo():
    v = {'schema': CD.SCHEMA, 'publicar': False, 'origem_tempos': 'PALAVRAS_MEDIDAS', 'valores': [{'a': 1}], 'tecnica': {}}
    ok = {'renderer': CD.PREFIXO + 'abc', 'origem': CD.ORIGEM, 'verificacao_dados': v,
          'revisao_id': hashlib.sha256(CD._canon(v).encode()).hexdigest()}
    assert E._origem_valida(ok)
    assert not E._origem_valida({**ok, 'revisao_id': 'x'})
    assert not E._origem_valida({**ok, 'renderer': 'native_e405_abc'})
    # a data-scene renderer can never claim a human or prior-style origin
    assert not E._origem_valida({**ok, 'origem': 'CURADORIA_HUMANA'})
    bloq = {**v, 'tecnica': {'bloqueio_tecnico': 'E405-NATIVE-EMPTY-OR-STATIC'}}
    assert not CD.verificacao_valida({**ok, 'verificacao_dados': bloq, 'revisao_id': hashlib.sha256(CD._canon(bloq).encode()).hexdigest()})


def test_corte_de_voz_so_remove_frases_inteiras_medidas(tmp_path, monkeypatch):
    from src import voz
    from src.v4.formatos import duracoes_medidas_e407 as DM
    c = {'fatos': [{'id': 'f1', 'descricao': 'Um dois três quatro. Cinco seis sete oito.', 'fonte': Y},
                   {'id': 'f2', 'descricao': 'Nove dez onze doze.', 'fonte': Y}],
         'editorial_asset_first': {'schema': AF.VERSION, 'core_units': ['f1:1'], 'motion_units': [], 'subject_queries': ['x y']}}
    m = tmp_path / 'dm.json'
    m.write_text(json.dumps({'schema': DM.SCHEMA, 'medicao': 'PALAVRAS_MEDIDAS', 'por_texto': {DM.chave(t): 2.0 for t in
        ('Um dois três quatro.', 'Cinco seis sete oito.', 'Nove dez onze doze.')}}))
    monkeypatch.setenv(DM.ENV, str(m));DM._CACHE.clear()
    frases, rem, ordem = CV.roteiro_gravado(c, ['Um dois três quatro.', 'Nove dez onze doze.'])
    assert rem == [1] and ordem == ['f1:1', 'f1:2', 'f2:1']
    assert CV.roteiro_gravado(c, ['Um dois três quatro. Cinco seis sete oito.', 'Nove dez onze doze.']) is None
    # audio: 6 s of tone, words 0.5 s each, sentences at 0, 2, 4 s
    root = tmp_path / 'stage';(root / 'voz-preservada').mkdir(parents=True)
    wav = root / 'voz-preservada' / 'narracao48k-raw.wav'
    subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'sine=f=440:d=6', '-ar', '48000', str(wav)], check=True)
    pal = [{'w': w, 'start': i * .5, 'end': i * .5 + .4} for i, w in enumerate('um dois três quatro cinco seis sete oito nove dez onze doze'.split())]
    monkeypatch.setattr(voz, '_medidor_aceito', lambda m: True)
    voz.gravar_medicao(root / 'voz-preservada' / 'narracao-palavras-medidas.json', wav, pal, 'TESTE')
    (root / 'revisao.json').write_text(json.dumps({'case': c}))
    novo = CV.cortar(root, c, ['Um dois três quatro.', 'Nove dez onze doze.'])
    info = json.loads((novo.parent / 'corte-e409.json').read_text())
    assert info['unidades_removidas'] == ['f1:2'] and info['tts'] is False
    a, b = info['cortes_s'][0]
    assert abs(a - 2.0) < .05 and abs(b - 4.0) < .05      # measured sentence starts (aligner granularity)
    assert abs(voz._duracao(novo) - (6.0 - (b - a))) < .05
    pw = json.loads((novo.parent / 'narracao-palavras-medidas.json').read_text())['palavras']
    assert [p['w'] for p in pw] == 'um dois três quatro nove dez onze doze'.split() and abs(pw[4]['start'] - (4.0 - (b - a))) < 1e-3
