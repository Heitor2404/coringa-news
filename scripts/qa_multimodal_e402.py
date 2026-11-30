"""E402.0: actual documentary bridge with authenticated scientific clip and real-media-first fallback.
No invented media, no TTS, no new renderer. A private fragment is not a finished documentary."""
import json,subprocess,hashlib,base64
from pathlib import Path
from src.v4.formatos import ponte_animacao_editorial as B,complemento_integral_e314 as E,politica_animacao as PA
from src.v4.formatos.diretor_visual_e202 import selecionar_complemento
ROOT=Path('qa_e402');PUBLIC=Path('motor4/remotion/public');COFRE='Heitor2404/coringa-cofre'
def gh(*a):return subprocess.check_output(['gh',*a],text=True).strip()
def read(folder,name):
    d=json.loads(gh('api',f'repos/{COFRE}/contents/revisoes/{folder}/{name}?ref=revisao-privada'))
    return json.loads(base64.b64decode(d['content']))
def main():
    ROOT.mkdir(exist_ok=True)
    assert gh('api','repos/'+COFRE,'--jq','.private and (.id == 1454059520)')=='true'
    from src.v4.formatos.scientific_routing_e4014 import load_registry
    proofs={}
    for e in load_registry():
        q=read(e['folder'],'qa.json');d=read(e['folder'],'delivery.json')
        assert q['technical_gate'] is True and q['sha256']==e['sha'] and q['errors']==[] and d['complete'] and d['items'][0]['original_sha256']==e['sha']
        proofs[e['id']]={'run':e['run'],'qa':q,'delivery':d}
    target=Path('stage_documental/e402/dna');target.mkdir(parents=True,exist_ok=True)
    tag='review-e4013-dna-46499331005-1'
    assert json.loads(gh('release','view',tag,'--repo',COFRE,'--json','isDraft'))['isDraft'] is True
    subprocess.run(['gh','release','download',tag,'--repo',COFRE,'--pattern','portrait.mp4','--dir',str(target)],check=True)
    src=target/'portrait.mp4';digest=B.sha(src)
    assert digest==proofs['dna']['qa']['sha256']
    n={'id':'molecular','necessidade':'lacuna_explicativa','sujeito':'DNA','mostrar':'Visualizar a dupla hélice de um trecho de DNA','lacuna':'A estrutura molecular não é resolvida por uma filmagem convencional','fatos':['f1']}
    r={'id':n['id'],'acao':n['mostrar'],'fatos':n['fatos'],'origem':'CURADORIA_HUMANA','midia_adequada':False,'justificativa':'Prova de integração estrutural, não simulação de dinâmica molecular','motivo':'IMPOSSIVEL_FILMAR','escopo_cientifico':{'origin':'CURADORIA_HUMANA','family':'molecular','subject':'dna_b_dodecamer','capability':'show_double_helix','representation':'coordinate_trace','acao':n['mostrar'],'fatos':n['fatos']}}
    route=selecionar_complemento(n,r,[],provas_cientificas=proofs)
    assert route['decisao']=='REVISAR_CANDIDATO_CIENTIFICO_PRIVADO' and route['candidatos'][0]['sha256']==digest
    # Explicit human/assistant QA decision for this one scope, not automatic promotion from route.
    packet={'publicar':False,'direitos_aprovados':False,'origem':'CURADORIA_HUMANA','necessidade_id':n['id'],'fatos':n['fatos'],'acao':n['mostrar'],'lacuna':n['lacuna'],'midia_adequada':False,'revisao_id':'e402-private-dna-structural-proof','justificativa':'Prova privada da ponte, com ressalvas visuais e legendas rasterizadas; não aprovada para publicação','motivo_lacuna':'IMPOSSIVEL_FILMAR','local_source':str(src),'renderer':'scientific_dna_e4013','sha256':digest,'referencia':'https://www.rcsb.org/structure/1BNA'}
    clip=E.entrega(n,{'estado':'LACUNA_PENDENTE'},packet)
    prepared=E.preparar(clip,PUBLIC)
    assert prepared['end']==8 and prepared['animation_proof']['sha256']==digest
    props=B.inserir({'shots':[],'duracao':0.,'preview':True,'private_review_only':True},prepared,0,PUBLIC)
    assert props['duracao']==8 and props['shots'][0]['type']=='animation_clip'
    # Negative cases: real media wins, wrong scope cannot reuse clip, rejected asset cannot enter.
    assert selecionar_complemento(n,{**r,'midia_adequada':True},[],provas_cientificas=proofs)['decisao']=='USAR_MIDIA_REAL'
    bad={**r,'escopo_cientifico':{**r['escopo_cientifico'],'subject':'rna'}}
    assert selecionar_complemento(n,bad,[],provas_cientificas=proofs)['decisao']=='REPLANEJAR_MIDIA_REAL_OU_DECLARAR_LACUNA'
    assert 'scientific_heart_e401' not in PA.POLICY['external_candidates']
    (ROOT/'props.json').write_text(json.dumps(props,ensure_ascii=False,indent=2))
    (ROOT/'bridge.json').write_text(json.dumps({'publish':False,'route':route,'clip':clip,'source_sha256':digest,'real_media_priority_tested':True,'negative_scope_tested':True,'limitations':'Single candidate clip replay in canonical compositor, no new multimodal episode, no audio, no global subtitles. No production approval.'},ensure_ascii=False,indent=2))
if __name__=='__main__':main()
