"""E413 — liga a expansão generativa (Wan/VACE, perfil aprovado §966) ao planejador canônico.

A prova continua sendo a filmagem original já revisada; a expansão só completa a composição
vertical. Regras: nunca em vista técnica (satélite/mapa/dados), comparação ou mecanismo; só
conta capacidade quando existe um master pronto e íntegro; senão vira PEDIDO, sem crédito.
"""
import json,math,re
from pathlib import Path
from .superficie_divisivel_e409 import _norm
from .tela_e414 import GRAFICO,TECNICA
VETO=GRAFICO+('comparacao','versus','antes','depois')

FPS=16;MAX_Q=81

def vista_tecnica(need,c):
    t=' '.join(str(x or '') for x in (str((need or {}).get('mostrar') or '').split('|')[0],c.get('titulo'),c.get('categories'),c.get('fonte')))
    return bool(set(re.findall('[a-z]+',_norm(t)))&set(TECNICA))

def elegivel(entry):
    n=entry.get('need') or {};c=entry['candidate'];a=c['aquisicao']
    if entry.get('kind')!='video' or n.get('necessidade')!='registro' or n.get('papel_visual') in ('comparacao','mecanismo'):return False
    if c.get('protect_source_text') is True or c.get('original_graphic') is True or (entry.get('framing') or {}).get('modo')=='fonte_integral' or entry.get('progressao'):return False
    label=' '.join((str(n.get('mostrar') or '').split('|')[0],str(c.get('titulo') or ''),str(c.get('categories') or '')))
    if set(re.findall('[a-z]+',_norm(label)))&set(VETO):return False
    return a['width']/a['height']>(1080/1920)/.92 and min(a['width'],a['height'])>=480 and not vista_tecnica(n,c)

def quadros(span):
    return max(5,4*math.ceil((math.ceil(span*FPS)-1)/4)+1)

class Indice:
    """Masters técnicos separados dos masters aprovados para composição privada."""
    def __init__(self,raiz=None):
        self.itens=[];self.tecnicos=[];self.rejeitados=[]
        from .art_rejection_e446 import is_rejected
        from scripts.wan_semantic_e446 import approved
        from scripts.visual_recovery_executor import digest
        for p in sorted(Path(raiz).glob('cache/*/master.json')) if raiz else []:
            try:
                r=json.loads(p.read_text());f=p.with_name('master.mp4')
                if (r.get('schema')=='coringa.master.v1' and r.get('publish') is False
                    and r.get('coverage_credit') is False and r.get('cost_usd')==0
                    and r.get('crop') is None and r.get('dimensions')==[1080,1920]
                    and r.get('fps')==30 and type(r.get('frames')) is int and r['frames']>0
                    and math.isfinite(r['start_s']) and r['start_s']>=0
                    and abs(r['duration_s']-r['frames']/30)<.00001
                    and re.fullmatch('[0-9a-f]{64}',r['source_sha256'])
                    and digest(f)==r['sha256']):
                    row={**r,'path':str(f)}
                    if is_rejected(r['sha256']):self.rejeitados.append(row)
                    else:
                        self.tecnicos.append(row)
                        if approved(p.parent,r):self.itens.append(row)
            except (OSError,ValueError,KeyError,TypeError):continue
    def buscar(self,sha,inicio,span):
        """Uma janela pronta serve a qualquer corte contido nela (reuso entre episódios)."""
        return self._janela(self.itens,sha,inicio,span)
    def buscar_tecnico(self,sha,inicio,span):
        return self._janela(self.tecnicos,sha,inicio,span)
    @staticmethod
    def _janela(itens,sha,inicio,span):
        ok=[r for r in itens if r['source_sha256']==sha and r['start_s']<=inicio+1e-3 and r['start_s']+r['duration_s']>=inicio+span-1e-3]
        return min(ok,key=lambda r:r['duration_s']) if ok else None

def prompt(need):
    q=next((x for x in (need.get('consultas_en') or (need.get('pesquisa') or {}).get('consultas_en') or []) if isinstance(x,str)),'')
    return (f"Documentary footage, {q}. " if q else 'Documentary footage. ')+'Continue only the visible physical structures and materials at each original edge, preserving depth, occlusion, perspective, light and motion. Do not invent new objects, surfaces, openings or environmental changes. Do not introduce water, sky, ground or floor where physical boundaries do not support them. Never put water or other environmental materials inside intact structures. When the continuation is ambiguous, remain conservative. Never imply damage, flooding or a new event. Natural continuous real footage; no text or people added.'

def pedido(entry,local_source,credito):
    a=entry['candidate']['aquisicao'];n=entry['need'];w=entry['window']
    return {'operation':'outpaint','blend':'regenera','providers':'kaggle,cpu','frames':min(MAX_Q,quadros(entry['cap'])),'seed':42,
            'start':w['source_in_seconds'],'source_path':local_source,'source_sha256':a['sha256'],'license':credito,'prompt':prompt(n),
            'need':n['id'],'facts':n['fatos'],'cap_s':entry['cap'],'publish':False,'coverage_credit':False}

