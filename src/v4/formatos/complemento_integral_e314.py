"""E314: bind a registered E213 candidate to a specific reviewed gap.
Private only. Preserve the exact clip duration and never turn a failed search,
a missing file, or a model proposal into permission to animate.
"""
import math,hashlib,json
from pathlib import Path
from . import ponte_animacao_editorial as B,politica_animacao as PA,cobertura_documental as C

# E409: a deterministic data scene (registered component, anchored values,
# measured timing) has its own receipt; it is accepted ONLY for its renderer
# prefix and only with a receipt that re-hashes to the review id. The pixel
# art review still runs before the voice in the canonical route.
ORIGENS=('CURADORIA_HUMANA','INSPECAO_ASSISTIDA_PRIVADA','VERIFICACAO_DETERMINISTICA_E409')

def _origem_valida(packet):
    from . import cena_dados_e409 as CD
    o=packet.get('origem')
    if o==CD.ORIGEM:return CD.verificacao_valida(packet)
    return not str(packet.get('renderer','')).startswith(CD.PREFIXO) or o=='INSPECAO_ASSISTIDA_PRIVADA'

def source_path(source):
    p=Path(source)
    if p.is_absolute() or p.parts[:1]!=('stage_documental',) or '..' in p.parts or p.is_symlink() or not p.resolve().is_relative_to(Path('stage_documental').resolve()):
        raise ValueError('E314-CAMINHO')
    return p

def entrega(n,row,packet,*,canonical=False):
    if (n.get('necessidade')!='lacuna_explicativa' or not n.get('lacuna') or
        row.get('estado')!='LACUNA_PENDENTE' or not isinstance(packet,dict) or
        packet.get('publicar') is not False or packet.get('direitos_aprovados') is not False or
        packet.get('origem') not in ORIGENS or not _origem_valida(packet) or
        packet.get('necessidade_id')!=n['id'] or packet.get('fatos')!=n['fatos'] or
        packet.get('acao')!=n['mostrar'] or packet.get('lacuna')!=n['lacuna'] or
        packet.get('midia_adequada') is not False or
        not isinstance(packet.get('revisao_id'),str) or not packet['revisao_id'].strip() or
        not isinstance(packet.get('justificativa'),str) or len(packet['justificativa'].strip())<20):
        raise ValueError('E314-ESCOPO')
    motive=packet.get('motivo_lacuna')
    if motive=='BUSCA_SEM_REGISTRO_ADEQUADO':
        evidence=C.evidencia_lacuna(n,row)
        if not evidence['revisoes_negativas'] or not evidence['consultas_executadas']:
            raise ValueError('E314-SEM-BUSCA-REVISADA')
    if PA.decidir_complemento(midia_adequada=False,acao=n['mostrar'],lacuna=n['lacuna'],
             motivo_lacuna=motive,renderer='animation_clip:'+B.SCHEMA)!='ANIMACAO_COMPLEMENTAR_EM_QA_PRIVADA':
        raise ValueError('E314-POLITICA')
    if canonical:PA.exigir_acao_canonica(packet['renderer'],n['mostrar'])
    src=source_path(packet['local_source'])
    proof=B.verificar(packet['renderer'],src)
    if packet.get('sha256')!=proof['sha256'] or packet.get('referencia')!=proof['source']:
        raise ValueError('E314-REFERENCIA')
    proof.update(acao=n['mostrar'],lacuna=n['lacuna'],motivo_lacuna=motive,midia_adequada=False)
    span=math.ceil(proof['duration_s']*30-1e-8)/30
    entry=PA.POLICY['external_candidates'][packet['renderer']]
    shot={'id':n['id'],'type':'animation_clip','start':0.,'end':span,
          'asset':'animation_e213/'+proof['sha256']+'.mp4','animation_proof':proof,
          'animation_local_source':str(src),'animation_review':packet,
          'evidence':'explainer','source':entry['source'],'source_display':entry['credit'],
          'subject':n['sujeito'],'headline':n['mostrar'],'lead':'Ilustração explicativa','cues':[]}
    validar(shot)
    return shot

def validar(shot):
    from . import geo_temporal_intake_e448 as GT
    if GT.is_shot(shot):
        return GT.verify_shot(shot)
    PA.exigir([shot],privado=True)
    p=shot['animation_proof'];r=shot['animation_review']
    if (r.get('necessidade_id')!=shot['id'] or r.get('acao')!=p['acao'] or r.get('lacuna')!=p['lacuna'] or
        r.get('motivo_lacuna')!=p['motivo_lacuna'] or r.get('sha256')!=p['sha256'] or r.get('renderer')!=p['renderer'] or r.get('referencia')!=p['source'] or
        r.get('local_source')!=shot.get('animation_local_source') or r.get('publicar') is not False or
        r.get('direitos_aprovados') is not False or r.get('midia_adequada') is not False or
        r.get('origem') not in ORIGENS or not _origem_valida(r) or
        not r.get('fatos') or not r.get('revisao_id') or shot.get('literal_identity') or
        shot.get('assetB') or shot.get('source_in_seconds') is not None):
        raise ValueError('E314-VINCULO')
    entry=PA.POLICY['external_candidates'].get(p['renderer'],{})
    if str(p['renderer']).startswith('external_e406_'):
        ext=entry.get('external_origin') or {};review=r.get('art_review') or {}
        if str(ext.get('url','')).endswith('.svg') or entry.get('vector_receipt') is not None:
            from scripts.e432_animar import vector_binding
            vector_binding(entry)
        if str(ext.get('url','')).startswith('https://raw.githubusercontent.com/'):
            from . import github_animation_e423 as GH
            rights=ext.get('github_rights') or {}
            matches=[GH.candidate(x) for x in GH.entries() if GH.valid(x) and x['blob']==rights.get('asset_blob') and x['commit']==rights.get('commit')]
            if (len(matches)!=1 or matches[0]['url']!=ext.get('url') or matches[0]['pagina']!=ext.get('page')
                or matches[0]['licenca']!=ext.get('license') or matches[0]['autor_integral']!=ext.get('author')
                or rights.get('commercial_allowed') is not True or rights.get('publish') is not False
                or rights.get('scope')!='ASSET_SPECIFIC_DECLARATION' or rights.get('license_blob')!=matches[0]['github_asset']['license_blob']):
                raise ValueError('E423-GITHUB-RIGHTS-BINDING')
        if (r.get('external_origin')!=ext or ext.get('page')!=p.get('source') or ext.get('rights_status')!='PENDING_INDIVIDUAL_AUDIT'
            or review.get('external_page')!=ext.get('page') or review.get('sha256')!=p.get('sha256') or review.get('need_id')!=shot['id'] or review.get('publish') is not False or review.get('status')!='PASS'
            or set(review.get('rules') or {})!={'fact','action','labels','composition','quality','conceptual'} or any(v!='PASS' for v in review['rules'].values())
            or hashlib.sha256(json.dumps(review,sort_keys=True,ensure_ascii=False).encode()).hexdigest()!=r.get('revisao_id')):raise ValueError('E406-EXTERNAL-REVIEW-BINDING')
    actual=B.verificar(p['renderer'],source_path(shot['animation_local_source']))
    if any(p.get(k)!=v for k,v in actual.items()):raise ValueError('E314-PROVA')
    return actual

def preparar(shot,public_root):
    from . import geo_temporal_intake_e448 as GT
    if GT.is_shot(shot):
        import copy,shutil
        # Register exact bytes in the run-local policy read by Remotion,
        # preserve the typed review on props for delivery re-verification.
        p=GT.verify_shot(shot,persist=True)
        root=Path(public_root).resolve();dst=(root/shot['asset']).resolve()
        if not dst.is_relative_to(root):raise ValueError('E448-COPY-PATH')
        dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source_path(shot['animation_local_source']),dst)
        if B.sha(dst)!=p['sha256']:raise ValueError('E448-COPY-HASH')
        return copy.deepcopy(shot)
    validar(shot)
    p=shot['animation_proof']
    out=B.preparar(p['renderer'],source_path(shot['animation_local_source']),public_root,
        cid=shot['id'],acao=p['acao'],lacuna=p['lacuna'],motivo_lacuna=p['motivo_lacuna'],
        midia_adequada=False,start=shot['start'])
    if out['end']!=shot['end'] or out['animation_proof']!=p:raise ValueError('E314-TEMPO-OU-PROVA')
    return out


def selecionar_registrado(n,row,candidatos):
    """E403: choose from reviewed, restored candidates, not a theme template.
    A review is bound to the current need and exact facts. Existing real media
    and geographic delegation always win. Ambiguity never triggers a render.
    """
    result={'decisao':'REPLANEJAR','rejeitados':[],'publicar':False,
            'pronto_para_render':False,'aprovacao_visual':'PENDENTE'}
    if row.get('estado')=='CANDIDATO_PRIVADO_REVISADO':
        return {**result,'decisao':'USAR_MIDIA_REAL'},None
    if row.get('estado')=='DELEGAR_ATLAS':
        return {**result,'decisao':'ATLAS'},None
    if row.get('estado')!='LACUNA_PENDENTE' or n.get('necessidade')!='lacuna_explicativa':
        return result,None
    valid={}
    for packet in candidatos:
        if not isinstance(packet,dict) or packet.get('necessidade_id')!=n.get('id'):
            continue
        key=packet.get('renderer')
        try:
            # The original evidence and rights checks stay authoritative.
            clip=entrega(n,row,packet,canonical=True)
            proof=clip['animation_proof']
            if proof.get('clean_layout') not in ('E402_CLEAN_TAIWAN_PRIVATE','E402_EXPANDED_TAIWAN_PRIVATE','E402_REFERENCE_NATIVE_PRIVATE'):
                raise ValueError('E403-SEM-EXPORTACAO-LIMPA')
            digest=proof['sha256']
            if digest in valid and valid[digest][0]!=packet:
                raise ValueError('E403-REVISOES-CONFLITANTES')
            valid[digest]=(packet,clip)
        except (ValueError,KeyError,TypeError,OSError) as exc:
            result['rejeitados'].append({'renderer':key,'motivo':str(exc)[:200]})
            if str(exc)=='E403-REVISOES-CONFLITANTES':
                return {**result,'decisao':'REVISAR_AMBIGUIDADE'},None
    if len(valid)!=1:
        if valid:result['decisao']='REVISAR_AMBIGUIDADE'
        return result,None
    packet,clip=next(iter(valid.values()))
    return {**result,'decisao':'COMPLEMENTO_PRIVADO_VERIFICADO',
            'renderer':packet['renderer'],'sha256':clip['animation_proof']['sha256'],
            'duracao_s':clip['end'],'revisao_id':packet['revisao_id']},clip

def selecionar_registrados(report, revisoes, fontes):
    """E403: choose available registered clean clips from independently reviewed
    obligations, not a renderer name in the director's output.
    A review is still required; missing media is never permission to animate.
    Returns E314 packets for E254, with no publication or approval.
    """
    if report.get('publish') is not False:
        raise ValueError('E403-ROTEAMENTO-PRIVADO')
    rows={r['necessidade_id']:r for r in report['cobertura']}
    needs=report['triagem']
    if len(rows)!=len(report['cobertura']) or len({n['id'] for n in needs})!=len(needs):
        raise ValueError('E403-ROTEAMENTO-IDS')
    packets={};audit=[];used=set()
    for n in needs:
        i=n['id'];row=rows.get(i,{})
        entry={'id':i,'publicar':False,'pronto_para_render':False}
        if row.get('estado') in ('CANDIDATO_PRIVADO_REVISADO','DELEGAR_ATLAS'):
            audit.append({**entry,'status':'PRESERVAR_ROTA_EXISTENTE'});continue
        if n.get('necessidade')!='lacuna_explicativa' or row.get('estado')!='LACUNA_PENDENTE':
            audit.append({**entry,'status':'REPLANEJAR_REGISTRO'});continue
        review=revisoes.get(i) or {}
        if ('renderer' in review or 'local_source' in review or 'sha256' in review
                or review.get('necessidade_id')!=i or review.get('acao')!=n.get('mostrar')
                or review.get('fatos')!=n.get('fatos') or review.get('lacuna')!=n.get('lacuna')
                or review.get('midia_adequada') is not False or review.get('publicar') is not False
                or review.get('direitos_aprovados') is not False
                or review.get('origem') not in ('CURADORIA_HUMANA','INSPECAO_ASSISTIDA_PRIVADA')):
            audit.append({**entry,'status':'REVISAR_LACUNA'});continue
        # E314 rechecks negative media evidence for a search-based gap.
        eligible=[];rejected=[]
        for key,registered in PA.POLICY['external_candidates'].items():
            if (registered.get('status')!='CANDIDATO' or not registered.get('clean_layout')
                    or n['mostrar'] not in registered.get('routing_actions',registered.get('allowed_actions',[]))):
                continue
            digest=registered['reference_sha256']
            source=fontes.get(key)
            if not source or digest in used:
                rejected.append({'renderer':key,'reason':'BYTES_AUSENTES_OU_REPETIDOS'});continue
            packet={**review,'renderer':key,'sha256':digest,'referencia':registered['source'],'local_source':str(source)}
            try:
                clip=entrega(n,row,packet,canonical=True)
            except (ValueError,KeyError,TypeError,OSError) as exc:
                rejected.append({'renderer':key,'reason':str(exc)[:160]});continue
            eligible.append((packet,clip))
        if len(eligible)!=1:
            audit.append({**entry,'status':'REVISAR_AMBIGUIDADE' if eligible else 'REPLANEJAR_SEM_CLIPE_VALIDO','rejeitados':rejected});continue
        packet,clip=eligible[0];packets[i]=packet;used.add(packet['sha256'])
        audit.append({**entry,'status':'CANDIDATO_PRIVADO_VERIFICADO','renderer':packet['renderer'],
                      'sha256':packet['sha256'],'duration_s':clip['end']-clip['start'],'rejeitados':rejected})
    return packets,{'publish':False,'routes':audit,'visual_approval':'PENDING','render_authorized':False}

