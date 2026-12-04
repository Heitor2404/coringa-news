"""E405 4ª rodada — Tarefa C: verificação factual operacional.

Sem rede nesta sessão: os documentos são LOCAIS DE TESTE identificados como tais
(benchmarks/e405/verificacao_factual/LEIA-ME.md); a validação externa fica
pendente e é registrada em cada afirmação.
"""
import json
import shutil
import sys
from pathlib import Path

import pytest

from src.v4 import contratos_editoriais_e405 as CE, verificacao_factual_e405 as VF, rota_canonica_e405 as R

REPO = Path(__file__).resolve().parents[1]
DOCS = 'benchmarks/e405/verificacao_factual/'
URL_EST = 'https://oceanservice.noaa.gov/education/tutorial_estuaries/est01_whatis.html'
URL_HID = 'https://www.energy.gov/eere/water/pumped-storage-hydropower'
URL_JUB = 'https://www.fisheries.noaa.gov/species/humpback-whale'
LOCAIS = {URL_EST: DOCS + 'estuario_teste.txt', URL_HID: DOCS + 'hidreletrica_reversivel_teste.txt', URL_JUB: DOCS + 'jubartes_teste.txt'}


def afirmacoes():
    return [
        # geografia
        {'id': 'g1', 'texto': 'No estuário, a água doce dos rios se mistura com a água salgada do oceano.', 'fonte': URL_EST,
         'ancoras': ['fresh water from rivers', 'salt water from the ocean', 'estuary']},
        {'id': 'g2', 'texto': 'Essa mistura de água doce e salgada é chamada de água salobra.', 'fonte': URL_EST, 'ancoras': ['brackish water']},
        {'id': 'g3', 'texto': 'Os estuários são os ecossistemas mais antigos da Terra.', 'fonte': URL_EST, 'ancoras': ['oldest ecosystems']},
        # engenharia
        {'id': 'e1', 'texto': 'Quando a demanda é baixa, a usina bombeia água para o reservatório de cima.', 'fonte': URL_HID,
         'ancoras': ['demand is low', 'pumps water', 'upper reservoir']},
        {'id': 'e2', 'texto': 'Quando a demanda sobe, a água desce pelas turbinas e gera eletricidade.', 'fonte': URL_HID,
         'ancoras': ['demand is high', 'turbines', 'generate electricity']},
        {'id': 'e3', 'texto': 'A usina reversível funciona sem nenhuma turbina.', 'fonte': URL_HID, 'ancoras': ['without turbines']},
        # biologia animal
        {'id': 'b1', 'texto': 'Algumas jubartes soltam bolhas em círculo para formar uma rede que concentra peixes.', 'fonte': URL_JUB,
         'ancoras': ['bubbles in a circle', 'bubble net', 'small fish']},
        {'id': 'b2', 'texto': 'Uma jubarte adulta chega a 30 metros de comprimento.', 'fonte': URL_JUB, 'ancoras': ['30 meters', 'humpback whales']},
        {'id': 'b3', 'texto': 'As jubartes vivem só em rios.', 'fonte': 'https://example.invalid/sem-documento', 'ancoras': ['rivers']},
        {'id': 'b4', 'texto': 'As jubartes migram entre áreas de alimentação e de reprodução.', 'fonte': URL_JUB},
    ]


def test_tres_temas_documentos_estados_explicitos_e_reuso(tmp_path):
    ac = VF.AcervoDocumental(tmp_path, locais=LOCAIS, repo=REPO)
    out = {a['id']: a for a in VF.pesquisar(afirmacoes(), ac)}
    est = {k: v['estado_verificacao'] for k, v in out.items()}
    assert est == {'g1': CE.VERIFICADA, 'g2': CE.VERIFICADA, 'g3': 'EVIDENCIA_INSUFICIENTE',
                   'e1': CE.VERIFICADA, 'e2': CE.VERIFICADA, 'e3': 'EVIDENCIA_INSUFICIENTE',
                   'b1': CE.VERIFICADA, 'b2': 'CONTRADITADA', 'b3': 'DOCUMENTO_INDISPONIVEL', 'b4': 'EVIDENCIA_INSUFICIENTE'}
    # documento obtido UMA vez por fonte e reaproveitado pelas outras afirmações
    assert ac.cont['locais'] == 3 and ac.cont['reutilizados'] == 6 and ac.cont['indisponiveis'] == 1
    g1 = out['g1']
    ev = g1['evidencia_documental'][0]
    # origem, hash, trecho relevante e contexto preservados; documento local identificado
    assert ev['origem'] == 'DOCUMENTO_LOCAL_IDENTIFICADO' and len(ev['sha256']) == 64 and 'fresh water from rivers' in ev['trecho']
    assert ev['contexto'] and g1['validacao_externa'] == 'PENDENTE'
    assert CE.verificar_afirmacao(g1, raiz=tmp_path)['estado_verificacao'] == CE.VERIFICADA   # contrato documental existente
    # documental x semântica são registradas separadamente
    assert g1['verificacao_semantica']['estado'] == 'SUSTENTA' and g1['verificacao_documental']['estado'] == CE.VERIFICADA
    # contradição explícita com o valor da fonte
    b2 = out['b2']
    assert b2['contradicoes'] and b2['contradicoes'][0]['conflitos'][0]['motivo'] == 'VALOR_DIVERGENTE' and not b2['evidencia_documental']
    # valor dentro da faixa declarada pela fonte não é contradição
    dentro = VF.pesquisar([{'id': 'b5', 'texto': 'Uma jubarte adulta pode ter 14 metros.', 'fonte': URL_JUB, 'ancoras': ['14 meters']}], ac)[0]
    assert dentro['estado_verificacao'] != 'CONTRADITADA'
    # URL com documento e trecho existentes, mas sem âncoras declaradas: NÃO verificada
    assert out['b4']['verificacao_semantica']['estado'] == 'NAO_AVALIADA'
    # uma nova execução reaproveita os documentos (índice persistido)
    ac2 = VF.AcervoDocumental(tmp_path, locais=LOCAIS, repo=REPO)
    VF.pesquisar(afirmacoes()[:3], ac2)
    assert ac2.cont['locais'] == 0 and ac2.cont['reutilizados'] == 3


def test_trecho_existente_nao_basta_e_url_nao_e_evidencia(tmp_path):
    ac = VF.AcervoDocumental(tmp_path, locais=LOCAIS, repo=REPO)
    parcial = {'id': 'p', 'texto': 'A maré traz água salgada e também peixes de rio.', 'fonte': URL_EST,
               'ancoras': ['salt water into the estuary', 'river fish']}
    v = VF.pesquisar([parcial], ac)[0]
    assert v['estado_verificacao'] == 'EVIDENCIA_INSUFICIENTE' and v['verificacao_semantica']['estado'] == 'PARCIAL'
    assert v['verificacao_documental']['documentos'][0]['trechos']        # o trecho existe no documento...
    assert not CE.sustentavel(v)                                           # ...e mesmo assim não é fato verificado
    sem_doc = VF.pesquisar([{'id': 'u', 'texto': 'Afirmação qualquer com fonte.', 'fonte': 'https://example.org/x', 'ancoras': ['x']}],
                           VF.AcervoDocumental(tmp_path / 'b', repo=REPO))[0]
    assert sem_doc['estado_verificacao'] == 'DOCUMENTO_INDISPONIVEL' and 'SEM_ACESSO_A_REDE' in sem_doc['verificacao_documental']['documentos'][0]['motivo']


def test_documento_adulterado_nao_e_reutilizado(tmp_path):
    ac = VF.AcervoDocumental(tmp_path, locais=LOCAIS, repo=REPO)
    v = VF.pesquisar(afirmacoes()[:1], ac)[0]
    doc = tmp_path / v['evidencia_documental'][0]['documento']
    doc.write_text(doc.read_text().replace('fresh water', 'cold water'))
    assert CE.verificar_afirmacao(v, raiz=tmp_path)['estado_verificacao'] == 'EVIDENCIA_NAO_CONFERE'


@pytest.fixture
def stage(tmp_path, monkeypatch):
    """The film bridge accepts originals only under stage_documental/ (like E254)."""
    monkeypatch.chdir(REPO)
    # These files are ignored by git. Generate them here rather than relying
    # on a different test module having run first in the full suite.
    from scripts.midia_sintetica_casos_e405 import gerar
    gerar()
    rel = Path('stage_documental') / ('teste-fatos-' + tmp_path.name)
    shutil.rmtree(REPO / rel, ignore_errors=True)
    yield rel
    shutil.rmtree(REPO / rel, ignore_errors=True)


def _caso_jubartes(tmp_path, *, essencial_contraditada=False):
    c = json.loads((REPO / 'benchmarks/e405/casos_contrastantes/caso_c_biologia.json').read_text())
    p = c['pautas'][0]
    for a in p['afirmacoes']:
        a.pop('evidencia_documental', None)
        a['fontes_documentais'] = [URL_JUB]
    p['afirmacoes'][0]['ancoras'] = ['bubbles in a circle', 'bubble net', 'small fish']
    p['afirmacoes'][1]['ancoras'] = ['filter their food', 'instead of chewing']
    if essencial_contraditada:
        p['afirmacoes'][0]['texto'] = 'Uma jubarte adulta chega a 30 metros de comprimento.'
        p['afirmacoes'][0]['ancoras'] = ['30 meters']
    else:
        # the non-essential claim gets a value that the document contradicts
        p['afirmacoes'][1]['texto'] = 'As jubartes adultas chegam a 30 metros e filtram a comida da água.'
        p['afirmacoes'][1]['ancoras'] = ['30 meters', 'filter their food']
    c['documentos_locais'] = LOCAIS
    path = tmp_path / 'caso.json'
    path.write_text(json.dumps(c, ensure_ascii=False))
    return path, c


def test_rota_mantem_sustentadas_remove_contradita_e_reconstroi_roteiro(tmp_path, stage):
    caso, c = _caso_jubartes(tmp_path)
    raiz = stage
    o = R.executar(raiz, R.PerfilOffline(caso, renderizar=False), ate='roteiro')
    af = json.loads((raiz / 'afirmacoes.json').read_text())['resumo']['jubartes']
    assert af == {'j1': CE.VERIFICADA, 'j2': 'CONTRADITADA'}
    direcao = json.loads((raiz / 'direcao.json').read_text())
    assert direcao['afirmacoes_mantidas'] == ['j1'] and direcao['afirmacoes_removidas'][0]['afirmacao'] == 'j2'
    rot = json.loads((raiz / 'roteiro.json').read_text())
    assert rot['tema'] == c['pautas'][0]['tema']                               # tema preservado
    falas = ' '.join(ch['fala'] for ch in rot['capitulos'])
    assert falas == c['pautas'][0]['afirmacoes'][0]['texto']                    # nada inventado, só o sustentado
    assert all(a == ['j1'] for a in (ch['afirmacoes'] for ch in rot['capitulos']))
    # a afirmação removida nunca alimentou a seleção visual
    case = json.loads((raiz / 'case-final.json').read_text())
    assert all(cl['unit'] == 'j1' for ch in case['chapters'] for cl in ch['claims'])


def test_afirmacao_essencial_sem_sustentacao_para_a_pauta_sem_trocar_de_tema(tmp_path, stage):
    caso, c = _caso_jubartes(tmp_path, essencial_contraditada=True)
    raiz = stage
    with pytest.raises(RuntimeError, match='E405-ROTA-PAUTA-INVIAVEL') as e:
        R.executar(raiz, R.PerfilOffline(caso, renderizar=False), ate='roteiro')
    assert '"afirmacao": "j1"' in str(e.value) and 'CONTRADITADA' in str(e.value)
    assert not (raiz / 'roteiro.json').exists()


def test_rota_real_verifica_documentos_e_e254_so_narra_fatos_verificados(tmp_path, monkeypatch):
    raiz = tmp_path
    rev = {'publish': False,
           'case': {'id': 'x', 'tema': 'Estuário', 'documentos_locais': LOCAIS,
                    'fatos': [{'id': 'f1', 'descricao': afirmacoes()[0]['texto'], 'fonte': URL_EST, 'ancoras': afirmacoes()[0]['ancoras']},
                              {'id': 'f2', 'descricao': 'Os estuários são os ecossistemas mais antigos da Terra.', 'fonte': URL_EST, 'ancoras': ['oldest ecosystems']}],
                    'chapters': [{'title': 'A', 'speech': afirmacoes()[0]['texto'], 'needs': ['n1']},
                                 {'title': 'B', 'speech': 'Os estuários são os ecossistemas mais antigos da Terra.', 'needs': ['n2']}]},
           'triagem': [{'id': 'n1', 'fatos': ['f1'], 'necessidade': 'registro', 'evidencia_visual': 'estatica'},
                       {'id': 'n2', 'fatos': ['f2'], 'necessidade': 'registro', 'evidencia_visual': 'estatica'}],
           'cobertura': [{'necessidade_id': 'n1', 'estado': 'LACUNA_PENDENTE'}, {'necessidade_id': 'n2', 'estado': 'LACUNA_PENDENTE'}]}
    R._w(raiz / 'revisao.json', rev)
    chamadas = []
    R.ingerir_revisao_real(raiz, obter_documento=lambda url: chamadas.append(url) or (_ for _ in ()).throw(OSError('sem rede')))
    vf = json.loads((raiz / 'verificacao-factual.json').read_text())
    est = {a['id']: a['estado_verificacao'] for a in vf['afirmacoes']}
    assert est == {'f1': CE.VERIFICADA, 'f2': 'EVIDENCIA_INSUFICIENTE'} and not vf['todas_verificadas']
    assert chamadas == []                                                     # documento local declarado: sem rede
    rep, case, diag = VF.restringir_relatorio(rev, vf)
    assert [ch['title'] for ch in case['chapters']] == ['A'] and diag['tema_preservado'] == 'Estuário' and diag['texto_reescrito'] is False
    assert [n['id'] for n in rep['triagem']] == ['n1'] and [r['necessidade_id'] for r in rep['cobertura']] == ['n1']
    # E254 real: sem nenhuma afirmação verificada não há TTS
    vf_vazio = {**vf, 'afirmacoes': [{**a, 'estado_verificacao': 'DOCUMENTO_INDISPONIVEL'} for a in vf['afirmacoes']]}
    R._w(raiz / 'verificacao-factual.json', vf_vazio)
    from scripts import qa_documentario_integral_e254 as E254
    from src import voz
    monkeypatch.setattr(voz, 'narrar', lambda *a, **k: pytest.fail('TTS chamada com fatos não verificados'))
    monkeypatch.setenv('CORINGA_E405_CANONICAL', '1')
    monkeypatch.setattr(sys, 'argv', ['e254', str(raiz)])
    E254.main()
    integral = json.loads((raiz / 'integral.json').read_text())
    assert integral['motivo'] == 'E405-SEM-AFIRMACOES-VERIFICADAS' and integral['pronto_para_tts'] is False


def test_ancoras_nao_autorizam_generalizacao_de_algumas_para_todas():
    fonte = 'Some humpback whales use bubble nets.'
    for texto in ('Todas as jubartes usam redes de bolhas.', 'As jubartes usam redes de bolhas.'):
        r = VF.avaliar_semantica({'texto': texto, 'ancoras': ['humpback whales', 'bubble nets']}, fonte)
        assert r['estado'] != 'SUSTENTA'
        assert r['motivo'] == 'ESCOPO_NAO_SUSTENTADO'
    assert VF.avaliar_semantica({'texto': 'Algumas jubartes usam redes de bolhas.', 'ancoras': ['humpback whales', 'bubble nets']}, fonte)['estado'] == 'SUSTENTA'


def test_curadoria_rede_exige_texto_exato_todas_ancoras_e_documento_real(tmp_path):
    url = 'https://example.org/documento'
    texto = 'Algumas baleias usam bolhas. O comportamento varia por população.'
    raw = b'Some whales use bubbles. The behavior varies by population.'
    ac = VF.AcervoDocumental(tmp_path, obter=lambda u:(raw,'text/plain',{'status':200}))
    a = {'id':'f','texto':texto,'fonte':url,'curadoria_documental':{'texto_revisado':texto,'estado':'REVISADA',
         'fontes':[{'url':url,'ancoras':['Some whales use bubbles','varies by population']}]}}
    assert VF.pesquisar([a],ac)[0]['estado_verificacao'] == CE.VERIFICADA
    assert VF.pesquisar([{**a,'texto':'Todas as baleias usam bolhas.'}],ac)[0]['estado_verificacao'] != CE.VERIFICADA
    a['curadoria_documental']['fontes'][0]['ancoras'].append('all whales use bubbles')
    assert VF.pesquisar([a],ac)[0]['estado_verificacao'] != CE.VERIFICADA


def test_curadoria_proposta_nao_aprova_fato(tmp_path):
    url='https://example.org/a'
    ac=VF.AcervoDocumental(tmp_path,obter=lambda u:(b'Some whales use bubbles.','text/plain',{}))
    a={'id':'f','texto':'Algumas baleias usam bolhas.','fonte':url,'curadoria_documental':{'texto_revisado':'Algumas baleias usam bolhas.','fontes':[{'url':url,'ancoras':['Some whales use bubbles']}]}}
    assert not CE.sustentavel(VF.pesquisar([a],ac)[0])



def test_fala_real_exige_texto_verificado_e_vinculo_com_necessidades():
    from src.v4 import verificacao_factual_e405 as VF
    from src.v4 import contratos_editoriais_e405 as CE
    texto = 'Algumas jubartes usam bolhas. Elas concentram os peixes.'
    vf = {'afirmacoes':[{'id':'f','texto':texto,'estado_verificacao':CE.VERIFICADA}]}
    rep = {'triagem':[{'id':'n','fatos':['f']}]}
    case = {'chapters':[{'speech':texto,'needs':['n']}]}
    assert not VF.fala_verificada(case, rep, vf)
    case['chapters'][0]['speech'] = 'Todas jubartes usam bolhas.'
    assert VF.fala_verificada(case, rep, vf)
    case['chapters'][0].update(speech='Algumas jubartes usam bolhas.', claims=[{'unit':'f:1','text':'Algumas jubartes usam bolhas.','needs':['n']}])
    assert not VF.fala_verificada(case, rep, vf)
    case['chapters'][0]['claims'][0]['text'] = 'Todas jubartes usam bolhas.'
    assert VF.fala_verificada(case, rep, vf)


def test_variante_real_preserva_original_escopo_e_duracao():
    from copy import deepcopy
    from src.v4.formatos import replanejamento_temporal_e405 as RT
    from src.v4 import contratos_editoriais_e405 as CE
    original = 'Algumas baleias usam bolhas para concentrar os peixes que nadam juntos.'
    curta = 'Algumas baleias usam bolhas para concentrar os peixes.'
    v = {'texto':curta,'estado_verificacao':CE.VERIFICADA,'validacao_externa':'REALIZADA'}
    f = {'id':'f','texto':original,'estado_verificacao':CE.VERIFICADA,'variantes_verificadas':[v]}
    case = {'chapters':[{'speech':original,'needs':['n']}]}
    rep = {'triagem':[{'id':'n','fatos':['f']}]}
    before = deepcopy(case)
    chosen = {'n':{'min':1.4,'cap':10}}
    alt, changes = RT.variante_real(case,rep,chosen,[(0,12)],70,{'afirmacoes':[f]})
    assert changes and alt['chapters'][0]['speech']==curta and case==before
    assert RT.variante_real(case,rep,chosen,[(0,12)],60,{'afirmacoes':[f]}) == (None,[])
    v['validacao_externa']='PENDENTE'
    assert RT.variante_real(case,rep,chosen,[(0,12)],70,{'afirmacoes':[f]}) == (None,[])
    v.update(validacao_externa='REALIZADA',texto='Baleias usam bolhas para concentrar os peixes.')
    assert RT.variante_real(case,rep,chosen,[(0,12)],70,{'afirmacoes':[f]}) == (None,[])
