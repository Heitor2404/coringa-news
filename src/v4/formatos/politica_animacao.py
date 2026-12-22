"""E211 — policy shared with the final compositor. A technical pass is not visual approval."""
from __future__ import annotations
import json,subprocess
from pathlib import Path

ROOT=Path(__file__).resolve().parents[3]
POLICY=json.loads((ROOT/'motor4/remotion/src/formatos/animation-policy.json').read_text(encoding='utf8'))
LEGACY=POLICY['legacy_mode']

def quarantined(renderer,sha256=None):
    q=POLICY['editorial_quarantine']
    return (any(str(renderer or '').startswith(prefix) for prefix in q['blocked_renderer_prefixes'])
            or (sha256 is not None and sha256 in q['blocked_sha256']))

def native_generation_allowed():
    return POLICY['editorial_quarantine']['native_generation']=='HUMAN_CERTIFIED'

def chave(shot):
    tipo=shot.get('type')
    if tipo=='mechanism':
        return 'mechanism:'+str(shot.get('mechanism') or '')
    if tipo=='scene_graph':
        return 'scene_graph:'+str((shot.get('scene_graph') or {}).get('schema') or '')
    if tipo=='cad_preview':
        return 'cad_preview'
    if tipo=='animation_clip':
        return 'animation_clip:'+str((shot.get('animation_proof') or {}).get('schema') or '')
    return None

def avaliar(shots, *, modo=None, privado=False, preview=True):
    """Reject legacy/unknown renderer by default, including manual/cached plans.
    A legacy QA exception is explicit, private and never an editorial candidate.
    """
    rotas=[]; bloqueios=[]
    if modo not in (None, 'EDITORIAL', LEGACY):
        bloqueios.append({'codigo':'A-MODO-INVALIDO','cena':'-','motivo':'modo visual desconhecido'})
    if modo==LEGACY and not (privado and preview):
        bloqueios.append({'codigo':'A-QA-PRIVADO','cena':'-','motivo':'regressão histórica somente privada'})
    for s in shots:
        k=chave(s)
        if k is None:
            continue
        status=POLICY['renderers'].get(k,{}).get('status','DESCONHECIDO')
        rotas.append({'cena':s.get('id'),'renderer':k,'status':status})
        motivo=None
        if status=='DESCONHECIDO':
            motivo='renderer sem registro'
        elif status=='REPROVADO' and not (modo==LEGACY and privado and preview):
            motivo='renderer reprovado; replanejar com mídia real ou nova representação validável'
        elif status in ('LABORATORIO','CANDIDATO') and not (privado and preview):
            motivo='animação não homologada, somente avaliação privada'
        if s.get('type')=='animation_clip':
            p=s.get('animation_proof') or {}
            from . import geo_temporal_intake_e448 as GT
            if GT.is_shot(s):
                # Revalidate typed proof on manual/reloaded props as well as
                # on admission. A stale local registry entry alone is no proof.
                try:GT.verify_shot(s)
                except (ValueError,KeyError,TypeError,OSError,RuntimeError,subprocess.SubprocessError) as exc:
                    bloqueios.append({'codigo':'E448-TEMPORAL-NAO-VALIDADO','cena':s.get('id'),'motivo':str(exc)[:200]})
            e=POLICY['external_candidates'].get(p.get('renderer'),{})
            if quarantined(p.get('renderer'),p.get('sha256')) and modo!=LEGACY:
                bloqueios.append({'codigo':'E422-QUARENTENA-ARTISTICA','cena':s.get('id'),'motivo':'ativo ou familia reprovada; buscar animacao externa revisada'})
            if (e.get('status')!='CANDIDATO' or not e.get('reference_sha256')
                or (e.get('allowed_actions') is not None and p.get('acao') not in e['allowed_actions'])
                or p.get('sha256')!=e.get('reference_sha256') or p.get('run')!=e.get('reference_run')
                or p.get('frames')!=e.get('frames') or p.get('fps')!=e.get('fps')
                or p.get('dimensions')!=e.get('dimensions') or p.get('clean_layout')!=e.get('clean_layout') or p.get('publish') is not False
                or p.get('viewport')!='INTEGRAL_SEM_CROP' or p.get('status')!='CANDIDATO'
                or p.get('geometry_approval')!='PENDENTE' or p.get('midia_adequada') is not False
                or s.get('evidence')!='explainer' or s.get('asset')!='animation_e213/'+str(p.get('sha256'))+'.mp4'
                or not str(p.get('acao') or '').strip() or not str(p.get('lacuna') or '').strip()
                or p.get('motivo_lacuna') not in ('BUSCA_SEM_REGISTRO_ADEQUADO','IMPOSSIVEL_FILMAR')):
                motivo='clipe candidato sem prova registrada ou finalidade específica'
            else:
                import math
                dur=e['frames']/e['fps']
                try:
                    if abs(p['duration_s']-dur)>1e-6 or abs((s['end']-s['start'])-math.ceil(dur*30-1e-8)/30)>1e-6:
                        motivo='duração do clipe diverge da referência'
                except (KeyError,TypeError):
                    motivo='duração do clipe ausente'
        if motivo:
            bloqueios.append({'codigo':'A-ROTA-BLOQUEADA','cena':s.get('id'),'motivo':motivo})
    return {'permitido':not bloqueios,'rotas':rotas,'bloqueios':bloqueios,
            'editorial_homologado':False,  # rota permitida não homologa um filme
            'rotas_animacao_aprovadas':bool(rotas) and not bloqueios and modo!=LEGACY and all(x['status']=='APROVADO' for x in rotas),
            'aprovacao_humana':'PENDENTE'}

def exigir(shots, **kwargs):
    r=avaliar(shots,**kwargs)
    if not r['permitido']:
        raise ValueError('E211-POLITICA-VISUAL: '+json.dumps(r['bloqueios'],ensure_ascii=False))
    return r

def exigir_acao_canonica(renderer,acao):
    """Canonical E405 accepts only an explicitly reviewed action on a clean asset.
    Older laboratory clips remain isolated; never infer scope from a valid SHA.
    """
    entry=POLICY['external_candidates'].get(renderer,{})
    if quarantined(renderer,entry.get('reference_sha256')):raise ValueError('E422-QUARENTENA-ARTISTICA')
    allowed=entry.get('allowed_actions')
    routing=entry.get('routing_actions',allowed or [])
    if (entry.get('status')!='CANDIDATO' or entry.get('clean_layout') not in ('E402_CLEAN_TAIWAN_PRIVATE','E402_EXPANDED_TAIWAN_PRIVATE','E402_REFERENCE_NATIVE_PRIVATE') or
        not isinstance(acao,str) or acao not in routing or (allowed is not None and acao not in allowed)):
        raise ValueError('E405-ANIMACAO-ACAO-NAO-REGISTRADA')
    return entry

def evidencia_explicativa_registrada(proof):
    """Pinned archived evidence of baked overlays, not a new render measurement."""
    import copy,math,re
    entry=exigir_acao_canonica(proof.get('renderer'),proof.get('acao'))
    if proof.get('sha256')!=entry.get('reference_sha256') or proof.get('run')!=entry.get('reference_run') or proof.get('clean_layout')!=entry.get('clean_layout'):
        raise ValueError('E405-ANIMACAO-EVIDENCIA-VINCULO')
    record=entry.get('explanatory_evidence')
    if record is None:return None
    if (record.get('schema')!='coringa.animation.explanation.archive.v1' or record.get('publish') is not False or record.get('scope')!='BAKED_SPATIAL_ANNOTATIONS' or record.get('clip_sha256')!=proof['sha256'] or record.get('model_sha256')!=entry.get('model_sha256') or record.get('review_folder')!=entry.get('review_folder') or record.get('visual_approval')!='PENDING' or record.get('voice_alignment')!='PENDING'):
        raise ValueError('E405-ANIMACAO-EVIDENCIA-ESCOPO')
    refs=record.get('report_blobs') or {}
    if set(refs)!={'annotation-qa.json','clean-proof.json','pixel-comparison.json'} or any(not re.fullmatch('[a-f0-9]{40}',str(v)) for v in refs.values()):
        raise ValueError('E405-ANIMACAO-EVIDENCIA-RELATORIO')
    rows=record.get('annotations') or []
    if not rows or len({r.get('id') for r in rows})!=len(rows) or any(not r.get('id') or type(r.get('planned_frames')) is not int or not 0<r['planned_frames']<=entry['frames'] or r.get('visible_frames')!=r['planned_frames'] or type(r.get('max_anchor_step_px')) not in (int,float) or not math.isfinite(r['max_anchor_step_px']) or not 0<=r['max_anchor_step_px']<=35 for r in rows):
        raise ValueError('E405-ANIMACAO-EVIDENCIA-COBERTURA')
    if not 0<record.get('annotation_bbox_max_y',0)<=890 or record.get('reference_pixel_samples',0)<9 or not 0<=record.get('reference_pixel_max_mean_rgb',99)<=8:
        raise ValueError('E405-ANIMACAO-EVIDENCIA-GEOMETRIA')
    return copy.deepcopy(record)

def evidencia_fases_registrada(proof):
    """Archived frame intervals; never assert measured speech or continuous pixels."""
    import copy,re
    entry=exigir_acao_canonica(proof.get('renderer'),proof.get('acao'))
    if proof.get('sha256')!=entry.get('reference_sha256') or proof.get('run')!=entry.get('reference_run') or proof.get('clean_layout')!=entry.get('clean_layout'):
        raise ValueError('E405-FASES-VINCULO')
    record=entry.get('phase_evidence')
    if record is None:return None
    if (record.get('schema')!='coringa.animation.phases.archive.v1' or record.get('publish') is not False or
        record.get('scope') not in ('STRUCTURAL_FOCUS','ANALYTIC_SUPERPOSITION','SCHEMATIC_SEQUENCE') or
        record.get('clip_sha256')!=proof['sha256'] or record.get('reference_run')!=proof['run'] or
        record.get('review_folder')!=entry.get('review_folder') or record.get('frames')!=entry['frames'] or
        record.get('fps')!=entry['fps'] or proof.get('acao') not in (record.get('actions') or []) or
        record.get('voice_alignment')!='PENDING' or record.get('visual_approval')!='PENDING'):
        raise ValueError('E405-FASES-ESCOPO')
    refs=record.get('report_blobs') or {}
    if set(refs) not in ({'projection.json','qa.json','reference-proof.json'},{'projection.json','qa.json','clean-proof.json'}) or any(not re.fullmatch('[a-f0-9]{40}',str(v)) for v in refs.values()):
        raise ValueError('E405-FASES-RELATORIOS')
    phases=record.get('phases') or []
    cursor=0;ids=set()
    for phase in phases:
        start=phase.get('start_frame');end=phase.get('end_frame_exclusive');sid=phase.get('id')
        if (not isinstance(sid,str) or not sid or sid in ids or not isinstance(phase.get('label'),str) or not phase['label'].strip() or
            type(start) is not int or type(end) is not int or start!=cursor or not start<end<=entry['frames']):
            raise ValueError('E405-FASES-INTERVALO')
        ids.add(sid);cursor=end
    if len(phases)<2 or cursor!=entry['frames']:raise ValueError('E405-FASES-COBERTURA')
    return copy.deepcopy(record)

def decidir_complemento(*, midia_adequada: bool, acao: str, lacuna: str,
                         motivo_lacuna: str, renderer: str | None=None):
    """Routing only: caller must inspect media and establish the facts.
    No guessed geometry and no automatic substitution of rejected animation.
    """
    if not isinstance(midia_adequada,bool):
        raise ValueError('E211-MIDIA-NAO-AVALIADA')
    if midia_adequada:
        return 'USAR_MIDIA_REAL'
    if (not isinstance(acao,str) or not acao.strip() or not isinstance(lacuna,str)
            or not lacuna.strip() or motivo_lacuna not in ('BUSCA_SEM_REGISTRO_ADEQUADO','IMPOSSIVEL_FILMAR')):
        return 'PESQUISAR_OU_REPLANEJAR_MIDIA_REAL'
    status=POLICY['renderers'].get(renderer,{}).get('status')
    if status=='APROVADO':
        return 'ANIMACAO_COMPLEMENTAR'
    if status=='CANDIDATO':
        return 'ANIMACAO_COMPLEMENTAR_EM_QA_PRIVADA'
    return 'REPLANEJAR_MIDIA_REAL_OU_DECLARAR_LACUNA'


def validar_entrega_privada(props_path, video_path, qa):
    """Protect old cached artifacts at delivery; binding is technical, not artistic."""
    import hashlib
    props_path,video_path=Path(props_path),Path(video_path)
    if not props_path.is_file() or not video_path.is_file():
        raise ValueError('E211-ENTREGA-SEM-PROPS-OU-VIDEO')
    def sha(p):
        h=hashlib.sha256()
        with p.open('rb') as f:
            for block in iter(lambda:f.read(1024*1024),b''):
                h.update(block)
        return h.hexdigest()
    if qa.get('props_sha256')!=sha(props_path) or qa.get('video_sha256')!=sha(video_path):
        raise ValueError('E211-ENTREGA-HASH')
    p=json.loads(props_path.read_text(encoding='utf8'))
    if not p.get('shots') or p.get('preview') is not True or p.get('animation_policy_mode')==LEGACY:
        raise ValueError('E211-ENTREGA-LEGADO-OU-SEM-CENAS')
    return exigir(p['shots'],modo=p.get('animation_policy_mode'),privado=p.get('private_review_only') is True)
