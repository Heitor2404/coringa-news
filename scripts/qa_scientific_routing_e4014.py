import json,subprocess,base64
from pathlib import Path
from src.v4.formatos.scientific_routing_e4014 import load_registry
from src.v4.formatos.diretor_visual_e202 import selecionar_complemento
ROOT=Path('qa_e4014');COFRE='Heitor2404/coringa-cofre'
def gh(*a):return subprocess.check_output(['gh',*a],text=True).strip()
def get(folder,name):
    r=json.loads(gh('api',f'repos/{COFRE}/contents/revisoes/{folder}/{name}?ref=revisao-privada'))
    return json.loads(base64.b64decode(r['content']))
def main():
    ROOT.mkdir(exist_ok=True)
    assert gh('api','repos/'+COFRE,'--jq','.private and (.id == 1454059520)')=='true'
    proofs={}
    for e in load_registry():
        q=get(e['folder'],'qa.json');d=get(e['folder'],'delivery.json')
        assert q['technical_gate'] is True and q['sha256']==e['sha'] and q['errors']==[] and d['complete'] and d['items'][0]['original_sha256']==e['sha']
        proofs[e['id']]={'run':e['run'],'qa':q,'delivery':d}
    cases=[
        ('heart-exterior','anatomy','human_heart','show_external_anatomy','anatomical_surface','REPLANEJAR_MIDIA_REAL_OU_DECLARAR_LACUNA'),
        ('heart-existing','anatomy','human_heart','identify_mitral_valve','internal_volumes','REPLANEJAR_MIDIA_REAL_OU_DECLARAR_LACUNA'),
        ('cell-existing','organic','neutrophil','illustrate_chemotaxis','static_vector_translation','REPLANEJAR_MIDIA_REAL_OU_DECLARAR_LACUNA'),
        ('new-cell','organic','macrophage','illustrate_phagocytosis','matched_state_assets','REPLANEJAR_MIDIA_REAL_OU_DECLARAR_LACUNA'),
        ('dna','molecular','dna_b_dodecamer','show_double_helix','coordinate_trace','REVISAR_CANDIDATO_CIENTIFICO_PRIVADO'),
        ('waves','physics','linear_wave_pulses','illustrate_superposition','analytic_curves','REVISAR_CANDIDATO_CIENTIFICO_PRIVADO'),
        ('new-optics','physics','refraction','illustrate_refraction','analytic_curves','REPLANEJAR_MIDIA_REAL_OU_DECLARAR_LACUNA'),
        ('new-animal','animal','octopus','show_swimming','real_media','REPLANEJAR_MIDIA_REAL_OU_DECLARAR_LACUNA')]
    out=[]
    for id,f,s,c,r,expected in cases:
        n={'id':id,'necessidade':'lacuna_explicativa','mostrar':c,'lacuna':'prova de seleção','fatos':['f']}
        rev={'id':id,'acao':c,'fatos':['f'],'origem':'CURADORIA_HUMANA','midia_adequada':False,'justificativa':'fixture de roteamento; não busca real','motivo':'IMPOSSIVEL_FILMAR','escopo_cientifico':{'origin':'CURADORIA_HUMANA','family':f,'subject':s,'capability':c,'representation':r,'acao':c,'fatos':['f']}}
        d=selecionar_complemento(n,rev,[],provas_cientificas=proofs)
        assert d['decisao']==expected and d['pronto_para_render'] is False,d
        real=selecionar_complemento(n,{**rev,'midia_adequada':True},[],provas_cientificas=proofs)
        assert real['decisao']=='USAR_MIDIA_REAL'
        out.append({'id':id,'decision':d,'real_media_first':True})
    (ROOT/'routing.json').write_text(json.dumps({'publish':False,'proofs_verified':list(proofs),'cases':out,'limitations':'Reviewed test scopes; not autonomous classification, media discovery or rendering. No editorial promotion.'},ensure_ascii=False,indent=2))
if __name__=='__main__':main()
