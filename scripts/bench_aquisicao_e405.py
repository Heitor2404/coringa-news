"""§737 — comparativo determinístico da aquisição (antes/depois), SEM rede.

Executa o MESMO cenário sintético (fila local longa, fontes externas, uma fonte
indisponível, cache incompatível, adiamento externo, prazo de sessão com relógio
controlado) contra uma versão do ``DiretorAquisicao`` carregada de um caminho
de repositório. Os números são de FIXTURE, não de produção.

    python -m scripts.bench_aquisicao_e405 <repo_antes> <repo_depois> [saida.json]
"""
import importlib.util
import json
import sys
from pathlib import Path


def carregar(repo):
    repo = Path(repo).resolve()
    sys.path.insert(0, str(repo))
    for k in [k for k in sys.modules if k == 'src' or k.startswith('src.')]:
        del sys.modules[k]
    spec = importlib.util.spec_from_file_location('aq_' + repo.name, repo / 'src/v4/aquisicao_dirigida_e405.py')
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    sys.path.remove(str(repo))
    return m


def cenario(AQ, prazo=1200.0, n_needs=6, n_local=120):
    rel = {'t': 0.0}
    vistos = []
    ext_ok = {f'ext-n{i}-1' for i in range(n_needs)}

    def c(i, fonte='biblioteca_v3'):
        return {'fonte': fonte, 'source_id': str(i), 'tipo': 'foto', 'titulo': 'river delta aerial', 'descricao': 'river delta aerial'}

    def inspecionar(cand, n):
        local = cand['fonte'] == 'biblioteca_v3'
        if rel['t'] >= prazo and local:
            return {'estado': 'ORCAMENTO', 'motivo': 'ANALISE_COMPATIVEL_NAO_DISPONIVEL'}
        vistos.append((n['id'], cand['fonte'], cand['source_id'], rel['t']))
        rel['t'] += 25.0 if local else 40.0
        if cand['source_id'] == 'adiado':
            return {'estado': 'ORCAMENTO', 'motivo': 'ADIADO_ANGULO_COM_NEGATIVAS_REVISADAS'}
        if local and int(cand['source_id'].split('-')[-1]) % 3 == 0:
            return {'estado': 'ORCAMENTO', 'motivo': 'ANALISE_COMPATIVEL_NAO_DISPONIVEL'}
        if cand['source_id'] in ext_ok:
            return {'estado': 'PERTINENTE_PRIVADO', 'necessidade_id': n['id'], 'revisao_id': 'r', 'publicar': False, 'direitos_aprovados': False}
        return {'estado': 'INSUFICIENTE', 'motivo': 'SEM_PERTINENCIA'}

    def buscar(n, somente_video=False):
        rel['t'] += 3.0
        return [c('adiado', 'commons')] + [c(f'ext-{n["id"]}-{k}', 'commons') for k in range(3)], [{'fonte': 'commons', 'consulta': n['id'], 'estado': 'OK'}]

    def referencias(n):
        rel['t'] += 1.0
        raise OSError('fonte indisponivel')

    needs = [{'id': f'n{i}', 'fatos': ['f'], 'mostrar': 'river delta aerial', 'sujeito': 'river delta', 'necessidade': 'registro',
              'evidencia_visual': 'estatica', 'pesquisa': {'consultas_en': ['river delta aerial']}, 'referencias_commons': ['https://x/ref']}
             for i in range(n_needs)]
    case = {'chapters': [{'speech': ' '.join(['p'] * 60), 'needs': [n['id']]} for n in needs]}
    kw = dict(local=lambda n: [c(f'{n["id"]}-{k}') for k in range(n_local)], inspecionar=inspecionar,
              planejar=lambda s: ({}, {'lacunas': []}), pode_continuar=lambda: rel['t'] < prazo, buscar=buscar, referencias=referencias)
    try:
        amb = AQ.Ambiente(**kw, relogio=lambda: rel['t'])
    except TypeError:
        amb = AQ.Ambiente(**kw)
    d = AQ.DiretorAquisicao(case, needs, amb)
    r = d.executar()
    no_prazo = [v for v in vistos if v[3] < prazo]
    ext = [v for v in no_prazo if v[1] != 'biblioteca_v3']
    primeira_ext = next((v[3] for v in no_prazo if v[1] != 'biblioteca_v3'), None)
    return {'inspecoes_no_prazo': len(no_prazo), 'inspecoes_externas_no_prazo': len(ext), 'inspecoes_locais_no_prazo': len(no_prazo) - len(ext),
            'segundo_da_primeira_inspecao_externa': primeira_ext, 'aprovacoes': r['contadores']['aprovacoes'],
            'necessidades_com_aprovacao': sum(1 for x in r['cobertura'] if x['estado'] == 'CANDIDATO_PRIVADO_REVISADO'),
            'rejeicoes_contadas': r['contadores']['rejeicoes'], 'adiadas_sem_revisao': r['contadores'].get('adiadas_sem_revisao', 0),
            'parada': r['parada'], 'classes_resultado': r.get('classes_resultado'), 'telemetria_disponivel': 'telemetria' in r}


def main(argv=None):
    a = sys.argv[1:] if argv is None else argv
    out = {'schema': 'coringa.e405.bench_aquisicao.v1', 'publicar': False, 'natureza': 'FIXTURE_SINTETICA_SEM_REDE',
           'cenario': {'prazo_s': 1200, 'necessidades': 6, 'locais_por_necessidade': 120, 'custo_local_s': 25, 'custo_externo_s': 40,
                       'fonte_indisponivel': 'referencias', 'adiamento_externo': True, 'cache_incompativel_local': '1/3'},
           'antes': cenario(carregar(a[0])), 'depois': cenario(carregar(a[1]))}
    s = json.dumps(out, ensure_ascii=False, indent=2)
    if len(a) > 2:
        Path(a[2]).write_text(s + '\n', encoding='utf8')
    print(s)


if __name__ == '__main__':
    main()
