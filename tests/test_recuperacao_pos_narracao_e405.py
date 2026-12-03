"""E405 4ª rodada — Tarefa D: recuperação seletiva pós-narração.

Cenário: a fala medida de uma afirmação excede a capacidade visual revisada e
as etapas 1–5 (cortes, alternativas revisadas, replanejamento global, aquisição
pelo diretor) não resolvem. O motor usa uma variante do texto que só REMOVE
palavras (sem informação nova, mesmos números/nomes/negações) e que continua
passando pelo contrato factual; regenera só o segmento de narração alterado,
revalida duração, legendas, sincronia, composição e fiscais; todas as etapas
anteriores ao roteiro são reutilizadas.

Narração: áudio SINTÉTICO sem voz (perfil offline). A limitação da voz Gemini
real para regeneração segmentada está declarada em
``rota_canonica_e405.LIMITACAO_REGENERACAO_GEMINI`` — não é simulada aqui.
"""
import json
import shutil
from pathlib import Path

import pytest

from src.v4 import rota_canonica_e405 as R

REPO = Path(__file__).resolve().parents[1]
BASE = REPO / 'benchmarks/e405/casos_contrastantes/prova_60s_canais.json'
LONGO = 'Imagens de satélites mostraram claramente, de cima, o navio encalhado na diagonal.'
CURTO = 'Satélites mostraram o navio encalhado na diagonal.'


def _caso(tmp_path, variantes):
    c = json.loads(BASE.read_text())
    a = next(x for x in c['pautas'][0]['afirmacoes'] if x['id'] == 'c7')
    a['texto'] = LONGO
    a['variantes'] = variantes
    p = tmp_path / 'caso.json'
    p.write_text(json.dumps(c, ensure_ascii=False))
    return p


@pytest.fixture
def raiz(tmp_path, monkeypatch):
    monkeypatch.chdir(REPO)
    rel = Path('stage_documental') / ('teste-pos-narracao-' + tmp_path.name)
    shutil.rmtree(REPO / rel, ignore_errors=True)
    yield rel
    shutil.rmtree(REPO / rel, ignore_errors=True)


def test_variante_fiel_so_remove_palavras_e_preserva_fatos():
    assert R.variante_fiel(LONGO, CURTO) == (True, [])
    assert not R.variante_fiel(LONGO, 'Satélites mostraram o navio parado na diagonal.')[0]          # palavra nova
    assert 'NUMEROS_ALTERADOS' in R.variante_fiel('O canal ficou bloqueado por 6 dias em 2021.', 'O canal ficou bloqueado em 2021.')[1]
    assert 'NEGACAO_ALTERADA' in R.variante_fiel('O Canal de Suez não tem eclusas grandes.', 'O Canal de Suez tem eclusas.')[1]
    assert 'NOME_PROPRIO_REMOVIDO' in R.variante_fiel('O navio Ever Given entrou ali com quase 400 metros.', 'O navio entrou ali com quase 400 metros.')[1]
    assert 'NAO_E_MAIS_CURTA' in R.variante_fiel(CURTO, CURTO)[1]


def test_prova_60s_narracao_excede_capacidade_e_recuperacao_seletiva(tmp_path, raiz):
    """Nova prova integral offline >= 60 s (render Remotion real, fiscais reais)."""
    caso = _caso(tmp_path, [CURTO, 'Imagens de satélites mostraram o navio encalhado na diagonal.',
                            'Satélites mostraram um navio parado na diagonal.'])     # a 3ª inventa -> recusada
    o = R.executar(raiz, R.PerfilOffline(caso))
    ex = o.execucoes
    hist = json.loads((REPO / raiz / 'recuperacao-narrativa.json').read_text())['passadas']
    assert len(hist) == 1
    p1 = hist[0]
    assert p1['ajustes']['c7']['texto_ajustado'] == CURTO and p1['ajustes']['c7']['verificacao_factual'] == 'VERIFICADA_DOCUMENTALMENTE'
    assert p1['ajustes']['c7']['fala_medida_s'] > p1['ajustes']['c7']['capacidade_visual_s'] + .5
    # as etapas visuais 1–5 foram tentadas ANTES do ajuste de texto
    assert [r['acao'] for r in p1['recuperacao_visual_antes_do_ajuste']][-1] == 'AJUSTE_TEXTUAL_SELETIVO_VERIFICADO'
    recusas = p1['recuperacao_visual_antes_do_ajuste'][-1]['recusas']
    assert any('INFORMACAO_NOVA' in str(m) for r in recusas for m in r['motivos'])
    # 1ª passada: tudo até a narração executado; 2ª passada: só o que depende do roteiro
    i = ex.index(('brief', 'REUTILIZADA'))
    assert ex[:i] == [(n, 'EXECUTADA') for n in ('brief', 'pesquisa_factual', 'direcao', 'selecao_global', 'roteiro', 'narracao')]
    assert ex[i:i + 4] == [(n, 'REUTILIZADA') for n in ('brief', 'pesquisa_factual', 'direcao', 'selecao_global')]
    assert ex[i + 4:] == [(n, 'EXECUTADA') for n in ('roteiro', 'narracao', 'planejamento_temporal', 'composicao', 'fiscalizacao', 'arquivamento')]
    nar = json.loads((REPO / raiz / 'narracao.json').read_text())
    regen = [s['capitulo'] for s in nar['segmentos'] if not s['reutilizado']]
    rot = json.loads((REPO / raiz / 'roteiro.json').read_text())
    alterado = next(k for k, ch in enumerate(rot['capitulos']) if 'c7' in ch['afirmacoes'])
    assert regen == [alterado] and len(nar['segmentos']) == len(rot['capitulos'])      # só o segmento alterado
    assert CURTO in rot['capitulos'][alterado]['fala'] and LONGO not in rot['capitulos'][alterado]['fala']
    assert nar['origem'] == 'AUDIO_SINTETICO_OFFLINE_SEM_VOZ'
    # legendas = palavras medidas do roteiro ajustado; sem aceleração: mesmo ritmo por palavra
    assert len(nar['words']) == sum(len(ch['fala'].split()) for ch in rot['capitulos'])
    passos = [round(w['e'] - w['s'], 3) for w in nar['words']]
    assert max(passos) - min(passos) < .002
    qa = json.loads((REPO / raiz / 'qa.json').read_text())
    assert qa['duration'] >= 60 and qa['has_audio'] and abs(qa['probe_duration'] - qa['duration']) < .15
    assert json.loads((REPO / raiz / 'qa-deterministico.json').read_text())['status'] == 'PASS'
    assert json.loads((REPO / raiz / 'sincronia-afirmacoes.json').read_text())['status'] == 'SINCRONIZADO'
    assert json.loads((REPO / raiz / 'aderencia-cenas.json').read_text())['status'] != 'FAIL'
    # seleção visual das demais afirmações preservada (mesmos originais escolhidos)
    cob = json.loads((REPO / raiz / 'cobertura.json').read_text())
    assert all(v['sha256'] for v in cob['escolhidos'].values())
    # retomada: nada a refazer
    o2 = R.executar(raiz, R.PerfilOffline(caso))
    assert all(s == 'REUTILIZADA' for _, s in o2.execucoes)


def test_sem_variante_admissivel_nao_simula_solucao(tmp_path, raiz):
    caso = _caso(tmp_path, ['Satélites mostraram um navio parado na diagonal.'])   # só variante infiel
    with pytest.raises(RuntimeError, match='E405-ROTA-TEMPO|E405-ROTA-SINCRONIA') as e:
        R.executar(raiz, R.PerfilOffline(caso, renderizar=False))
    assert '"c7"' in str(e.value)                       # diagnóstico preciso por afirmação, sem esticar/congelar
    assert not (REPO / raiz / 'roteiro-ajustes.json').exists()
    rec = json.loads((REPO / raiz / 'replanejamento-temporal.json').read_text())['recuperacao']
    assert rec[-1]['acao'] == 'AJUSTE_TEXTUAL_SELETIVO_VERIFICADO' and not rec[-1]['ajustes']


def test_limitacao_da_voz_real_e_declarada():
    assert 'ÚNICA chamada' in R.LIMITACAO_REGENERACAO_GEMINI and 'NÃO emenda' in R.LIMITACAO_REGENERACAO_GEMINI


def test_variante_nao_amplia_escopo_nem_inverte_ordem():
    assert not R.variante_fiel('Algumas jubartes usam redes de bolhas.', 'Jubartes usam redes de bolhas.')[0]
    assert not R.variante_fiel('A água pode subir quando a bomba funciona.', 'A água sobe.')[0]
    assert not R.variante_fiel('O rio alimenta o lago lentamente.', 'O lago alimenta o rio.')[0]
    assert R.variante_fiel(LONGO, CURTO) == (True, [])
