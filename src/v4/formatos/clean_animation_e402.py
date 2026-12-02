"""Validate a clean export before registering a private candidate. No auto-promotion."""
import re
def validate_export(proof,sha):
    if (proof.get('schema')!='coringa.clean.visual.private.v1' or proof.get('publish') is not False or proof.get('technical_gate') is not True or proof.get('editorial_text_baked') is not False or proof.get('sha256')!=sha or not re.fullmatch('[a-f0-9]{64}',str(sha)) or proof.get('dimensions')!=[720,1280] or proof.get('fps')!=30 or proof.get('frames')!=240 or proof.get('stage')!=[0,315,720,785] or not isinstance(proof.get('reserved_lanes_max_rgb'),(int,float)) or not 0<=proof['reserved_lanes_max_rgb']<=8 or proof.get('visual_approval')!='PENDING'):
        raise ValueError('E402-CLEAN-PROOF')
    return {'layout':'E402_CLEAN_TAIWAN_PRIVATE','stage_1080':[0,472.5,1080,1177.5],'sha256':sha,'caption_lane':[66,1190,905,1340],'publish':False}

def validate_expanded(proof,sha):
    if (proof.get('schema')!='coringa.clean.expanded.private.v1' or proof.get('publish') is not False or proof.get('technical_gate') is not True or proof.get('errors')!=[] or proof.get('sha256')!=sha or not re.fullmatch('[a-f0-9]{64}',str(sha)) or proof.get('frames')!=240 or proof.get('stage')!=[0,300,720,900] or not isinstance(proof.get('reserved_lanes_max_rgb'),(int,float)) or not 0<=proof['reserved_lanes_max_rgb']<=8 or proof.get('visual_approval')!='PENDING'):
        raise ValueError('E402-EXPANDED-PROOF')
    return {'layout':'E402_EXPANDED_TAIWAN_PRIVATE','stage_1080':[0,450,1080,1350],'sha256':sha,'caption_lane':[66,1360,905,1510],'publish':False}

def validate_reference(proof,sha):
    if (proof.get('schema')!='coringa.clean.reference.private.v1' or proof.get('publish') is not False or proof.get('technical_gate') is not True or proof.get('editorial_text_baked') is not False or proof.get('sha256')!=sha or not re.fullmatch('[a-f0-9]{64}',str(sha)) or proof.get('frames')!=240 or proof.get('fps')!=30 or proof.get('dimensions')!=[720,1280] or proof.get('visual_approval')!='PENDING'):
        raise ValueError('E402-REFERENCE-PROOF')
    g=proof.get('geometry',{})
    if g.get('caption_overlay_allowed') is not True or not (g.get('canvas')==[0,0,720,1280] or g.get('panel')==[36,329,684,889]):
        raise ValueError('E402-REFERENCE-GEOMETRY')
    return {'layout':'E402_REFERENCE_NATIVE_PRIVATE','sha256':sha,'geometry':g,'publish':False}


def external_window_plan(review, source_sha, width, height, duration):
    return _external_window_plan(review,source_sha,width,height,duration,reference_only=False)


def external_reference_window_plan(review, source_sha, width, height, duration):
    # Isolated visual review of an already acquired source. No production rights,
    # no coverage or permission to register a production candidate.
    return _external_window_plan(review,source_sha,width,height,duration,reference_only=True)


def _external_window_plan(review, source_sha, width, height, duration, *, reference_only):
    """Prepare a source-faithful external clip for the existing Taiwan shell.

    A real inspected time window is required; a provider hit or download receipt
    cannot authorize this export. This is not a registered E213 candidate.
    """
    import math
    if (not isinstance(review,dict) or review.get('publish') is not False
        or review.get('origin') not in ('CURADORIA_HUMANA','INSPECAO_ASSISTIDA_PRIVADA')
        or review.get('decision')!='EXPORTAR_CANDIDATO_PRIVADO'
        or review.get('source_sha256')!=source_sha
        or not re.fullmatch('[a-f0-9]{64}',str(source_sha))
        or review.get('literal_identity') is not False
        or review.get('preserve_full_source') is not True
        or review.get('rights_review') not in (('PRIVATE_REFERENCE_PENDING',) if reference_only else ('CC0_VERIFICADO','CC_BY_VERIFICADO','CC_BY_SA_ADAPTACAO_REVISADA','DOMINIO_PUBLICO_REVISADO'))
        or not isinstance(review.get('action'),str) or len(review['action'].strip())<10
        or not isinstance(review.get('inspection'),str) or len(review['inspection'].strip())<30
        or not isinstance(review.get('source_credit'),str) or not review['source_credit'].strip()):
        raise ValueError('E402-EXTERNAL-REVIEW')
    a,b=review.get('start_s'),review.get('end_s')
    if not all(type(x) in (float,int) and math.isfinite(x) for x in (a,b,duration)) or not 0<=a<b<=duration or b-a<3 or abs((b-a)*30-round((b-a)*30))>1e-5:
        raise ValueError('E402-EXTERNAL-WINDOW')
    if type(width) is not int or type(height) is not int or min(width,height)<360:
        raise ValueError('E402-EXTERNAL-DIMENSIONS')
    # Existing expanded Taiwan stage; never crop source labels or invent ROI.
    # A portrait source needs a separately reviewed native layout rather than
    # being silently reduced to a small image here.
    if height>width:raise ValueError('E402-EXTERNAL-NATIVE-REVIEW')
    factor=min(720/width,600/height)
    w=max(2,int(width*factor)//2*2);h=max(2,int(height*factor)//2*2)
    x=(720-w)//2;y=300+(600-h)//2
    return {'schema':'coringa.external.clip.plan.private.v1','publish':False,
        'source_sha256':source_sha,'source_credit':review['source_credit'],
        'action':review['action'],'source_window_s':[a,b],'frames':round((b-a)*30),'fps':30,
        'dimensions':[720,1280],'source_dimensions':[width,height],
        'stage':[0,300,720,900],'source_rect':[x,y,w,h],
        'filter':f'scale={w}:{h}:flags=lanczos,pad=720:1280:{x}:{y}:black,setsar=1,fps=30',
        'preserve_full_source':True,'literal_identity':False,
        'visual_approval':'PENDING','registered_candidate':False,'reference_only':reference_only,'production_rights':False}
