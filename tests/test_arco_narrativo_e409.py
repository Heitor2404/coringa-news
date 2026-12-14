from src.v4 import arco_narrativo_e409 as A
from src.v4.formatos import asset_first_e405 as AF


def _c(textos, core=('f1:1',), motion=('f1:1',), comp=None):
    return {'fatos': [{'id': f'f{i}', 'descricao': t, 'fonte': 'https://a.b/c'} for i, t in enumerate(textos, 1)],
            'editorial_asset_first': {'schema': AF.VERSION, 'core_units': list(core), 'motion_units': list(motion),
                                      'subject_queries': ['x y'], 'complement_units': comp or {}}}


def test_arco_completo_e_fecho_ligado():
    c = _c(['Um satélite filmou uma nuvem gigante.', 'Mas ninguém viu a explosão.', 'Como isso é possível?',
            'Ondas de choque se espalharam.', 'O tsunami destruiu casas.', 'Tudo começou com aquela nuvem.'],
           core=('f1:1', 'f4:1'), comp={'n': 'f4:1'})
    d = A.diagnosticar(c)
    assert d['consultivo'] is True and d['faltam'] == [] and d['cobertura'] == 1.0


def test_aponta_o_que_falta_sem_reprovar():
    c = _c(['Um vulcão existe no Pacífico.', 'Ele tem cinzas.', 'Os cientistas estudam.'], motion=())
    d = A.diagnosticar(c)
    assert {'GANCHO', 'QUEBRA', 'FECHO_LIGADO'} <= set(d['faltam']) and all(k in d['sugestoes'] for k in d['faltam'])
