"""Fiscal transversal de PROGRESSÃO em cenas de foto/vídeo.

Não confunde zoom/pan com novidade. Reutilização de uma origem fotográfica,
mesmo após outro crop, é a mesma evidência. NÃO atesta que uma ação foi vista.
A mesma regra vale para qualquer assunto; não contém nomes de países/temas.
"""
from __future__ import annotations

from collections import defaultdict


def verificar(shots: list[dict], media: dict,
              *, max_sem_novidade_s: float = 2.8, private_plan: dict | None = None) -> list[dict]:
    erros = []
    visto = {}
    pairs=set()
    # Never trust an opt-out flag or caller-supplied pair: verify exact pixels,
    # source identity and adjacency using the complete private plan.
    if private_plan is not None and private_plan.get('shots')==shots and private_plan.get('media')==media:
        from .paineis_documentais_e405 import validate
        try:pairs=set(validate(private_plan)['pairs'])
        except (ValueError,OSError,KeyError,TypeError) as e:
            erros.append({'codigo':'F-PAINEL-DOCUMENTAL-INVALIDO','cena':'-','motivo':str(e)[:160]})
    for shot in shots:
        ident = str(shot.get("id") or "?")
        typ = shot.get("type")
        duration = float(shot.get("end",0))-float(shot.get("start",0))
        cues=shot.get("cues") or []
        # Fotos não executam a ação alegada apenas por trocar pixels.
        # Quando o último acontecimento/callout ocorre muito cedo, o resto
        # fica parado informacionalmente; panning NÃO conta como nova prova.
        if typ=="photo" and duration>max_sem_novidade_s:
            instantes=[float(q["at"]) for q in cues
                       if isinstance(q.get("at"),(float,int))]
            ultimo=max(instantes,default=0)
            tempo_morto=round(duration-ultimo,2)
            if tempo_morto>max_sem_novidade_s:
                erros.append({
                    "codigo":"F-SEM-PROGRESSAO-INFORMACIONAL",
                    "cena":ident,
                    "motivo":f"{tempo_morto}s de foto após o último marco; zoom/pan não comprova novidade",
                    "gap_s":tempo_morto,
                })
        # A identidade vem da página do original e do hash, não do ID do
        # recorte JPEG; duas imagens derivadas da mesma fonte são REPETIÇÃO.
        for field in ("asset","assetB"):
            asset_id=shot.get(field)
            if not asset_id:
                continue
            item=media.get(asset_id) or {}
            keys=[]
            page=(item.get("page") or "").strip()
            sha=(item.get("expected_sha256") or "").strip()
            if page:
                keys.append(("pagina",page))
            if len(sha)==64:
                keys.append(("hash",sha))
            hits=[(key,visto[key]) for key in keys if key in visto]
            # Only waive the shared PAGE collision for the second exact panel.
            # A repeated hash, third reuse or pre-existing page is still rejected.
            hits=[(key,old) for key,old in hits if not (key[0]=='pagina' and (old[1],asset_id) in pairs)]
            key_antes=hits[0][1][0] if hits else None
            if key_antes and typ=="photo":
                erros.append({
                    "codigo":"F-FONTE-VISUAL-REPETIDA",
                    "cena":ident,
                    "motivo":(f"mesma fonte de {key_antes} reutilizada como novo plano; "
                              "mudança de crop/zoom não cria outra evidência"),
                    "fonte_anterior":key_antes
                })
            for key in keys:
                visto.setdefault(key,(ident,asset_id))
    return erros


def revisar_ganho_semantico(plan):
    """Conservative diagnostic, not a language model or proof of causal gain.
    Same fact and same requested visual obligation need a distinct observation,
    even if the source changes. Different phases/details remain eligible.
    """
    import unicodedata,re
    def norm(value):
        return ' '.join(re.findall(r'[^\W_]+',unicodedata.normalize('NFKC',str(value or '')).casefold()))
    needs={n['id']:n for n in plan.get('necessidades_direcao',[]) if isinstance(n,dict) and n.get('id')}
    seen={};rows=[]
    for s in plan.get('shots',[]):
        n=needs.get(s.get('id'),{})
        facts=tuple(sorted(set(str(f) for f in n.get('fatos',[]) if f)))
        obligation=norm(n.get('mostrar'))
        if not facts or not obligation:continue
        # A different modality or role alone does not prove informational gain.
        key=(facts,obligation)
        if key in seen:
            rows.append({'cena':s['id'],'anterior':seen[key],'fatos':list(facts),'codigo':'REVISAR_GANHO_SEMANTICO','motivo':'mesma obrigacao factual/visual; exigir observacao distinta ou etapa adicional, nao apenas outra midia','aprova':False,'publicar':False})
        else:seen[key]=s['id']
    return rows


def diagnosticar_quadro_parado(frames, *, sample_hz=2., max_gap_s=4.5):
    """Pixel-level negative signal, NOT proof of action or semantic novelty.
    Compare both adjacent samples and cumulative change from a stable anchor.
    A local moving label/clock cannot by itself pass a long static hold.
    Thresholds are conservative review defaults, not audience-retention claims.
    """
    import numpy as np
    if sample_hz<=0 or max_gap_s<=0:raise ValueError('F-PROGRESSAO-PARAMETROS')
    images=[np.asarray(x,dtype=np.int16) for x in frames]
    if len(images)<2 or any(x.ndim!=2 or x.shape!=images[0].shape or x.size==0 for x in images):
        raise ValueError('F-PROGRESSAO-AMOSTRAS')
    anchor=images[0];last=0;longest=0;rows=[]
    for i in range(1,len(images)):
        prev=np.abs(images[i]-images[i-1]);acc=np.abs(images[i]-anchor)
        def substantial(delta):
            return float((delta>=18).mean())>=.06 and float(delta.mean())>=1.8
        changed=substantial(prev) or substantial(acc)
        if changed:
            longest=max(longest,(i-last-1)/sample_hz)
            last=i;anchor=images[i]
        rows.append({'t':i/sample_hz,'mean_delta':round(float(prev.mean()),3),'changed_fraction':round(float((prev>=18).mean()),4),'substantial':bool(changed)})
    longest=max(longest,(len(images)-1-last)/sample_hz)
    return {'status':'REVISAR_CENA_QUASE_ESTATICA' if longest>=max_gap_s else 'SEM_ALERTA_PIXEL','longest_gap_s':longest,'samples':len(images),'sample_hz':sample_hz,'rows':rows,'semantic_approval':False}

# E406: lanes reserved (black) by the clean native layout E402/E405: only the
# central stage of a 1080x1920 native clip is picture (y 456..1344).
PALCO_NATIVO=(456,1344)

def diagnosticar_janela_video(path,start,duration,*,recorte=None):
    """Decode original source window, before cosmetic editorial pan/zoom.
    E406 (run 48233826574): the window is scaled into the 160x90 box KEEPING
    its aspect ratio and WITHOUT padding. Padding a vertical source into a
    horizontal box made ~70% of the measured pixels constant bars, diluting
    every change below the threshold. ``recorte`` (x,y,w,h in source pixels)
    restricts the measure to the picture area. Same thresholds."""
    import subprocess,math,json as _j
    import numpy as np
    if not all(type(x) in (int,float) and math.isfinite(x) for x in (start,duration)) or start<0 or duration<=0:
        raise ValueError('F-PROGRESSAO-JANELA')
    if duration<4.5:return {'status':'JANELA_CURTA','semantic_approval':False}
    q=_j.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=width,height','-of','json',str(path)],timeout=60))
    w,h=int(q['streams'][0]['width']),int(q['streams'][0]['height'])
    filtros=[]
    if recorte:
        x,y,cw,ch=(int(v) for v in recorte)
        if x<0 or y<0 or cw<=0 or ch<=0 or x+cw>w or y+ch>h:raise ValueError('F-PROGRESSAO-RECORTE')
        filtros.append(f'crop={cw}:{ch}:{x}:{y}');w,h=cw,ch
    k=min(160/w,90/h);sw=max(2,int(w*k)//2*2);sh=max(2,int(h*k)//2*2)
    filtros+=['fps=2',f'scale={sw}:{sh}','format=gray']
    # Bound decoder memory by duration of the selected scene, not whole file.
    raw=subprocess.check_output(['ffmpeg','-v','error','-ss',str(start),'-i',str(path),'-t',str(duration),'-map','0:v:0','-vf',','.join(filtros),'-an','-f','rawvideo','-'],timeout=90)
    size=sw*sh
    if len(raw)%size or len(raw)<size*2:raise ValueError('F-PROGRESSAO-DECODE')
    return {**diagnosticar_quadro_parado(np.frombuffer(raw,dtype=np.uint8).reshape((-1,sh,sw))),'medida':{'largura':sw,'altura':sh,'recorte':list(recorte) if recorte else None}}


def diagnosticar_nativo(path,duration):
    """The SAME gate on a native clip's stage (lanes excluded)."""
    return diagnosticar_janela_video(path,0.,duration,recorte=(0,PALCO_NATIVO[0],1080,PALCO_NATIVO[1]-PALCO_NATIVO[0]))
