import json
from pathlib import Path

from src.v4 import selecao_pautas_e407 as SP

FILA = json.loads(Path('benchmarks/e407/fila_pautas.json').read_text(encoding='utf-8'))['propostas']


def _desc(resumos):
    def f(assunto, transporte, caminho):
        return [], resumos.get(assunto, {'leads': 0, 'kinds': {}, 'licencas': {}})
    return f


def test_demanda_e_desconhecida_sem_amostra_e_nao_zero():
    assert SP.demanda([])[0] == 'desconhecida'
    assert SP.demanda([{'formato': 'short', 'views': 1899}])[0] == 'ausente'
    assert SP.demanda([{'formato': 'longo', 'views': 10_000_000}])[0] == 'parcial'
    assert SP.demanda([{'formato': 'short', 'views': 12_000_000}, {'formato': 'short', 'views': 33_000_000}])[0] == 'forte'


def test_tibete_primeiro_mesmo_com_menos_leads_e_homologacao_nao_comercial(tmp_path):
    res = {'Tibetan Plateau': {'leads': 8, 'kinds': {'image': 8}, 'licencas': {'aberta_pendente_recibo': 6}},
           'pumped storage hydropower': {'leads': 90, 'kinds': {'image': 60, 'video': 30}, 'licencas': {'aberta_pendente_recibo': 80}}}
    out = SP.selecionar(FILA, None, tmp_path, descobrir=_desc(res))
    assert out['escolhida'] == 'tibete_avioes'
    hid = next(r for r in out['fila'] if r['id'] == 'hidro_reversivel')
    assert hid['papel'] == 'homologacao' and out['fila'][0]['id'] == 'tibete_avioes'
    assert all(r['publicar'] is False and r['cobertura_comprovada'] is False for r in out['fila'])


def test_portas_nao_compensaveis(tmp_path):
    p = dict(FILA[0], id='falsa', premissa_absoluta_falsa=True)
    r = SP.avaliar(p, {'licencas': {'aberta_pendente_recibo': 500}, 'kinds': {'video': 50}})
    assert not r['apto_preflight'] and any(x.startswith('VERACIDADE') for x in r['portas_reprovadas'])
    sem = dict(FILA[0], id='sem', atlas={})
    r2 = SP.avaliar(sem, {'licencas': {'restrita_referencia': 40}})
    assert any(x.startswith('DIREITOS') for x in r2['portas_reprovadas'])


def test_falha_de_descoberta_vira_desconhecido(tmp_path):
    def boom(*a):
        raise OSError('rede')
    out = SP.selecionar(FILA[:1], None, tmp_path, descobrir=boom)
    r = out['fila'][0]
    assert r['descoberta']['erro'].startswith('OSError') and r['visual'] == 'ausente'  # own ATLAS still a route


def test_instituicao_unica_passa_porta_mas_nivel_ausente():
    r = SP.avaliar(FILA[1], {'licencas': {'aberta_pendente_recibo': 7}, 'kinds': {'image': 7}})
    assert r['fontes'] == 'ausente' and r['apto_preflight']
    r2 = SP.avaliar(dict(FILA[1], fontes_factuais=[]), {'licencas': {'aberta_pendente_recibo': 7}})
    assert any(x.startswith('FONTES') for x in r2['portas_reprovadas'])
