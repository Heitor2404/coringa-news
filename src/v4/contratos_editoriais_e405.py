"""R01/R02: editorial contracts for factual verification and rights.

A claim is NOT verified because it carries an https URL. Verification needs a
documentary evidence: a document whose bytes are bound by SHA-256 and that
literally contains the cited passage (normalized), the relevant date, the
unit/location when applicable, and no unresolved contradiction. Without
network, the documents are local fixtures/archives; nothing is "verified
externally" here.

A visual resource is never authorized for publication by inference: a
declared licence is recorded as declared and stays PENDING an explicit,
recorded publication authorization. Private review is not a right to
publish. These states feed the director (what may be central, what may be
used) and the production/publication gates (which remain closed by the hold).
"""
from __future__ import annotations

import hashlib
import re
import unicodedata
from pathlib import Path

SCHEMA_AFIRMACAO = 'coringa.claim.v2'
SCHEMA_RECURSO = 'coringa.visual_rights.v1'

VERIFICADA = 'VERIFICADA_DOCUMENTALMENTE'
ESTADOS_AFIRMACAO = (VERIFICADA, 'FONTE_SEM_EVIDENCIA_DOCUMENTAL', 'EVIDENCIA_NAO_CONFERE', 'CONTRADITADA', 'INCOMPLETA',
                     # 4ª rodada (verificacao_factual_e405): explicit research outcomes
                     'DOCUMENTO_INDISPONIVEL', 'EVIDENCIA_INSUFICIENTE')
LICENCAS_CONHECIDAS = ('Public domain', 'PD', 'CC0', 'CC BY 2.0', 'CC BY 3.0', 'CC BY 4.0', 'CC BY-SA 2.0', 'CC BY-SA 3.0', 'CC BY-SA 4.0',
                       'NASA PD', 'Natural Earth PD', 'USGov PD')
ATRIBUICAO_EXIGIDA = ('CC BY', 'CC BY-SA')


def _norm(s: str) -> str:
    s = unicodedata.normalize('NFKD', s or '')
    s = ''.join(c for c in s if not unicodedata.combining(c)).casefold()
    return re.sub(r'\s+', ' ', re.sub(r'[^\w%.,/-]+', ' ', s)).strip()


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def verificar_afirmacao(a: dict, *, raiz: Path | str = '.') -> dict:
    """Returns the claim with an explicit verification state and reasons."""
    raiz = Path(raiz)
    motivos = []
    for campo in ('id', 'texto', 'fonte'):
        if not a.get(campo):
            motivos.append('SEM_' + campo.upper())
    evid = a.get('evidencia_documental') or []
    if not evid:
        estado = 'FONTE_SEM_EVIDENCIA_DOCUMENTAL' if a.get('fonte') else 'INCOMPLETA'
        return {**a, 'schema': SCHEMA_AFIRMACAO, 'estado_verificacao': estado, 'motivos': motivos + ['URL_NAO_E_EVIDENCIA'], 'publicar': False}
    for e in evid:
        doc = raiz / str(e.get('documento') or '')
        if not doc.is_file():
            motivos.append('DOCUMENTO_AUSENTE'); continue
        if e.get('sha256') != _sha(doc):
            motivos.append('DOCUMENTO_SHA_DIVERGENTE'); continue
        texto = _norm(doc.read_text(encoding='utf8', errors='replace'))
        trecho = _norm(e.get('trecho') or '')
        if len(trecho) < 12 or trecho not in texto:
            motivos.append('TRECHO_NAO_ENCONTRADO_NO_DOCUMENTO')
        for chave in ('valor', 'unidade', 'data', 'local'):
            v = a.get(chave)
            if v not in (None, '') and _norm(str(v)) not in trecho:
                motivos.append(f'{chave.upper()}_NAO_SUSTENTADO_PELO_TRECHO')
    if a.get('requer_data') and not a.get('data'):
        motivos.append('SEM_DATA_RELEVANTE')
    contradicoes = [c for c in a.get('contradicoes') or [] if not c.get('resolvida')]
    if contradicoes:
        estado = 'CONTRADITADA'
    elif any(m in motivos for m in ('DOCUMENTO_AUSENTE', 'DOCUMENTO_SHA_DIVERGENTE', 'TRECHO_NAO_ENCONTRADO_NO_DOCUMENTO')) or any(m.endswith('_NAO_SUSTENTADO_PELO_TRECHO') for m in motivos):
        estado = 'EVIDENCIA_NAO_CONFERE'
    elif motivos:
        estado = 'INCOMPLETA'
    else:
        estado = VERIFICADA
    return {**a, 'schema': SCHEMA_AFIRMACAO, 'estado_verificacao': estado, 'motivos': motivos,
            'escopo_interpretacao': a.get('escopo_interpretacao') or 'LITERAL_DO_TRECHO', 'publicar': False}


def sustentavel(a: dict) -> bool:
    return a.get('estado_verificacao') == VERIFICADA


def avaliar_direitos(r: dict) -> dict:
    """Rights state of one visual resource. Never infers a licence nor a publication right."""
    lic = (r.get('licenca') or '').strip()
    faltas = [c for c in ('origem', 'proveniencia', 'sha256') if not r.get(c)]
    if not lic:
        estado = 'LICENCA_DESCONHECIDA'
    elif lic not in LICENCAS_CONHECIDAS:
        estado = 'LICENCA_NAO_RECONHECIDA'
    elif faltas:
        estado = 'PROVENIENCIA_INCOMPLETA'
    elif any(lic.startswith(p) for p in ATRIBUICAO_EXIGIDA) and not (r.get('atribuicao') or r.get('autor')):
        estado = 'ATRIBUICAO_AUSENTE'
    elif (r.get('autorizacao_publicacao') or {}).get('registro') and (r.get('autorizacao_publicacao') or {}).get('sha256') == r.get('sha256'):
        estado = 'AUTORIZADO_PUBLICACAO'
    else:
        estado = 'LICENCA_DECLARADA_PENDENTE_AUTORIZACAO'
    return {'schema': SCHEMA_RECURSO, 'sha256': r.get('sha256'), 'origem': r.get('origem'), 'autor': r.get('autor'), 'licenca': lic or None,
            'proveniencia': r.get('proveniencia'), 'transformacoes': list(r.get('transformacoes') or []),
            'atribuicao': r.get('atribuicao') or (f"{r.get('autor')} · {lic}" if r.get('autor') and lic else None),
            'estado_autorizacao': estado, 'uso_privado_permitido': estado in ('LICENCA_DECLARADA_PENDENTE_AUTORIZACAO', 'AUTORIZADO_PUBLICACAO'),
            'publicacao_permitida': estado == 'AUTORIZADO_PUBLICACAO', 'faltas': faltas}


def portao_producao(afirmacoes: list[dict], recursos: list[dict], hold: dict) -> dict:
    """Production/publication gate consumes the factual and legal states.
    The consolidation hold still closes it regardless of the contracts."""
    bloqueios = []
    for a in afirmacoes:
        if a.get('central', True) and not sustentavel(a):
            bloqueios.append({'afirmacao': a.get('id'), 'motivo': a.get('estado_verificacao')})
    for r in recursos:
        if not r.get('publicacao_permitida'):
            bloqueios.append({'recurso': r.get('sha256'), 'motivo': r.get('estado_autorizacao')})
    if hold.get('production_hold') is not False:
        bloqueios.append({'motivo': 'HOLD_DE_PRODUCAO'})
    if hold.get('publication_allowed') is not True:
        bloqueios.append({'motivo': 'PUBLICACAO_NAO_AUTORIZADA'})
    return {'producao_permitida': not bloqueios, 'publicacao_permitida': False if bloqueios else bool(hold.get('publication_allowed')),
            'bloqueios': bloqueios}
