"""Use two real, pinned clean clips in the canonical compositor. No measured speech claim."""
import base64,json,subprocess,os
from pathlib import Path
from src.v4.formatos import ponte_animacao_editorial as B,politica_animacao as PA,complemento_integral_e314 as E
from src.v4.formatos.clean_animation_e402 import validate_export,validate_expanded
ROOT=Path('qa_e4022');PUBLIC=Path('motor4/remotion/public');COFRE='Heitor2404/coringa-cofre'
def gh(*a):return subprocess.check_output(['gh',*a],text=True).strip()
def read(folder,name):
    d=json.loads(gh('api',f'repos/{COFRE}/contents/revisoes/{folder}/{name}?ref=revisao-privada'))
    return json.loads(base64.b64decode(d['content']))
def main():
    ROOT.mkdir(exist_ok=True);case=os.environ['MAP_CASE'];assert case in ('dna','waves')
    assert gh('api','repos/'+COFRE,'--jq','.private and (.id == 1454059520)')=='true'
    expanded=os.environ.get('E402_EXPANDED')=='1'
    key=('expanded_science_' if expanded else 'clean_science_')+case+'_e402';entry=PA.POLICY['external_candidates'][key];run=entry['reference_run'];digest=entry['reference_sha256']
    folder=entry['review_folder'] if expanded else f'e402clean-{case}-{run}-1';proof=read(folder,'expanded-proof.json' if expanded else 'clean-proof.json');qa=read(folder,'qa.json')
    assert qa['sha256']==digest and qa['technical_gate'] and qa['errors']==[]
    layout=validate_expanded(proof,digest) if expanded else validate_export(proof,digest)
    if expanded:
        receipt=read(folder,'delivery.json');assert receipt['complete'] and receipt['sha256']==digest
    tag='review-'+folder;assert json.loads(gh('release','view',tag,'--repo',COFRE,'--json','isDraft'))['isDraft'] is True
    target=Path('stage_documental/e4022')/case;target.mkdir(parents=True,exist_ok=True)
    subprocess.run(['gh','release','download',tag,'--repo',COFRE,'--pattern','portrait.mp4','--dir',str(target)],check=True)
    src=target/'portrait.mp4';assert B.sha(src)==digest
    title,action,captions=(
      ('Dupla hélice','Visualizar duas fitas e pares de bases',[(0,80,'O DNA possui duas fitas.','duas'),(80,144,'Elas formam uma dupla hélice.','hélice.'),(144,240,'As bases formam pares complementares.','complementares.')]) if case=='dna' else
      ('Interferência de ondas','Demonstrar a superposição de pulsos',[(0,120,'Pulsos de mesmo sinal se somam.','somam.'),(120,240,'Sinais opostos podem se cancelar.','cancelar.')]))
    need={'id':case,'necessidade':'lacuna_explicativa','sujeito':title,'mostrar':action,'lacuna':'Representação esquemática de estrutura ou relação matemática, não registro literal.','fatos':['f1']}
    packet={'publicar':False,'direitos_aprovados':False,'origem':'INSPECAO_ASSISTIDA_PRIVADA','necessidade_id':case,'fatos':['f1'],'acao':action,'lacuna':need['lacuna'],'midia_adequada':False,'revisao_id':'e4022-'+digest[:16],'justificativa':'Prova privada de camadas, com fonte e SHA verificadas; não publicação.','motivo_lacuna':'IMPOSSIVEL_FILMAR','local_source':str(src),'renderer':key,'sha256':digest,'referencia':entry['source']}
    clip=E.entrega(need,{'estado':'LACUNA_PENDENTE'},packet);prepared=E.preparar(clip,PUBLIC);prepared['lead']=title
    props=B.inserir({'shots':[],'duracao':0.,'preview':True,'private_review_only':True},prepared,0,PUBLIC)
    props.update(documentary_captions=[{'start':a/30,'end':z/30,'words':[{'w':w,'hl':w==h} for w in t.split()]} for a,z,t,h in captions],documentary_caption_origin='TEMPOS_EDITORIAIS_QA_SEM_VOZ',documentary_text_probe=True)
    assert all(s['animation_proof']['clean_layout']==layout['layout'] for s in props['shots'])
    (ROOT/'props.json').write_text(json.dumps(props,ensure_ascii=False,indent=2))
    (ROOT/'bridge.json').write_text(json.dumps({'publish':False,'source':str(src),'source_sha256':digest,'layout':layout,'caption_mode':'TEMPOS_EDITORIAIS_QA_SEM_VOZ','proof':proof,'limitations':'Silent editorial timing only; not measured speech; one scene per proof.'},ensure_ascii=False,indent=2))
if __name__=='__main__':main()
