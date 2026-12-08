"""E406 — one registry of media sources and one diagnosis of their yield.

The acquisition code for each provider already exists in several modules;
what was missing is a single, theme-independent contract that says, for every
source: what it can deliver, which rights model applies, how a file is
resolved, whether the route is integrated in the canonical director or is
still only a lead, and which LEGITIMATE alternative to use when it fails.
Public availability is never treated as permission: every route requires an
individual licence/receipt check before bytes become a candidate.

``diagnosticar`` turns the run's real yield (rendimento-fontes.json) and the
classified provider failures into a per-source status and the next route, so
an unproductive source is abandoned by decision, not by a quota.
"""
from __future__ import annotations

import json
from pathlib import Path

SCHEMA = 'coringa.e406.diagnostico_fontes.v1'

# status: CANONICA = integrated in the canonical director (discovery ->
# resolution -> individual rights -> acquisition -> integrity -> catalogue ->
# review -> reuse); PISTA = discovery only, no admissible file route yet.
FONTES = {
    'biblioteca_v3': {'modalidades': ('video', 'foto'), 'nichos': '*', 'direitos': 'RECIBO_ORIGINAL_PRESERVADO', 'resolucao': 'ARMAZEM_SHA256',
                      'status': 'CANONICA', 'modulo': 'src.v3.biblioteca'},
    'commons': {'modalidades': ('video', 'foto', 'animacao_existente'), 'nichos': '*', 'direitos': 'LICENCA_INDIVIDUAL_DECLARADA_POR_ARQUIVO',
                'resolucao': 'API_MEDIAWIKI_VARIANTE_DIRETA', 'status': 'CANONICA', 'modulo': 'src.midia'},
    'figshare': {'modalidades': ('video', 'foto'), 'nichos': ('biologia', 'geografia', 'engenharia', 'ciencia'), 'direitos': 'LICENCA_INDIVIDUAL_CC_BY_CC0_POR_ITEM',
                 'resolucao': 'API_PUBLICA_ID_ARQUIVO_MD5', 'status': 'CANONICA', 'modulo': 'src.v4.fontes_cientificas'},
    'nasa_video': {'modalidades': ('video', 'foto'), 'nichos': ('geografia', 'engenharia', 'ciencia', 'espaco'), 'direitos': 'POLITICA_NASA_COM_RECIBO',
                   'resolucao': 'API_IMAGES_NASA_ASSET', 'status': 'CANONICA', 'modulo': 'src.v4.acervo_v4'},
    'archive_video': {'modalidades': ('video',), 'nichos': ('historia', 'engenharia', 'geografia'), 'direitos': 'LICENCA_INDIVIDUAL_METADADOS_ITEM',
                      'resolucao': 'API_METADATA_ARQUIVO', 'status': 'CANONICA', 'modulo': 'src.v4.acervo_v4'},
    'usgs_pagina': {'modalidades': ('foto', 'video'), 'nichos': ('geografia', 'geologia'), 'direitos': 'DOMINIO_PUBLICO_GOVERNO_COM_RECIBO',
                    'resolucao': 'PAGINA_OFICIAL_VARIANTE', 'status': 'CANONICA', 'modulo': 'src.v4.fontes_publicas_e354'},
    'nps_gallery': {'modalidades': ('foto',), 'nichos': ('geografia', 'historia'), 'direitos': 'DOMINIO_PUBLICO_GOVERNO_COM_RECIBO',
                    'resolucao': 'GALERIA_OFICIAL', 'status': 'CANONICA', 'modulo': 'src.v4.fontes_catalogos_e405'},
    'noaa_galeria': {'modalidades': ('video', 'foto'), 'nichos': ('biologia', 'geografia', 'oceano'), 'direitos': 'POLITICA_NOAA_CREDITO_POR_CLIPE',
                     'resolucao': 'CONTROLE_PUBLICO_SEM_ARQUIVO_DIRETO_COMPROVADO', 'status': 'PISTA', 'modulo': 'src.v4.provedores_reais_e405',
                     'limitacao': 'Pagina oficial responde, mas nenhum arquivo direto admissivel foi exposto (runs 47891113129, 47893190174).'},
    'pixabay_contexto': {'modalidades': ('video',), 'nichos': '*', 'direitos': 'LICENCA_PLATAFORMA_CONTEXTO_SOMENTE', 'resolucao': 'API_CHAVE',
                         'status': 'PISTA', 'modulo': 'src.v4.formatos.stock_contextual_e381',
                         'limitacao': 'Somente contexto generico; nunca prova de acao ou fato.'},
}

# Legitimate alternatives by modality when a source fails or yields nothing.
ALTERNATIVAS = {
    'video': ('biblioteca_v3', 'commons', 'figshare', 'nasa_video', 'archive_video', 'usgs_pagina'),
    'foto': ('biblioteca_v3', 'commons', 'usgs_pagina', 'nps_gallery', 'figshare', 'nasa_video'),
    'animacao_existente': ('commons',),
}
# Classified failures (provedores_e405 / provedores_reais_e405) -> decision.
DECISAO_FALHA = {
    'LIMITE_DIARIO': 'ENCERRAR_ROTA_NESTA_EXECUCAO', 'CREDENCIAL': 'ENCERRAR_ROTA_NESTA_EXECUCAO', 'BLOQUEIO_POLITICA': 'ENCERRAR_ROTA_NESTA_EXECUCAO',
    'LIMITE_TEMPORARIO': 'REPETIR_COM_ESPERA_LIMITADA', 'SOBRECARGA': 'REPETIR_COM_ESPERA_LIMITADA', 'REDE': 'REPETIR_COM_ESPERA_LIMITADA',
    'DIREITOS_INSUFICIENTES': 'DESCARTAR_ITEM_SEM_CONTORNAR', 'METADADOS_INSUFICIENTES': 'DESCARTAR_ITEM_SEM_CONTORNAR',
    'REFERENCIA_SEM_ARQUIVO': 'USAR_ALTERNATIVA', 'ARQUIVO_INVALIDO': 'DESCARTAR_ITEM_SEM_CONTORNAR',
}


def contrato():
    """The registry itself, for reports and tests (no network)."""
    return {'schema': 'coringa.e406.registro_fontes.v1', 'fontes': FONTES, 'alternativas': ALTERNATIVAS, 'decisao_falha': DECISAO_FALHA}


def diagnosticar(rendimento, falhas=None, *, minimo_inspecoes=8):
    """Per-source status from real yield. A source that inspected enough items
    without a single approval is abandoned for the pending needs; the next
    legitimate alternative is named. Nothing here acquires or approves."""
    out = {}
    for nome, x in sorted((rendimento or {}).get('fontes', rendimento or {}).items()):
        if not isinstance(x, dict):
            continue
        reg = FONTES.get(nome) or FONTES.get({'commons_video': 'commons', 'commons_video_categoria': 'commons', 'nasa': 'nasa_video'}.get(nome, ''), {})
        insp, apr = x.get('inspecionados', 0), x.get('aprovados', 0)
        if reg.get('status') == 'PISTA':
            estado = 'SOMENTE_PISTA'
        elif apr:
            estado = 'PRODUTIVA'
        elif insp >= minimo_inspecoes:
            estado = 'IMPRODUTIVA_ABANDONAR_PARA_LACUNAS_PENDENTES'
        elif x.get('erros_consulta') and not x.get('pistas'):
            estado = 'FALHA_DE_CONSULTA'
        else:
            estado = 'SEM_EVIDENCIA_SUFICIENTE'
        mods = reg.get('modalidades') or ('video',)
        alt = [a for m in mods for a in ALTERNATIVAS.get(m, ()) if a != nome and FONTES[a]['status'] == 'CANONICA']
        out[nome] = {'estado': estado, 'inspecionados': insp, 'aprovados': apr, 'segundos_brutos_aprovados': x.get('segundos_brutos_aprovados', 0),
                     'registro': reg.get('status', 'NAO_REGISTRADA'), 'alternativas': list(dict.fromkeys(alt))[:3] if estado != 'PRODUTIVA' else []}
    decisoes = []
    for f in (falhas or {}).get('falhas', []) if isinstance(falhas, dict) else []:
        cat = f.get('categoria') or f.get('classe')
        decisoes.append({'fonte': f.get('rota') or f.get('fonte'), 'categoria': cat, 'decisao': DECISAO_FALHA.get(cat, 'DIAGNOSTICAR_MANUALMENTE')})
    return {'schema': SCHEMA, 'publicar': False, 'fontes': out, 'falhas': decisoes}


def diagnosticar_raiz(raiz):
    raiz = Path(raiz)
    def j(n):
        try:
            return json.loads((raiz / n).read_text(encoding='utf8'))
        except (OSError, ValueError):
            return None
    rev = j('revisao.json') or {}
    d = diagnosticar(j('rendimento-fontes.json') or {}, rev.get('provedor_falhas'))
    (raiz / 'fontes-diagnostico-e406.json').write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding='utf8')
    return d
