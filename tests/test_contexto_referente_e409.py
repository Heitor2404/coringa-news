"""E409 — E408 specific-context rule without losing the §831 point-of-view
contract or named referents proved by the source text (run 48867792174)."""
import hashlib

from src.v4 import evidencia_contexto_e407 as E
from src.v4.formatos import revisao_documental as R

SHA = hashlib.sha256(b'x').hexdigest()
GENERICO_POV = {'classe': 'generico', 'ganho': 'Ilustra picos montanhosos acima das nuvens.',
                'limite': 'Não mostra um avião em voo nem prova a altitude.'}


def _rev(need_id, resposta):
    return {'sha256_origem': SHA, 'necessidade_id': need_id, 'revisao_id': 'r-' + need_id, 'aceita_contexto': True,
            'mostrar': 'M', 'resposta': {'natureza_visual': 'registro_compativel', 'sujeito_visivel': True,
                                         'inspecao': 'x' * 40, **resposta}}


POV_NEED = {'id': 'n1_1', 'necessidade': 'registro', 'papel_visual': 'acao', 'evidencia_visual': 'estatica', 'sujeito': 'Himalaia',
            'mostrar': 'M | Frase factual: Um avião comercial consegue voar bem acima das montanhas do Himalaia.',
            'ponto_de_vista': {'plataforma': 'avião', 'termos_fonte': ['plane'], 'termos_local': ['Himalaya', 'Everest']}}
PLATEAU = {'id': 'n2_2', 'necessidade': 'registro', 'papel_visual': 'estrutura', 'evidencia_visual': 'estatica', 'sujeito': 'Planalto tibetano',
           'mostrar': 'M | Frase factual: O planalto tibetano tem altitude média acima de 4.500 metros.',
           'pesquisa': {'consultas_en': ['Tibetan Plateau aerial', 'Tibet plateau astronaut photograph']}}
DESCENT = {'id': 'n5_1', 'necessidade': 'registro', 'papel_visual': 'contexto', 'evidencia_visual': 'estatica', 'sujeito': 'Avião em voo',
           'mostrar': 'M | Frase factual: Aí, a tripulação precisa descer rápido.',
           'consultas_en': ['airliner descending', 'airplane wing flight clouds']}


def test_pov_com_procedencia_nao_vira_generico_por_nao_ver_a_plataforma():
    c = {'aquisicao': {'sha256': SHA}, 'titulo': 'Mount Everest from a plane'}
    d = R.decidir(POV_NEED, c, _rev('n1_1', {'veredito': 'contexto', 'contexto_editorial': GENERICO_POV}), tipo='foto')
    assert d['estado'] == 'PERTINENTE_PRIVADO' and d['grau_evidencia'] == 'contexto'
    assert d['contexto_admitido_por'] == 'REFERENTE_NOMEADO_NA_PROCEDENCIA'
    # Another range (no place term in the source text) stays refused.
    alpes = {'aquisicao': {'sha256': SHA}, 'titulo': 'Airplane flying over the Alps'}
    assert R.decidir(POV_NEED, alpes, _rev('n1_1', {'veredito': 'contexto', 'contexto_editorial': GENERICO_POV}), tipo='foto')['estado'] != 'PERTINENTE_PRIVADO'


def test_contexto_intercambiavel_continua_recusado():
    c = {'aquisicao': {'sha256': SHA}, 'titulo': 'San Jose Airplane Window 1'}
    r = {'veredito': 'contexto', 'contexto_editorial': {'classe': 'generico', 'ganho': 'Ilustra um avião sobre uma cidade qualquer.',
                                                         'limite': 'Não demonstra a descida rápida.'}}
    d = R.decidir(DESCENT, c, _rev('n5_1', r), tipo='foto')
    assert d['estado'] == 'INSUFICIENTE' and d['motivo'] == 'E408-CONTEXTO-EDITORIAL-SEM-PROVA'
    assert E.termos_referente(DESCENT) == []


def test_referente_nomeado_vem_do_texto_da_fonte_e_das_consultas_do_brief():
    r = {'veredito': 'contexto', 'contexto_editorial': {'classe': 'generico', 'ganho': 'Ilustra o relevo de um planalto elevado.',
                                                         'limite': 'Não fornece medição altimétrica.'}}
    tibet = {'aquisicao': {'sha256': SHA}, 'titulo': 'Tibet Plateau Tibetan town aerial view'}
    outro = {'aquisicao': {'sha256': SHA}, 'titulo': 'High plateau town aerial view'}
    assert E.termos_referente(PLATEAU) == ['Tibetan', 'Tibet']
    assert R.decidir(PLATEAU, tibet, _rev('n2_2', r), tipo='foto')['estado'] == 'PERTINENTE_PRIVADO'
    assert R.decidir(PLATEAU, outro, _rev('n2_2', r), tipo='foto')['estado'] == 'INSUFICIENTE'
    # Names come from the registered brief need when the triage copy lacks them.
    assert E.termos_referente({**DESCENT, 'termos_referente': ['Lhasa']}) == ['Lhasa']


def test_incerto_e_sujeito_invisivel_bloqueiam():
    tibet = {'aquisicao': {'sha256': SHA}, 'titulo': 'Tibet Plateau aerial'}
    inc = {'veredito': 'contexto', 'contexto_editorial': {'classe': 'incerto', 'ganho': 'x' * 30, 'limite': 'y' * 20}}
    assert R.decidir(PLATEAU, tibet, _rev('n2_2', inc), tipo='foto')['estado'] == 'INSUFICIENTE'
    inv = {'veredito': 'contexto', 'sujeito_visivel': False}
    assert R.decidir(PLATEAU, tibet, _rev('n2_2', inv), tipo='foto')['estado'] != 'PERTINENTE_PRIVADO'


def test_generico_de_categoria_nao_conta_como_nome():
    assert E.termos_referente({'consultas_en': ['Mount Airport Lake view', 'Beautiful Aerial Footage']}) == []
    assert E.termos_referente({'consultas_en': ['Mount Everest from a plane']}) == ['Everest']


def test_redecisao_por_politica_reaproveita_recibo_sem_nova_chamada():
    r = _rev('n2_2', {'veredito': 'contexto', 'contexto_editorial': {'classe': 'generico', 'ganho': 'Relevo de planalto elevado visto do alto.',
                                                                         'limite': 'Não mede a altitude.'}})
    need = {**PLATEAU, 'mostrar': 'M'}
    c = {'tipo': 'foto', 'aquisicao': {'sha256': SHA}, 'titulo': 'Tibet Plateau aerial', 'revisao': r,
         'decisao': {'estado': 'INSUFICIENTE', 'motivo': 'E408-CONTEXTO-EDITORIAL-SEM-PROVA', 'necessidade_id': 'n2_2'}}
    out = R.redecidir_por_politica(need, c)
    assert out is not c and out['decisao']['estado'] == 'PERTINENTE_PRIVADO'
    assert out['decisao']['redecidida_por'] == 'E409-POLITICA-VIGENTE' and c['decisao']['estado'] == 'INSUFICIENTE'
    # Refusals about pixels/bytes/rights, or a receipt for another wording, are never re-decided.
    for d in ({**c['decisao'], 'motivo': 'SEM_PERTINENCIA'}, {**c['decisao'], 'necessidade_id': 'n9'}):
        x = {**c, 'decisao': d}
        assert R.redecidir_por_politica(need, x) is x
    y = {**c, 'revisao': {**r, 'mostrar': 'outra frase'}}
    assert R.redecidir_por_politica(need, y) is y


def test_referente_do_brief_persiste_na_selecao_e_revalidacao_de_slot():
    from src.v4.formatos.ponte_cobertura_filme import necessidades_com_referentes,slot_base
    n={'id':'n2_2','necessidade':'registro','mostrar':'M'}
    slot={**n,'id':'n2_2_extra','slot_de':'n2_2'}
    other={'id':'n5_1','mostrar':'Outro'}
    report={'triagem':[n,slot,other]}
    tri=necessidades_com_referentes(report,{'necessidades':[PLATEAU,DESCENT]})
    assert 'termos_referente' not in n and 'termos_referente' not in slot
    assert tri['n2_2']['termos_referente']==tri['n2_2_extra']['termos_referente']==['Tibetan','Tibet']
    base={**tri['n2_2_extra'],'id':slot_base(tri['n2_2_extra'],'n2_2_extra')}
    assert base['id']=='n2_2' and E.termos_referente(base)==['Tibetan','Tibet']
    assert E.termos_referente(tri['n5_1'])==[]
    candidate={'tipo':'foto','aquisicao':{'sha256':SHA},'titulo':'Tibet Plateau aerial'}
    response={'veredito':'contexto','contexto_editorial':{'classe':'generico','ganho':'Ilustra o relevo do planalto elevado.','limite':'Não mede altitude.'}}
    assert R.decidir(base,candidate,_rev('n2_2',response),tipo='foto')['estado']=='PERTINENTE_PRIVADO'
    assert R.decidir(n,candidate,_rev('n2_2',response),tipo='foto')['estado']=='INSUFICIENTE'
