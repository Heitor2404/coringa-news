"""E415 — aplica a emenda factual/territorial da pauta a um estágio restaurado, antes da pré-voz.

Sem visão, sem voz, sem GPU, US$ 0. Rede só para as âncoras documentais e a base cartográfica.
O relatório original fica ao lado (revisao-antes-e415.json). Falha de fonte ou de mapa deixa a
frase fora do roteiro; nunca a libera.
"""
import json,shutil
from pathlib import Path
from src.v4.formatos import emenda_factual_e415 as M

def _grava(p,x):Path(p).write_text(json.dumps(x,ensure_ascii=False,indent=2))

def emendar(stage,*,transporte=None,obter=None,produtor=None):
    stage=Path(stage);r=json.loads((stage/'revisao.json').read_text());em=M.ler(r['case']['id'])
    if not em:return {'aplicada':False}
    pd=stage/'complementos-derivados-e406.json';d=json.loads(pd.read_text()) if pd.is_file() else None
    novo,d2,rec=M.aplicar(r,em,d)
    if not (stage/'revisao-antes-e415.json').is_file():shutil.copyfile(stage/'revisao.json',stage/'revisao-antes-e415.json')
    _grava(stage/'revisao.json',novo)
    if d2 is not None:_grava(pd,d2)
    rec['fatos']=M.verificar(stage,novo,rec,obter=obter)
    ids={m['necessidade']['id'] for m in em.get('mapas') or []}
    if ids:
        from scripts import e413_consolidar as C
        sub={**novo,'case':{**novo['case'],'atlas_reviews':[a for a in novo['case']['atlas_reviews'] if a['need_id'] in ids]}}
        try:atlas,audit=C.mapas(sub,transporte=transporte,produtor=produtor)
        except (ValueError,OSError,RuntimeError) as e:atlas,audit={},[{'erro':str(e)[:300]}]
        pe=stage/'entregas_verificadas.json';ent=json.loads(pe.read_text()) if pe.is_file() else {}
        ent['atlas']={**(ent.get('atlas') or {}),**{i:a for i,a in atlas.items() if i in ids}};_grava(pe,ent);rec['mapas_prontos']=sorted(set(atlas)&ids);rec['auditoria_mapas']=audit
    _grava(stage/'emenda-e415.json',rec);print('E415 EMENDA',json.dumps(rec,ensure_ascii=False)[:1800],flush=True);return {'aplicada':True,**rec}
