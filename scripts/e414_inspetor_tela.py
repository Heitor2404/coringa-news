"""E414 — inspetor automático do uso da tela: espaço vazio evitável e mau posicionamento.

Duas leituras que precisam concordar:
  PLANO   geometria decidida (tela_e414) -> preenchimento e centro de cada instante;
  PIXELS  quadros do MP4 -> faixas quase pretas em qualquer lugar, e tudo o que fica fora da imagem.
Céu liso DENTRO da imagem é conteúdo; preto dentro dela é borda da fonte ou falha de carga. 1080x1920 no arquivo
não conta como aproveitamento. Reprovação técnica automática; aprovação artística é humana.
  python -m scripts.e414_inspetor_tela video.mp4 props.json [saida.json]
"""
import json,subprocess,sys
from pathlib import Path
import numpy as np

W,H=90,160
UTIL=1770/1920      # sem a faixa técnica da prévia privada
VAZIO_MAX=.15      # média do plano inteiro
ABRE_MAX_S=1.4     # quadro inteiro de abertura: só um instante
DESVIO_MAX=.06     # conteúdo fora do centro, em fração da altura

def faixas(f,caixa=(0.,1.)):
    """(topo, base) de linhas vazias. ``caixa``: onde a geometria diz que a imagem está (frações da altura)."""
    f=f.astype(np.int16);escura=(f.max(2)<=18).mean(1)>=.97;y=(np.arange(H)+.5)/H*UTIL
    fora=(y<caixa[0])|(y>caixa[1])
    v=escura|fora;topo=next((i for i in range(H) if not v[i]),H);base=next((i for i in range(H) if not v[H-1-i]),H)
    return (topo/H,base/H) if topo<H else (.5,.5)

def laterais(f,caixa=(0.,1.)):
    """Independent contiguous dark columns, no center crop or inferred ROI."""
    x=(np.arange(f.shape[1])+.5)/f.shape[1]
    dark=((f.max(2)<=18).mean(0)>=.97)|(x<caixa[0])|(x>caixa[1])
    left=next((i for i,v in enumerate(dark) if not v),len(dark))
    right=next((i for i,v in enumerate(dark[::-1]) if not v),len(dark))
    return (left/len(dark),right/len(dark)) if left<len(dark) else (.5,.5)

def quadros(video,t0,t1,n=8):
    d=t1-t0;fps=n/d
    raw=subprocess.check_output(['ffmpeg','-v','error','-ss',f'{t0+.02:.3f}','-t',f'{d-.04:.3f}','-i',str(video),'-vf',f'fps={fps:.5f},crop=iw:trunc(ih*1770/1920/2)*2:0:0,scale={W}:{H}:flags=area','-f','rawvideo','-pix_fmt','rgb24','pipe:1'],timeout=120)
    return np.frombuffer(raw,np.uint8)[:len(raw)//(W*H*3)*W*H*3].reshape(-1,H,W,3)

def tela_ativa(shot):
    # Mirror FilmeEditorial.telaAtiva; never compare pixels against a camera
    # that the renderer intentionally bypassed for protected presentations.
    from src.v4.formatos.art_e419 import CONFLICTS
    return bool(shot.get('documentary_tela_e414')) and not any(shot.get(k) for k in CONFLICTS)

def caixa(shot,t):
    q=shot.get('documentary_tela_e414') if tela_ativa(shot) else None
    if not q or q.get('paineis') or shot.get('documentary_recovery_preview'):return (0.,1.)
    ks=q['camera'];s=ks[-1][3]
    for a,b in zip(ks,ks[1:]):
        if t<=b[0]:
            p=max(0.,(t-a[0])/max(1e-6,b[0]-a[0]));p=p*p*(3-2*p);s=a[3]*(b[3]/a[3])**p;break
    h=min(1.,q['dims'][1]*s/1920);return ((1-h)/2,(1+h)/2)

def caixa_lateral(shot,t):
    q=shot.get('documentary_tela_e414') if tela_ativa(shot) else None
    if not q or q.get('paineis'):return (0.,1.)
    ks=q['camera'];s=ks[-1][3]
    for a,b in zip(ks,ks[1:]):
        if t<=b[0]:
            p=max(0.,(t-a[0])/max(1e-6,b[0]-a[0]));p=p*p*(3-2*p);s=a[3]*(b[3]/a[3])**p;break
    w=min(1.,q['dims'][0]*s/1080)
    return ((1-w)/2,(1+w)/2)

def planejado(shot):
    if shot.get('documentary_recovery_preview') or shot['type']=='atlas_map':return {'modo':'CHEIO','preenchimento':1.,'inteiro_s':0.}
    t=shot.get('documentary_tela_e414') if tela_ativa(shot) else None
    if not t:return None
    if t.get('paineis'):return {'modo':t['modo'],'preenchimento':1.,'inteiro_s':0.}
    from src.v4.formatos import tela_e414 as T
    span=shot['end']-shot['start'];w,h=t['dims'];ks=t['camera'];falta=0.
    for a,b in zip(ks,ks[1:]+[[span,*ks[-1][1:]]]):
        if T.preenchimento(a,w,h)<.92:falta+=max(0.,min(b[0],span)-a[0])*(1. if T.preenchimento(b,w,h)<.92 else .7)
    return {'modo':t['modo'],'preenchimento':round(T.media_preenchimento(ks,w,h,span),3),'inteiro_s':round(max(0.,falta),2)}

def _decode_once(video,duration):
    # One bounded sequential decode instead of opening FFmpeg once per shot.
    if not 0<duration<=360:raise ValueError('E415-DURACAO-INSPECAO')
    rate=8
    raw=subprocess.check_output(['ffmpeg','-v','error','-nostdin','-threads','2','-i',str(video),'-t',str(duration),'-an','-vf',f'fps={rate},crop=iw:trunc(ih*1770/1920/2)*2:0:0,scale={W}:{H}:flags=area','-f','rawvideo','-pix_fmt','rgb24','pipe:1'],timeout=180)
    unit=W*H*3
    if not raw or len(raw)%unit:raise ValueError('E415-DECODE-INSPECAO')
    a=np.frombuffer(raw,np.uint8).reshape(-1,H,W,3)
    return a,np.arange(len(a))/rate+.5/rate

def inspecionar(props,video=None):
    rows=[]
    shots=props['shots']
    if not shots or any(not 0<=s['start']<s['end'] for s in shots):raise ValueError('E415-CENAS-INSPECAO')
    frames,times=_decode_once(video,max(s['end'] for s in shots)) if video else (None,None)
    for s in shots:
        q=planejado(s);r={'id':s['id'],'tipo':s['type'],'plano':q};e=[]
        tela=s.get('documentary_tela_e414') or {}
        conflict=bool(tela and not tela_ativa(s) and not s.get('documentary_recovery_preview'))
        if tela_ativa(s) and tela.get('letreiro')=='CORTE_INEVITAVEL':
            e.append('E428-LETREIRO-CORTADO')
        if conflict:r['autoridade']='APRESENTACAO_PROTEGIDA_NAO_E414'
        elif tela_ativa(s):r['autoridade']='E414'
        protected=tela.get('natureza') in ('grafico','tecnica') and tela.get('modo')=='INTEGRAL' and not conflict
        if protected:r['nota']='PRESERVACAO_DE_DADOS_INTEGRAIS'
        if video:
            idx=np.flatnonzero((times>=s['start'])&(times<s['end']))
            if not len(idx):raise ValueError('E415-CENA-SEM-AMOSTRA:'+s['id'])
            # Evaluate every sample from the single 8 fps decode, including the tail.
            raw=[faixas(frames[i]) for i in idx]
            fs=[faixas(frames[i],caixa(s,float(times[i]-s['start']))) for i in idx]
            vaz=[a+b for a,b in fs];cheio=bool(q and q['preenchimento']>=.98)
            r['pixels']={'vazio_medio':round(float(np.mean(vaz)),3),'vazio_final':round(vaz[-1],3),'desvio_centro':round(max(abs(a-b)/2 for a,b in fs),3)}
            r['pixels']['vazio_real_medio']=round(float(np.mean([a+b for a,b in raw])),3)
            r['pixels']['desvio_real_max']=round(max(abs(a-b)/2 for a,b in raw),3)
            # Side margins were invisible to the old row-only inspector. Keep
            # independent diagnostics; don't treat dark technical content as padding.
            sides=[laterais(frames[i],caixa_lateral(s,float(times[i]-s['start']))) for i in idx]
            r['pixels']['vazio_lateral_medio']=round(float(np.mean([a+b for a,b in sides])),3)
            r['pixels']['vazio_pico']=round(float(max(vaz)),3)
            r['pixels']['vazio_final_medio']=round(float(np.mean(vaz[-min(4,len(vaz)):])),3)
            if not protected and len(vaz)>=3 and min(vaz[-3:])>.30:e.append('E422-VAZIO-PERSISTENTE-NO-FIM')
            if not protected and r['pixels']['vazio_lateral_medio']>VAZIO_MAX:
                e.append('E420-VAZIO-LATERAL')
            if not cheio:
                if np.mean(vaz)>VAZIO_MAX and not protected:e.append('E414-VAZIO-EVITAVEL')
                if any(a+b>.12 and abs(a-b)/2>DESVIO_MAX for a,b in fs):e.append('E414-DESCENTRADO')
            elif np.mean(vaz)>.35:e.append('E414-PIXELS-DESMENTEM-PLANO')
            elif np.mean(vaz)>VAZIO_MAX and not protected:e.append('E414-VAZIO-EVITAVEL')
            elif max(vaz)>.12:r['nota']='FAIXA_PRETA_NA_PROPRIA_FONTE'
            if not protected and any(a+b>.12 and abs(a-b)/2>DESVIO_MAX for a,b in raw):e.append('E414-DESCENTRADO')
        elif q and q['preenchimento']<1-VAZIO_MAX and not protected:e.append('E414-VAZIO-EVITAVEL')
        if q and q['modo']=='APROXIMACAO' and q['inteiro_s']>ABRE_MAX_S+.1:e.append('E414-QUADRO-PEQUENO-DEMORADO')
        if conflict and (e or not video):e.append('E420-AUTORIDADE-COMPOSICAO')
        if q is None and s['type'] in ('photo','video') and not conflict:e.append('E414-SEM-PLANO-DE-TELA')
        if s['type']=='animation_clip':
            from src.v4.formatos.politica_animacao import quarantined
            p=s.get('animation_proof') or {}
            if quarantined(p.get('renderer'),p.get('sha256')):e.append('E422-QUARENTENA-ARTISTICA')
        r['erros']=sorted(set(e));rows.append(r)
    d=sum(s['end']-s['start'] for s in props['shots'])
    g=lambda k:round(sum((s['end']-s['start'])*k(r) for s,r in zip(props['shots'],rows))/d,3)
    from src.v4.formatos.art_e419 import recovery
    for s,r in zip(shots,rows):r['recovery_action']=recovery(s,r['erros'])
    return {'schema':'coringa.inspecao_tela.v1','publicar':False,'aprovada':not any(r['erros'] for r in rows),
            'preenchimento_planejado':g(lambda r:(r['plano'] or {}).get('preenchimento',0.)),**({'vazio_medido':g(lambda r:r['pixels']['vazio_medio'])} if video else {}),
            'cenas':rows,'aprovacao_visual':'PENDENTE_HUMANA','metodo':'DECODE_UNICO_8FPS' if video else 'GEOMETRIA'}

if __name__=='__main__':
    r=inspecionar(json.loads(Path(sys.argv[2]).read_text()),sys.argv[1])
    if len(sys.argv)>3:Path(sys.argv[3]).write_text(json.dumps(r,ensure_ascii=False,indent=1))
    print(json.dumps({k:v for k,v in r.items() if k!='cenas'},ensure_ascii=False))
    for x in r['cenas']:print(x['id'],x['plano'],x.get('pixels'),x['erros'],x.get('nota',''))
