"""Gera as evidências da 4ª rodada E405 em docs/arquitetura/evidencias_e405_r4/.

    python tests/gerar_evidencias_e405_r4.py [--sem-render]

Mesmas rotas e simuladores de fronteira dos testes de integração (nenhuma
decisão editorial simulada). Narração offline = áudio sintético sem voz.
"""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO)); sys.path.insert(0, str(REPO / 'tests'))
OUT = REPO / 'docs/arquitetura/evidencias_e405_r4'


def _w(nome, x):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / nome).write_text(json.dumps(x, ensure_ascii=False, indent=2), encoding='utf8')


def _sub(cfg, tmp, nome):
    p = tmp / (nome + '.json'); cfg = {**cfg, 'saida_contadores': str(tmp / (nome + '-cont.json'))}
    p.write_text(json.dumps(cfg))
    r = subprocess.run([sys.executable, str(REPO / 'tests/harness_e247_e405.py'), str(p)], cwd=REPO, capture_output=True, text=True, timeout=900)
    return r.returncode, json.loads(Path(cfg['saida_contadores']).read_text())


def diretor():
    import test_aquisicao_dirigida_e405 as T
    out = {}
    for nome, fab in (('geografia_estuario', T.caso_geografia), ('engenharia_hidro_reversivel', T.caso_engenharia), ('biologia_jubartes', T.caso_biologia)):
        tmp = Path(tempfile.mkdtemp()); case, cat = fab(); st = Path('stage_documental') / ('evid-r4-' + nome)
        shutil.rmtree(REPO / st, ignore_errors=True)
        spec = tmp / 'spec.json'; spec.write_text(json.dumps({'publish': False, 'cases': [case]}))
        rc, cont = _sub({'spec': str(spec), 'saida': str(st), 'caso': case['id'], 'catalogo': cat}, tmp, 'run')
        rel = json.loads((REPO / st / 'diretor-aquisicao-e405.json').read_text())
        rev = json.loads((REPO / st / 'revisao.json').read_text())
        out[nome] = {'retorno': rc, 'autoridade': rel['autoridade'], 'laco_legado_executado': rel['laco_legado_executado'],
                     'estados': {r['necessidade_id']: r['estado'] for r in rev['cobertura']},
                     'proxima_acao': {r['necessidade_id']: (r.get('diretor_e405') or {}).get('proxima_acao') for r in rev['cobertura']},
                     'plano_global': rel['plano_global'], 'contadores': rel['contadores'], 'decisoes': rel['decisoes'],
                     'externo_simulado': {'downloads': cont['downloads'], 'chamadas_visao': len(cont['visao']), 'buscas': cont['buscas']}}
        shutil.rmtree(REPO / st, ignore_errors=True)
    _w('diretor_casos_contrastantes.json', {'publish': False, 'nota': 'E247 real em modo canônico; busca/bytes/visão/livros simulados na fronteira', 'casos': out})


def retomada():
    import test_aquisicao_dirigida_e405 as T
    from src.v4.checkpoint_incremental_e405 import ObjetosPersistentes, TransporteLocal
    tmp = Path(tempfile.mkdtemp()); case, cat = T.caso_geografia()
    cat[1]['titulo'], cat[1]['desc'] = 'Salt marsh tidal channel wide', 'salt marsh tidal channel aerial'
    cat[2]['titulo'], cat[2]['desc'] = 'Salt marsh close view', 'tidal channel detail'
    st = Path('stage_documental/evid-r4-retomada'); shutil.rmtree(REPO / st, ignore_errors=True)
    spec = tmp / 'spec.json'; spec.write_text(json.dumps({'publish': False, 'cases': [case]}))
    cfg = {'spec': str(spec), 'saida': str(st), 'caso': case['id'], 'catalogo': cat, 'cofre_dir': str(tmp / 'cofre'), 'matar_apos_rejeicao': True}
    rc1, c1 = _sub(cfg, tmp, 'r1')
    objetos_1 = sorted(TransporteLocal(tmp / 'cofre').listar())
    shutil.rmtree(REPO / st)
    rc2, c2 = _sub({**cfg, 'matar_apos_rejeicao': False, 'tentativa': 'e2'}, tmp, 'r2')
    rel = json.loads((REPO / st / 'diretor-aquisicao-e405.json').read_text())
    _w('retomada_interrupcao_aquisicao.json', {'publish': False, 'execucao_1': {'retorno': rc1, 'downloads': c1['downloads'], 'chamadas_visao': len(c1['visao']), 'buscas': c1['buscas'],
                                                'objetos_no_cofre': len(objetos_1)},
                                                'diretorio_local': 'APAGADO',
                                                'execucao_2': {'retorno': rc2, 'downloads': c2['downloads'], 'chamadas_visao': len(c2['visao']), 'buscas': c2['buscas'],
                                                               'persistencia': rel['persistencia']}})
    shutil.rmtree(REPO / st, ignore_errors=True)


def fatos():
    import test_verificacao_factual_e405 as T
    from src.v4 import verificacao_factual_e405 as VF
    tmp = Path(tempfile.mkdtemp())
    ac = VF.AcervoDocumental(tmp, locais=T.LOCAIS, repo=REPO)
    v = VF.pesquisar(T.afirmacoes(), ac)
    _w('verificacao_factual_tres_temas.json', {'publish': False, 'documentos': ac.cont, 'nota': 'documentos LOCAIS DE TESTE identificados; validação externa pendente',
                                               'afirmacoes': [{k: a.get(k) for k in ('id', 'texto', 'estado_verificacao', 'verificacao_semantica', 'validacao_externa', 'contradicoes')} for a in v]})


def pos_narracao(render=True):
    import test_recuperacao_pos_narracao_e405 as T
    from src.v4 import rota_canonica_e405 as R
    tmp = Path(tempfile.mkdtemp())
    caso = T._caso(tmp, [T.CURTO, 'Imagens de satélites mostraram o navio encalhado na diagonal.', 'Satélites mostraram um navio parado na diagonal.'])
    st = Path('stage_documental/evid-r4-pos-narracao'); shutil.rmtree(REPO / st, ignore_errors=True)
    import os; os.chdir(REPO)
    o = R.executar(st, R.PerfilOffline(caso, renderizar=render))
    nar = json.loads((REPO / st / 'narracao.json').read_text())
    out = {'publish': False, 'execucoes': o.execucoes, 'recuperacao': json.loads((REPO / st / 'recuperacao-narrativa.json').read_text()),
           'segmentos_narracao': nar['segmentos'], 'duracao_narracao_s': nar['duration_s'], 'origem_audio': nar['origem'],
           'sincronia': json.loads((REPO / st / 'sincronia-afirmacoes.json').read_text())['status'],
           'limitacao_voz_real': R.LIMITACAO_REGENERACAO_GEMINI}
    if render:
        qa = json.loads((REPO / st / 'qa.json').read_text())
        out.update(qa={k: qa[k] for k in ('duration', 'probe_duration', 'shots', 'video_sha256', 'width', 'height', 'has_audio')},
                   fiscal_deterministico=json.loads((REPO / st / 'qa-deterministico.json').read_text())['status'],
                   aderencia=json.loads((REPO / st / 'aderencia-cenas.json').read_text())['status'])
        shutil.copyfile(REPO / st / 'contato.jpg', OUT / 'prova_pos_narracao_contato.jpg')
    _w('recuperacao_pos_narracao.json', out)
    shutil.rmtree(REPO / st, ignore_errors=True)


if __name__ == '__main__':
    diretor(); retomada(); fatos(); pos_narracao(render='--sem-render' not in sys.argv)
    print('ok', sorted(p.name for p in OUT.iterdir()))
