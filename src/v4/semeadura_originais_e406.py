"""E406 — generic seeding of already acquired originals into a production.

Before: every reuse of a vault original needed a hand-written script with the
release id, asset ids and hashes pinned in code (qa_reuso_cientifico_e405,
seed_scientific). Now a launch request DECLARES the originals; this module
verifies and inserts them through one contract, for any niche:

    vault asset (exact id + digest) -> SHA/MD5/bytes/decode re-check ->
    individual licence receipt check -> canonical V3 package (library +
    receipt analysis) -> acquisition journal of the run (deduplicated by SHA)

Nothing is downloaded from the origin again, nothing is approved: the
director still reviews the original and its windows through the normal
route. Licence compatibility is a declared individual receipt, never the
owner's final rights approval.
"""
from __future__ import annotations

import hashlib
import json
import re
import zipfile
from pathlib import Path

SCHEMA = 'coringa.e406.semeadura.v1'
LIC_OK = {'https://creativecommons.org/licenses/by/4.0': 'CC BY 4.0', 'https://creativecommons.org/publicdomain/zero/1.0': 'CC0 1.0'}


def _md5(p):
    with open(p, 'rb') as f:
        return hashlib.file_digest(f, 'md5').hexdigest()


def _sha(p):
    with open(p, 'rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def recibo_figshare(receipt):
    """Normalize a verified scientific receipt (Figshare file of an article or of
    a publisher supplement) and check the individual licence declaration."""
    ind = receipt.get('individual_receipt') or receipt
    lic = str(ind.get('license_url') or '').rstrip('/')
    if lic.startswith('http://'):
        lic = 'https://' + lic[7:]
    if lic not in LIC_OK:
        raise ValueError('E406-LICENCA-INDIVIDUAL-INCOMPATIVEL')
    authors = ind.get('authors')
    if not isinstance(authors, list) or not authors or not all(isinstance(a, str) and a.strip() for a in authors):
        raise ValueError('E406-AUTORIA-AUSENTE')
    doi = ind.get('doi')
    if not isinstance(doi, str) or not re.fullmatch(r'10\.\d{4,9}/\S+', doi):
        raise ValueError('E406-DOI')
    for k in ('file_id', 'article_id', 'bytes'):
        if type(ind.get(k)) is not int or ind[k] <= 0:
            raise ValueError('E406-RECIBO-' + k.upper())
    if not re.fullmatch('[0-9a-f]{32}', str(ind.get('md5') or '')) or not re.fullmatch('[0-9a-f]{64}', str(ind.get('metadata_sha256') or '')):
        raise ValueError('E406-RECIBO-CHECKSUM')
    if receipt.get('publish') is not False or receipt.get('coverage_credit') is not False:
        raise ValueError('E406-RECIBO-ESCOPO')
    return {**ind, 'license_url': lic}, LIC_OK[lic]


def verificar_original(video, receipt):
    """Re-check bytes against the receipt (never trust the vault blindly)."""
    from scripts.qa_documentario_geografia_e219 import probe
    ind, lic = recibo_figshare(receipt)
    video = Path(video)
    sha = _sha(video)
    if receipt.get('sha256') not in (None, sha) or video.stat().st_size != ind['bytes'] or _md5(video) != ind['md5']:
        raise ValueError('E406-ORIGINAL-DIVERGENTE')
    w, h, dur = probe(video)
    if min(w, h) < 720 or not dur or dur < 3:
        raise ValueError('E406-ORIGINAL-QUALIDADE')
    if receipt.get('duration_s') is not None and abs(dur - float(receipt['duration_s'])) > .15:
        raise ValueError('E406-ORIGINAL-DURACAO')
    return {'sha256': sha, 'width': w, 'height': h, 'duration_s': dur, 'bytes': ind['bytes'], 'md5': ind['md5'], 'licenca': lic}


def pacote_de_original(video, receipt, work):
    """Build the canonical, restorable V3 package of one verified original."""
    from src.v3.biblioteca import Biblioteca
    from src.v3 import pacote_biblioteca as PB
    from src.v4 import fontes_cientificas as FC
    from src.v4.formatos import ponte_cobertura_filme as PF, filme_editorial as FE
    work = Path(work); work.mkdir(parents=True, exist_ok=True)
    meta = verificar_original(video, receipt)
    ind, lic = recibo_figshare(receipt)
    page = 'https://doi.org/' + ind['doi']
    credit = ', '.join(ind['authors']) + ' (' + lic + ')'
    rec = {'provedor': 'figshare', 'article_id': ind['article_id'], 'file_id': ind['file_id'], 'doi': ind['doi'], 'file_name': ind.get('name'),
           'authors': ind['authors'], 'licenca_url': ind['license_url'], 'metadata_sha256': ind['metadata_sha256'], 'md5_declarado': ind['md5'],
           'bytes': ind['bytes'], 'direitos': 'PENDENTE_AUDITORIA_INDIVIDUAL'}
    titulo = str(ind.get('title') or receipt.get('supplement') or ind.get('name'))
    desc = str(ind.get('description') or '')[:8000]
    c = {'fonte': 'figshare', 'source_id': f"{ind['article_id']}:{ind['file_id']}", 'tipo': 'video', 'titulo': titulo, 'descricao': desc,
         'pagina': page, 'url': ind.get('url'), 'licenca': lic, 'credito': credit, 'direitos': 'DECLARACAO_INDIVIDUAL_PENDENTE_AUDITORIA',
         'recibo_cientifico': rec, 'publicar': False}
    FC.receipt_choices(c)
    acq = {'width': meta['width'], 'height': meta['height'], 'duration_s': meta['duration_s'], 'sha256': meta['sha256'], 'bytes': meta['bytes'],
           'url_adquirida': c['url'], 'status': 'BYTES_VERIFIED_SEMANTICS_PENDING'}
    if not FE.recibo_documental_valido(PF.licenca_documental(c, acq) or {}):
        raise ValueError('E406-PONTE-DIREITOS')
    lib = Biblioteca(db=work / 'catalogo.sqlite3', armazem=work / 'biblioteca')
    try:
        saved = lib.ingerir(Path(video), {'titulo': titulo, 'desc': desc, 'url': c['url'], 'pagina': page, 'fonte': 'figshare',
                                          'wh': [meta['width'], meta['height']], 'licenca_prova': lic + ' declarada individualmente; revisao final pendente'})
        mid = saved['id']
        key = 'documental:recibo:' + hashlib.sha256(page.encode()).hexdigest()
        lib.gravar_analise(meta['sha256'], key, {'publicar': False, 'direitos_aprovados': False, 'aquisicao': acq, 'fonte': 'figshare', 'pagina': page,
                                                 'licenca_declarada': lic, 'credito_declarado': credit, 'recibos': {'recibo_cientifico': rec}}, origem='E258')
        pkg = work / ('pacote-' + mid)
        PB.exportar(lib, [mid], pkg, incluir_analises_privadas=True)
    finally:
        lib.fechar()
    z = work / (mid + '.zip')
    with zipfile.ZipFile(z, 'w', compression=zipfile.ZIP_STORED) as f:
        for p in sorted(pkg.iterdir()):
            f.write(p, p.name)
    return mid, z, {**meta, 'id': mid, 'pagina': page, 'credito': credit, 'titulo': titulo}


def shas_no_diario(dst):
    """Original SHAs already present in the run's acquisition journal packages."""
    out = {}
    for idx in sorted(Path(dst, 'pacotes').glob('*/index.json')):
        try:
            for a in json.loads(idx.read_text(encoding='utf8')).get('arquivos') or []:
                if re.fullmatch('[0-9a-f]{64}', str(a.get('sha256') or '')):
                    out[a['sha256']] = idx.parent.name
        except (OSError, ValueError):
            continue
    return out


def inserir_no_diario(dst, video, receipt, work):
    """Insert one verified original into the journal unless its SHA is already
    there (global dedup by content, not by name or URL)."""
    from src.v3 import pacote_biblioteca as PB
    sha = _sha(video)
    known = shas_no_diario(dst)
    if sha in known:
        return {'status': 'JA_PRESENTE_NO_ACERVO', 'sha256': sha, 'pacote': known[sha], 'origem_requisicoes': 0}
    mid, z, meta = pacote_de_original(video, receipt, work)
    target = Path(dst) / 'pacotes' / mid
    if target.exists():
        raise ValueError('E406-PACOTE-COLISAO')
    target.parent.mkdir(parents=True, exist_ok=True)
    PB.extrair_checkpoint(z, target, expected_sha256=_sha(z))
    idx = json.loads((target / 'index.json').read_text(encoding='utf8'))
    if [a['sha256'] for a in idx['arquivos']] != [sha]:
        raise ValueError('E406-PACOTE-ORIGINAL')
    return {'status': 'INSERIDO_SEM_APROVACAO', 'sha256': sha, 'pacote': mid, 'origem_requisicoes': 0,
            **{k: meta[k] for k in ('width', 'height', 'duration_s', 'licenca', 'pagina')}}
