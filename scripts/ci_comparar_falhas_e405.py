"""Offline CI gate (P24/P25, 3ª rodada): fail only on NEW problems, never hide one.

    python -m scripts.ci_comparar_falhas_e405 pytest.xml base-falhas.txt [--base-xml base.xml] [--obrigatorios lista.txt]

* identifiers are kept COMPLETE (``file::Class::test[param]``): a new failing
  variant of a test whose other variant already failed is a new failure;
* outcomes are distinguished: failure, error, collection error, skipped;
* an empty or truncated suite is never equivalent to the baseline;
* mandatory integration/render tests must have RUN and passed (a skip caused
  by a missing Chrome, FFmpeg or Remotion is a failure of the gate);
* tests present in the baseline and absent now are reported.
Never edits tests.
"""
from __future__ import annotations

import sys
import xml.etree.ElementTree as ET
from pathlib import Path

MIN_PROPORCAO = 0.95


def _id(tc) -> str:
    cls = tc.get('classname', '')
    name = tc.get('name', '')
    if not cls:  # collection error entries
        return name.replace('.', '/') + '.py'
    parts = cls.split('.')
    # classname = tests.test_x[.Classe] -> tests/test_x.py[::Classe]
    k = next((i for i, p in enumerate(parts) if p.startswith('test_')), len(parts) - 1)
    mod = '/'.join(parts[:k + 1]) + '.py'
    resto = parts[k + 1:]
    return '::'.join([mod, *resto, name])


def resultados(xml_path) -> dict:
    """{full test id: 'passed'|'failed'|'error'|'collection_error'|'skipped'}"""
    out = {}
    for tc in ET.parse(xml_path).getroot().iter('testcase'):
        tid = _id(tc)
        if tc.find('failure') is not None:
            st = 'failed'
        elif tc.find('error') is not None:
            e = tc.find('error')
            st = 'collection_error' if not tc.get('classname') or 'collection' in (e.get('message') or '').lower() else 'error'
        elif tc.find('skipped') is not None:
            st = 'skipped'
        else:
            st = 'passed'
        out[tid] = st
    return out


def falhas(xml_path) -> set:
    """Full ids (parametrization preserved) of failures, errors and collection errors."""
    return {k for k, v in resultados(xml_path).items() if v in ('failed', 'error', 'collection_error')}


def comparar(atual: dict, pre: set, *, base: dict | None = None, obrigatorios=()) -> dict:
    ruins = {k for k, v in atual.items() if v in ('failed', 'error', 'collection_error')}
    novas = sorted(ruins - pre)
    rep = {'executados': sum(v != 'skipped' for v in atual.values()), 'total': len(atual),
           'falhas': sorted(k for k in ruins if atual[k] == 'failed'), 'erros': sorted(k for k in ruins if atual[k] == 'error'),
           'erros_coleta': sorted(k for k in ruins if atual[k] == 'collection_error'),
           'ignorados': sum(v == 'skipped' for v in atual.values()), 'novas': novas, 'preexistentes_agora_ok': sorted(pre - ruins),
           'ausentes': [], 'obrigatorios_nao_executados': [], 'motivos_reprovacao': []}
    if not atual or rep['executados'] == 0:
        rep['motivos_reprovacao'].append('SUITE_VAZIA')
    if base is not None:
        exec_base = sum(v != 'skipped' for v in base.values())
        rep['ausentes'] = sorted(k for k, v in base.items() if v == 'passed' and k not in atual)
        if exec_base and rep['executados'] < MIN_PROPORCAO * exec_base:
            rep['motivos_reprovacao'].append(f'SUITE_INCOMPLETA {rep["executados"]}/{exec_base}')
    for ob in obrigatorios:
        hits = {k: v for k, v in atual.items() if k == ob or k.startswith(ob + '::')}
        if not hits or any(v != 'passed' for v in hits.values()):
            rep['obrigatorios_nao_executados'].append({ob: sorted(set(hits.values())) or ['AUSENTE']})
    if rep['obrigatorios_nao_executados']:
        rep['motivos_reprovacao'].append('OBRIGATORIOS_NAO_EXECUTADOS_OU_REPROVADOS')
    if novas:
        rep['motivos_reprovacao'].append('FALHAS_NOVAS')
    rep['aprovado'] = not rep['motivos_reprovacao']
    return rep


def main(argv=None):
    a = list(sys.argv[1:] if argv is None else argv)
    xml_path, lista = a[0], a[1]
    base_xml = a[a.index('--base-xml') + 1] if '--base-xml' in a else None
    obr = a[a.index('--obrigatorios') + 1] if '--obrigatorios' in a else None
    pre = {l.strip() for l in Path(lista).read_text().splitlines() if l.strip()}
    obrigatorios = [l.strip() for l in Path(obr).read_text().splitlines() if l.strip() and not l.startswith('#')] if obr else []
    rep = comparar(resultados(xml_path), pre, base=resultados(base_xml) if base_xml else None, obrigatorios=obrigatorios)
    print('EXECUTADOS', rep['executados'], 'IGNORADOS', rep['ignorados'], 'FALHAS', len(rep['falhas']), 'ERROS', len(rep['erros']),
          'ERROS_COLETA', len(rep['erros_coleta']), 'PREEXISTENTES', len(pre), 'NOVAS', len(rep['novas']),
          'PREEXISTENTES_AGORA_OK', len(rep['preexistentes_agora_ok']), 'AUSENTES', len(rep['ausentes']))
    for n in rep['novas']:
        print('NOVA', n)
    for n in rep['ausentes']:
        print('AUSENTE', n)
    for n in rep['obrigatorios_nao_executados']:
        print('OBRIGATORIO', n)
    for m in rep['motivos_reprovacao']:
        print('REPROVADO', m)
    return 0 if rep['aprovado'] else 1


if __name__ == '__main__':
    sys.exit(main())
