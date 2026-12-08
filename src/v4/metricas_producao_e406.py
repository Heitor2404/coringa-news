"""E406 — one comparable measurement per production attempt (no secrets).

Reads only the artifacts the canonical route already writes. It distinguishes
UNIQUE useful seconds actually selected for the cut (distinct original SHA and
interval) from raw activity (inspections, HTTP, bytes, vision calls), and
reuse (originals and analyses recovered from the private vault) from new
acquisition. It never credits coverage, approves media or changes a gate.

    python -m src.v4.metricas_producao_e406 <stage_dir>
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

SCHEMA = 'coringa.e406.metricas_producao.v1'
REAL = ('video', 'photo')
NATIVO = ('animation_clip', 'atlas_map')


def _j(p):
    try:
        return json.loads(Path(p).read_text(encoding='utf8'))
    except (OSError, ValueError):
        return None


def medir(raiz):
    raiz = Path(raiz)
    rev = _j(raiz / 'revisao.json') or {}
    cob = _j(raiz / 'direcao-cobertura.json') or {}
    plano = _j(raiz / 'plano-adaptativo-e405.json') or {}
    integ = _j(raiz / 'integral.json') or {}
    med = _j(raiz / 'reserva-aquisicao-medicao.json') or {}
    qa = _j(raiz / 'qa.json') or {}
    rec = _j(raiz / 'recuperacao-prevoz-e405.json') or {}
    der = _j(raiz / 'complementos-derivados-e406.json') or {}
    dec = [d for d in cob.get('decisions') or [] if d.get('route')]
    real = [d for d in dec if d['route'] in REAL]
    nativo = [d for d in dec if d['route'] in NATIVO]
    diretor = (rev.get('diretor_aquisicao') or {})
    cont = diretor.get('contadores') or {}
    tel = rev.get('telemetria_visao') or []
    out = {
        'schema': SCHEMA, 'publicar': False, 'credito_cobertura': False,
        'cobertura': {
            'plano_aplicado': plano.get('applied'), 'motivo_plano': plano.get('reason'),
            'capacidade_viavel_s': plano.get('feasible_capacity_s', plano.get('verified_capacity_s')),
            'segundos_reais_selecionados': round(sum(d.get('capacity_s') or 0 for d in real), 3),
            'segundos_complementares_selecionados': round(sum(d.get('capacity_s') or 0 for d in nativo), 3),
            'planos_reais': len(real), 'planos_complementares': len(nativo),
            'unidades_centrais_faltantes': plano.get('missing_core_units'),
            'slots_por_evidencia': (plano.get('slots_e406') or {}).get('slots_total'),
            'reconstrucoes_explicativas': plano.get('reconstrucoes_explicativas') or [],
            'complementos_derivados': len(der.get('necessidades') or []),
            # Sanitized editorial diagnosis (unit ids and reasons only).
            'unidades_selecionadas': plano.get('selected_units'),
            'unidades_omitidas': [(x.get('unit'), x.get('reason')) for x in plano.get('skipped_units') or []],
            'diagnostico_unidades': plano.get('diagnostico_unidades'),
            'decisoes_derivacao': [(d.get('unidade'), d.get('resultado')) for d in der.get('decisoes') or []],
            'fracao_reconstrucao': plano.get('fracao_reconstrucao'),
        },
        'aquisicao': {
            'inspecoes': cont.get('inspecoes'), 'aprovacoes': cont.get('aprovacoes'), 'rejeicoes': cont.get('rejeicoes'),
            'buscas': cont.get('buscas_rotas'), 'duplicatas_evitadas_fila': cont.get('duplicatas_fila'),
            'pendentes_sem_revisao': cont.get('pendentes_sem_revisao'), 'parada': diretor.get('parada'),
            'chamadas_visao': len(tel) if isinstance(tel, list) else None,
            'http': med.get('http'), 'bytes': med.get('actual_bytes'),
            'reusos_bytes': rev.get('reusos_bytes'), 'reusos_analises': rev.get('reusos_analises'),
            'reusos_observacoes_pixels': rev.get('reusos_observacoes_pixels'),
        },
        'recuperacao_prevoz': {k: rec.get(k) for k in ('status', 'motivo', 'novas_revisoes')} if rec else None,
        'resultado': {
            'pronto_para_tts': integ.get('pronto_para_tts'), 'pronto_para_render': integ.get('pronto_para_render_privado'),
            'motivo': integ.get('motivo'), 'duracao_voz_s': integ.get('duracao_voz'),
            'filme_s': qa.get('duration'), 'filme_sha256': qa.get('video_sha256'),
        },
    }
    b = out['aquisicao']['bytes']; s = out['cobertura']['segundos_reais_selecionados']
    out['eficiencia'] = {'bytes_por_segundo_real_util': round(b / s) if b and s else None}
    return out


def main(a=None):
    a = list(sys.argv[1:] if a is None else a)
    if len(a) != 1:
        raise SystemExit(__doc__)
    try:
        from src.v4 import registro_fontes_e406 as RF
        fontes = RF.diagnosticar_raiz(a[0])['fontes']
    except Exception as exc:  # noqa: BLE001 - diagnosis must never hide the measurement
        fontes = {'erro': type(exc).__name__}
    m = medir(a[0]); m['fontes'] = fontes
    Path(a[0], 'metricas-producao-e406.json').write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding='utf8')
    print('E406 METRICAS ' + json.dumps({k: m[k] for k in ('cobertura', 'aquisicao', 'recuperacao_prevoz', 'resultado', 'eficiencia', 'fontes')}, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    main()
