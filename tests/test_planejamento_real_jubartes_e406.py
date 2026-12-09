"""E406: exact offline reproduction of the REAL planning of run 48158497866
(sanitized table printed by the read-only replay 48181457896) and the effect
of each structural correction. Recorded options only: nothing is invented."""
import json
from pathlib import Path

from src.v4.formatos import simulacao_tabela_e406 as S, ponte_cobertura_filme as P

T = json.loads(Path('tests/dados/tabela_planejamento_jubartes_48158497866.json').read_text())
# Native clip for f4:1 produced in the same run's recovery pass (5.867 s);
# only offered when its reviewed proof is reusable.
F41 = {'dyn-exp-f4-1': {'kind': 'animation_clip', 'cap': 176 / 30, 'min': 176 / 30}}


def test_simulacao_reproduz_exatamente_o_replay_real():
    _, _, _, a = S.simular(T, 'jubartes', mesclar=False, politica={'apoio_narrativo': False})
    assert a['reason'] == 'INSUFFICIENT_MATCHED_FACTS_OR_TEMPORAL_CAPACITY'
    assert a['feasible_capacity_s'] == 30.767 and a['verified_capacity_s'] == 58.533
    assert a['selected_units'] == ['f3:1', 'f3:2', 'f4:2', 'f5:1', 'f5:2', 'f5:3']


def test_causa_dos_slots_janelas_continuas_viram_um_plano_continuo():
    """The 9 slots were refused as JANELA_REPETIDA_OU_MESMO_FATO_SEM_ACAO_DISTINTA:
    touching windows of the same original were treated as repetition."""
    opts = [dict(o, reserva={'chave': o['chave'], 'sha': o['sha12'], 'range': o['range'], 'kind': o['kind']}, modalidade=o['kind']) for o in T['opcoes']['n1_2']]
    m = P.mesclar_janelas_continuas('n1_2', opts)
    assert m[0]['componentes'] == ['n1_2#0', 'n1_2#1'] and abs(m[0]['cap'] - 7.933) < .01 and m[0]['primario'] is False
    assert len(m) == len(opts) + 1      # the far window (26.2 s) stays separate
    # a cut inside the span (continuity scan) forbids the merge
    assert P.mesclar_janelas_continuas('n1_2', opts, admissivel=lambda x: False) == opts


def test_taxa_medida_da_voz_exige_mais_frases_antes_de_gastar_tts():
    """Real voice: 141 words = 53.9 s (48191823846). The plan is blocked BEFORE
    TTS and names the sentences still lacking picture."""
    _, _, _, a = S.simular(T, 'jubartes', mesclar=True, nativos_extra=F41)
    assert a['reason'] == 'FALA_VERIFICADA_CURTA_PARA_MINIMO' and a['speech_words'] == 141 and a['palavras_necessarias'] == 156
    base = {x['unit'] for x in a['skipped_units'] if x['unit'].split(':')[0] in {'f1', 'f2', 'f3', 'f4', 'f5', 'f6'}}
    assert base == {'f1:2', 'f6:3'}
    # E406 reserve facts of the brief have no reviewed picture in this table yet
    reserva = {x['unit']: x['reason'] for x in a['skipped_units'] if x['unit'] not in base}
    assert set(reserva) == {'f7:1', 'f8:1', 'f9:1', 'f10:1', 'f10:2'}
    assert set(reserva.values()) <= {'SEM_EVIDENCIA_REVISADA', 'APOIO_SEM_EVIDENCIA_VIZINHA'}
    assert a['faixa_duracao']['estado'] == 'ABAIXO_DO_MINIMO' and a['faixa_duracao']['restricao_rigida'] is False


def test_roteiro_adaptado_usa_mais_de_60s_validos_preservando_fatos_e_promessa():
    novo, chosen, gate, a = S.simular(T, 'jubartes', mesclar=True, nativos_extra=F41, politica={'taxa_fala_medida': 1.85})
    assert a['applied'] and a['reason'] == 'EVIDENCE_FIRST_FEASIBLE' and a['title_preserved']
    assert a['feasible_capacity_s'] >= 60 and a['speech_words'] >= 111 and a['missing_core_units'] == []
    assert a['fracao_reconstrucao'] <= .35
    # every voiced text is an exact source sentence; supports are recorded
    pauta = {f['id']: f['descricao'] for f in S.caso_da_pauta('jubartes')['fatos']}
    for ch in novo['chapters']:
        for cl in ch['claims']:
            assert cl['text'] in pauta[cl['unit'].split(':')[0]]
            assert not set(cl.get('apoio', [])) & {'f3:1', 'f3:2', 'f4:1', 'f4:2'}


def test_sem_o_complemento_revisado_da_subida_a_promessa_nao_e_simulada():
    _, _, _, a = S.simular(T, 'jubartes', mesclar=True)
    assert not a['applied'] and 'f4:1' not in a.get('selected_units', [])


def test_fala_com_frases_de_apoio_continua_vinculada_a_fatos_verificados():
    from src.v4 import verificacao_factual_e405 as VF, contratos_editoriais_e405 as CE
    novo, chosen, gate, a = S.simular(T, 'jubartes', mesclar=True, nativos_extra=F41, politica={'taxa_fala_medida': 1.85})
    pauta = S.caso_da_pauta('jubartes')
    vf = {'afirmacoes': [{'id': f['id'], 'texto': f['descricao'], 'estado_verificacao': CE.VERIFICADA} for f in pauta['fatos']]}
    rep = {'triagem': novo['necessidades']}
    assert VF.fala_verificada(novo, rep, vf) == []
    # an invented or reordered support sentence fails closed
    ch = next(c for c in novo['chapters'] for cl in c['claims'] if cl.get('apoio'))
    cl = next(cl for cl in ch['claims'] if cl.get('apoio'))
    cl['text'] = cl['text'].replace('.', ' em todo o planeta.', 1); ch['speech'] = ' '.join(x['text'] for x in ch['claims'])
    assert VF.fala_verificada(novo, rep, vf)


def test_plano_continuo_mesclado_carrega_progressao_das_revisoes_das_componentes(monkeypatch):
    from src.v4.formatos import tempo_natural as TN
    obs = {2.567: {'tempos': [0.0, 1.9, 3.42], 'acao': 'baleia emerge e gira o corpo para fora da água'},
           6.725: {'tempos': [0.0, 1.9, 3.42], 'acao': 'baleia cai de lado e bate a nadadeira na superfície'}}
    monkeypatch.setattr(P, 'observacoes_janela', lambda n, c, w: obs.get(w['source_in_seconds']))
    comps = [{'candidato': {'aquisicao': {'sha256': 'a' * 64}}, 'reserva': {'_w': {'source_in_seconds': s}}} for s in (2.567, 6.725)]
    prog = P.progressao_mesclada({}, comps, 2.567, 7.933)
    cena = {'type': 'video', 'source_in_seconds': 2.567, 'progressao_visual': prog}
    assert TN.validar_progressao_video(cena, 7.933, {'expected_sha256': 'a' * 64}) == []
    assert len({e['acao_visivel'] for e in prog['eventos']}) == 2 and prog['eventos'][-1]['fonte_s'] < 2.567 + 7.933
    # without a bound review for one component there is no merged shot
    obs.pop(6.725)
    assert P.progressao_mesclada({}, comps, 2.567, 7.933) is None
    # exactly 114 frames is not "longer than 3.8 s"
    assert TN.validar_progressao_video({'type': 'video'}, 114 / 30) == []


def test_corte_do_plano_mesclado_mantem_somente_eventos_dentro_do_corte_e_duas_acoes():
    from src.v4.formatos import tempo_natural as TN
    prog = {'tipo': 'acao_observada', 'sha256_origem': 'a' * 64, 'inspecao': 'duas ações revisadas na mesma tomada', 'origem': 'JANELAS_REVISADAS_CONTIGUAS_E406',
            'eventos': [{'at': t, 'fonte_s': 2.567 + t, 'acao_visivel': a} for t, a in ((0.0, 'baleia emerge e gira o corpo'), (1.9, 'baleia emerge e gira o corpo'),
                                                                               (3.42, 'baleia emerge e gira o corpo'), (4.158, 'baleia cai e bate a nadadeira'),
                                                                               (6.058, 'baleia cai e bate a nadadeira'), (7.578, 'baleia cai e bate a nadadeira'))]}
    span = 5.5
    eventos = [e for e in prog['eventos'] if e['at'] < span]
    cena = {'type': 'video', 'source_in_seconds': 2.567, 'progressao_visual': {**prog, 'eventos': eventos}}
    assert TN.validar_progressao_video(cena, span, {'expected_sha256': 'a' * 64}) == []
