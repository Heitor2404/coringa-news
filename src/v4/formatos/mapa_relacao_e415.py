"""E415 — mapa que RELACIONA dois lugares distantes: abre com os dois na tela, nomeia a
origem e aproxima até o destino, onde para. Usa a câmera, o fiscal e as bases do ATLAS num
único beat; não traça rota, distância nem alcance. Antes, os dois pontos viravam um só
território gigante, coberto pelo próprio título, e o fiscal reprovava."""
import copy
from . import plano as A,ponte_mapa_atlas as B
CHEGA=.72                     # fração do tempo até parar no destino
CAIXA=(120,300,960,1640)      # a origem precisa ser vista dentro desta área na abertura

def planejar(spec,*,span=5.0):
    """spec: {'raster','points':[origem, destino]} com fonte https em cada ponto."""
    from scripts import qa_e409_native_commercial as C,qa_e409_localizadores as L
    o,d=spec['points'][:2];meta=A.raster_info(spec['raster']);w,s,e,n=meta['bbox']
    if any(not str(x.get('source','')).startswith('https://') for x in (o,d)):raise ValueError('E415-RELACAO-FONTE')
    ch,p,_=C.plan({**spec,'points':[d]},span=span)
    o,d=({**x,'lon':L.unwrap(x['lon'],w,e)} for x in (o,d));k0=p['palco'][0];zfim=k0.get('zoom_teto') or k0['camera']['zoom']
    (ox,oy),(dx,dy)=A.merc(o['lon'],o['lat']),A.merc(d['lon'],d['lat']);x0,y0,x1,y1=CAIXA;erros=[]
    for zf,i in ((zfim-c*.3,i) for c in range(4) for i in range(50)):
        zi=zf-.8-i*.05;ws=512*2**zi
        if zi<A.Z_MIN:continue
        for ax in (540.,300.,400.,680.,780.):
            for ay in (920.,820.,740.,680.,620.,560.,1150.):
                if not(x0<=ax+(ox-dx)*ws<=x1 and y0<=ay+(oy-dy)*ws<=y1):continue
                q=copy.deepcopy(p);k=q['palco'][0]
                roi=[d['lon']-1.5,d['lat']-1,d['lon']+1.5,d['lat']+1];k['roi']=roi;q['beats'][0]['roi']=roi
                k['camera']={'foco':[d['lon'],d['lat']],'ancora':[ax,ay],'zoom':zi};k['movimento']='aproxima';k['dur_camera']=0
                k['dur_deriva']=span*CHEGA;k['deriva']=(zf-zi)/k['dur_deriva'];k['zoom_teto']=zf
                q['rotulos']=[{'nome':o['name'],'lonlat':[o['lon'],o['lat']],'t0':.35,'t1':span*.46,'estilo':'ponto'},{'nome':d['name'],'lonlat':[d['lon'],d['lat']],'t0':.55,'t1':span,'estilo':'ponto'}]
                try:
                    # o nome da origem sai junto com ela; precisa ficar legível por 1,1 s no mínimo
                    r0=q['rotulos'][0];fora=next((j/30 for j in range(int(span*30)) if not(60<=(xy:=A.projetar(A.camera_em(q['palco'],j/30),*r0['lonlat']))[0]<=1020 and 140<=xy[1]<=1780)),span)
                    r0['t1']=round(min(r0['t1'],fora-.05),3)
                    if r0['t1']-max(r0['t0'],q['rotulos'][1]['t0'])<1.1:raise ValueError('E415-RELACAO-ORIGEM-CURTA')
                    for j in range(int(span*30)):
                        c=A.camera_em(q['palco'],j/30)
                        if not A.cobre(meta,A.tela_lonlat(c)) or c['zoom']>meta['nitido_ate']+1e-6:raise ValueError('E415-RELACAO-BASE')
                        for r in q['rotulos']:
                            px,py=A.projetar(c,*r['lonlat'])
                            if r['t0']<=j/30<=r['t1'] and not(48<=px<=1032 and 120<=py<=1800):raise ValueError('E415-RELACAO-PONTO-FORA')
                    # The destination focus becomes visible AFTER the initial relationship.
                    # This is a real change in the rendered map, not an artificial timestamp.
                    q['e425_arrival']={'nome':d['name'],'lonlat':[d['lon'],d['lat']], 't':span*.56,'origin':o['name']}
                    from .direcao_visual_e422 import relation_context,arrival_event
                    if arrival_event(q) is None:raise ValueError('E425-ARRIVAL-NOT-VISIBLE')
                    prova=B.verificar_plano(q,0,span)
                    relation=relation_context([o,d])
                    if relation is None:raise ValueError('E423-RELACAO-RECIBO')
                    ch={**ch,'relation_context':relation}
                    return ch,q,{'mode':'RELACAO_DOIS_LUGARES','zoom':[round(zi,2),round(zf,2)],'ancora':[ax,ay],'raster_sha256':meta['sha256'],'fiscal':prova,'points':[o,d]}
                except (ValueError,KeyError,TypeError) as x:erros.append(str(x)[:260])
    raise ValueError('E415-RELACAO '+str(erros[-2:]))
