"""Three contrasting cases through the SAME canonical route (3ª rodada E405).

    python -m scripts.casos_contrastantes_e405 [saida.json]

For each case: the route runs (no render) up to the temporal planning; the
report lists what the director/planner decided. Efficiency is compared with
the same director in baseline mode (otimizar=False: no query cache, no
observation memory, no perceptual equivalence, no stop on proven coverage).
Simulated: providers, vision, natives, narration (external interfaces).
"""
import json
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
CASOS = ('caso_a_geografia', 'caso_b_engenharia', 'caso_c_biologia')


def _r(p):
    return json.loads(Path(p).read_text(encoding='utf8'))


def caso(nome):
    from src.v4 import rota_canonica_e405 as R, diretor_editorial_e405 as D, interfaces_offline_e405 as IO
    fx = REPO / 'benchmarks/e405/casos_contrastantes' / (nome + '.json')
    raiz = REPO / 'stage_documental' / ('casos_' + nome)
    shutil.rmtree(raiz, ignore_errors=True)
    perfil = R.PerfilOffline(fx, renderizar=False)
    erro = None
    try:
        o = R.executar(raiz, perfil)
        execs = o.execucoes
    except Exception as e:  # noqa: BLE001 - the precise diagnosis IS the result
        erro, execs = str(e)[:700], None
    d = _r(raiz / 'direcao.json')
    inv = _r(raiz / 'inventario-visual.json')
    cob = _r(raiz / 'cobertura.json') if (raiz / 'cobertura.json').is_file() else {}
    tmp = _r(raiz / 'replanejamento-temporal.json') if (raiz / 'replanejamento-temporal.json').is_file() else {}
    rej = {}
    for i in inv['itens']:
        if i['estado'] == 'REJEITADA':
            rej.setdefault(i.get('motivo'), []).append(f"{i['necessidade']}:{i.get('ref')}")
    # baseline (same director, optimizations off) for quantitative comparison
    c, itf = IO.carregar_caso(fx)
    b, _ = D.dirigir(REPO / 'stage_documental' / ('casos_base_' + nome), c['pautas'], modo=c['modo'], minimo_s=c['minimo_s'], otimizar=False, **itf)
    base = {'consultas': b['eficiencia']['consultas'], 'aquisicoes': b['eficiencia']['aquisicoes'], 'chamadas_visao': itf['revisor'].chamadas}
    c2, itf2 = IO.carregar_caso(fx)
    o2, _ = D.dirigir(REPO / 'stage_documental' / ('casos_otim_' + nome), c2['pautas'], modo=c2['modo'], minimo_s=c2['minimo_s'], **itf2)
    otim = {'consultas': o2['eficiencia']['consultas'], 'aquisicoes': o2['eficiencia']['aquisicoes'], 'chamadas_visao': itf2['revisor'].chamadas}
    return {
        'caso': nome, 'modo': d['modo'], 'pauta': d['pauta'], 'tema': d['tema'],
        'sondagem_pautas': [{k: s[k] for k in ('pauta', 'brutos', 'centrais', 'centrais_sustentaveis', 'segundos_estimados', 'qualidade')} for s in (d.get('sondagem') or [])],
        'verificacao_factual': d['verificacao'], 'afirmacoes_mantidas': d['afirmacoes_mantidas'], 'afirmacoes_removidas': d['afirmacoes_removidas'],
        'lacunas_essenciais': d['lacunas_essenciais'],
        'necessidades': sorted({i['necessidade'] for i in inv['itens']}),
        'candidatos_descobertos': inv['resumo'].get('DESCOBERTA', 0), 'inventario': inv['resumo'],
        'rejeitados_por_motivo': {k: sorted(set(v)) for k, v in rej.items()},
        'decisoes_complemento': [x for x in d['decisoes'] if x['acao'] == 'PRODUZIR_COMPLEMENTO'],
        'escolhidos': cob.get('escolhidos'), 'modalidades_escolhidas': sorted({v['kind'] + ':' + (v['fonte'] or '') for v in (cob.get('escolhidos') or {}).values()}),
        'conflitos_resolvidos_por_rodada': [{'rodada': r['rodada'], 'lacunas': r['lacunas'], 'removidas_no_planejamento': (r['planejamento'] or {}).get('opcoes_removidas')} for r in cob.get('rodadas', [])],
        'afirmacoes_reorganizadas': cob.get('afirmacoes_reorganizadas'),
        'replanejamento_temporal': {'status': tmp.get('status'), 'recuperacao': [{k: v for k, v in x.items() if k != 'rodadas'} for x in tmp.get('recuperacao', [])]},
        'capacidade_revisada_s': d['capacidade_revisada_s'], 'capacidade_selecionada_s': cob.get('capacidade_s'),
        'eficiencia_diretor': d['eficiencia'], 'comparacao_quantitativa': {'linha_de_base_sem_otimizacao': base, 'diretor_otimizado': otim},
        'execucoes_orquestrador': execs, 'resultado_final': 'PLANO_PRONTO' if erro is None else 'DIAGNOSTICO', 'diagnostico': erro,
        'simulado': ['provedores', 'visao', 'nativos', 'narracao'], 'publish': False,
    }


def main(a=None):
    a = list(sys.argv[1:] if a is None else a)
    from scripts.midia_sintetica_casos_e405 import gerar
    gerar()
    out = Path(a[0]) if a else REPO / 'docs/arquitetura/evidencias_e405_r3/casos_contrastantes.json'
    out.parent.mkdir(parents=True, exist_ok=True)
    res = {'schema': 'coringa.e405.casos_contrastantes.v1', 'publish': False, 'casos': [caso(n) for n in CASOS]}
    out.write_text(json.dumps(res, ensure_ascii=False, indent=2, default=str), encoding='utf8')
    for c in res['casos']:
        print(c['caso'], c['pauta'], c['resultado_final'], c['comparacao_quantitativa'])
    return res


if __name__ == '__main__':
    main()
