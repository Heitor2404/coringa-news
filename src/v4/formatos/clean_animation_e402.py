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
