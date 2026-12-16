"""E413: rotas de enquadramento, master 1080x1920 e ligação ao planejador. Sem rede, IA ou GPU."""
import json,subprocess
from pathlib import Path
import numpy as np,pytest
from PIL import Image
from src.v4.formatos import travessia_e413 as T,palco_duplo_e413 as D,expansao_e413 as X
from src.v4.formatos import ponte_cobertura_filme as P

S='a'*64
def foto(bbox=(.02,.1,.98,.9),mostrar='Mostrar navios de pesca abandonados',wh=(3000,2000),papel='consequencia',**k):
    return {'kind':'photo','cap':3.8,'min':1.4,'need':{'id':'n','necessidade':'registro','mostrar':mostrar,'papel_visual':papel},
            'candidate':{'aquisicao':{'sha256':S,'width':wh[0],'height':wh[1]},'decisao':{'revisao_id':'r','evidencia_direta_normalizada':{'bbox':list(bbox),'escala_origem':'xy_0_1'}},**k}}
def video(titulo='Fishing boats',mostrar='Mostrar barcos',wh=(1920,1080),pontos=None):
    return {'kind':'video','cap':3.8,'min':1.4,'window':{'source_in_seconds':2.},'framing':{'modo':'relacao_observada','pontos':pontos} if pontos else None,
            'need':{'id':'n','necessidade':'registro','mostrar':mostrar,'papel_visual':'acao','fatos':['f1'],'consultas_en':['fishing boats at sea']},
            'candidate':{'titulo':titulo,'local_source':'x.mp4','aquisicao':{'sha256':S,'width':wh[0],'height':wh[1]},'decisao':{'revisao_id':'r'}}}

def test_travessia_mostra_toda_a_evidencia_e_respeita_velocidade():
    q=T.propor({'bbox':[.1,0,.9,1]},(3000,2000));vw=2/3
    ini=q['position'][0]*(1-vw);fim=q['travessia'][0]*(1-vw)
    assert ini<=.1 and fim+vw>=.9 and q['percurso_px']/(q['min_s']-T.REPOUSO_S)<=T.VEL_MEDIA_MAX+1
    assert T.propor({'bbox':[.4,0,.6,1]},(3000,2000)) is None      # cabe parada
    assert T.propor({'bbox':[.1,0,.9,1]},(800,700)) is None        # ampliaria demais

@pytest.mark.parametrize('mostrar',['Comparar o lago antes e depois','Mapa da região','Gráfico de nível'])
def test_travessia_veta_relacao_e_dado(mostrar):
    assert T.da_entrada(foto(mostrar=mostrar)) is None and T.da_entrada(foto()) is not None and T.da_entrada(foto(papel='comparacao')) is None

def test_travessia_veta_diptico(tmp_path):
    a=np.random.default_rng(0).integers(60,200,(600,1200,3),np.uint8);b=a.copy();b[:,596:606]=5
    for n,x in (('a',a),('b',b)):Image.fromarray(x).resize((2400,1200)).save(tmp_path/f'{n}.png')
    assert not T.mosaico(tmp_path/'a.png','aa') and T.mosaico(tmp_path/'b.png','bb')

def test_ocupacao_usa_rotas_so_quando_permitido():
    e=foto();assert P.ocupacao_cinematografica(e,travessia=False)<.45<P.ocupacao_cinematografica(e)
    v=video(pontos=[{'at':0,'elementos':[{'nome':'nuvem','bbox':[.3,.2,.7,.8]}]}]);assert P.ocupacao_cinematografica(v,travessia=False)<.45<P.ocupacao_cinematografica(v)

def test_palco_duplo_mantem_quadro_inteiro_e_exige_regiao():
    g=D.da_entrada(video(pontos=[{'at':0,'elementos':[{'nome':'x','bbox':[.8,.8,1,1]}]}]));assert g['topo_px']+g['detalhe_px']+6==1080 and g['janela'][2]<=1 and D.da_entrada(video()) is None
    assert D.conferir(g,S,(1920,1080))['janela']==g['janela']
    with pytest.raises(ValueError):D.conferir({**g,'janela':[0,0,.45,.4]},S,(1920,1080))

def test_expansao_nunca_inventa_geografia():
    assert X.elegivel(video());assert not X.elegivel(video(titulo='GOES-17 satellite loop'));assert not X.elegivel(video(mostrar='Imagens de satélite do mar'));assert not X.elegivel(video(wh=(1080,1920)))
    p=X.pedido(video(),'x.mp4','NOAA');assert p['frames']%4==1 and p['frames']/16>=3.8 and p['coverage_credit'] is False and 'fishing boats' in p['prompt']

def lavfi(p,spec,n,crf=1):subprocess.run(['ffmpeg','-v','error','-y','-f','lavfi','-i',spec,'-frames:v',str(n),'-c:v','libx264','-crf',str(crf),'-pix_fmt','yuv420p',str(p)],check=True)

def test_interpolacao_supera_repetir_quadro():
    import cv2
    from scripts import visual_recovery_master as M
    rng=np.random.default_rng(1);base=cv2.GaussianBlur(rng.integers(0,255,(M.H+80,M.W+80,3),np.uint8),(0,0),4)
    f=lambda d:base[d:d+M.H,d:d+M.W];it=M.Interp();it.pair(f(0),f(16));mse=lambda a,b:float(((a[60:-60,60:-60].astype(int)-b[60:-60,60:-60])**2).mean())
    assert mse(it.at(.5),f(8))<mse(f(0),f(8))/10

def test_master_contrato_nucleo_indice_e_ponte(tmp_path):
    """Fonte e 'gerado' sintéticos: prova o encanamento, não qualidade de modelo."""
    from scripts import visual_recovery_master as M,e413_master_bridge as B
    src=tmp_path/'src.mp4';lavfi(src,'testsrc2=size=1920x1080:rate=30',120);cand=tmp_path/'c.mp4';lavfi(cand,'testsrc=size=432x768:rate=16',41)
    d=tmp_path/'store/cache/k';d.mkdir(parents=True);sha=M.sha(src);r=M.build(cand,src,d/'master.mp4',start_s=.5,up=M.bicubic,source_sha=sha);(d/'master.json').write_text(json.dumps(r))
    assert (r['frames'],r['fps'],r['dimensions'],r['core_native_fps'])==(76,30,[1080,1920],True)
    ix=X.Indice(tmp_path/'store');e=ix.buscar(sha,1.,1.5);assert e and ix.buscar(sha,1.,9) is None and ix.buscar('b'*64,1.,1.) is None
    pub=tmp_path/'pub';(pub/'film_editorial').mkdir(parents=True);(pub/f'film_editorial/{sha}.mp4').write_bytes(src.read_bytes())
    shot={'id':'s','type':'video','evidence':'representative','asset':f'film_editorial/{sha}.mp4','source_in_seconds':1.,'start':0,'end':1.5,'expansao_e413':{k:e[k] for k in ('path','sha256','source_sha256','start_s','duration_s','profile')}}
    props={'preview':True,'private_review_only':True,'documentary_media_preview':True,'shots':[json.loads(json.dumps(shot))]}
    got=B.attach_all(props,pub);assert got[0]['offset_s']==.5 and got[0]['master'] and not got[0]['publish']
    torto=json.loads(json.dumps(shot));torto['expansao_e413']['start_s']=0.
    (d/'master.json').write_text(json.dumps({**r,'start_s':3.}))
    with pytest.raises((ValueError,StopIteration)):B.attach(torto,pub)
    assert X.Indice(tmp_path/'store').buscar(sha,1.,1.5) is None


def _mapa(roi,ponto,label,caso='caso_x'):
    return {'case_id':caso,'need_id':'n2_1','id':'m','objective':'localizacao','duration_s':5.5,'fonte_localizacao':'https://example.org/p','atlas':{'roi':roi,'lonlat':ponto,'label':label}}

def test_area_ampla_vira_rota_em_vez_de_bloqueio(monkeypatch,tmp_path):
    from scripts import e413_consolidar as C,qa_documentario_geografia_e219 as G
    amplo=_mapa([-179.,-32.,-163.,-10.],[-175.38,-20.55],'Hunga Tonga');regional=_mapa([55.,40.,65.,49.],[59.6,45.],'Mar de Aral')
    assert C.precisa_mapa_amplo(amplo) and not C.precisa_mapa_amplo(regional)
    visto={}
    def clip(ch,span,**k):visto.update(span=span,plano=k['plano_resolvido']);return tmp_path/'a.mp4',tmp_path/'p.json'
    monkeypatch.setattr(G,'mapclip',clip);monkeypatch.chdir(Path(__file__).parents[1])
    C.mapa_amplo({'id':'n2_1'},amplo,None,None);assert visto['span']==5. and visto['plano']['rotulos'][0]['nome']=='Hunga Tonga'

def test_mapa_revisado_chega_ao_planejador_com_cache(monkeypatch,tmp_path):
    from scripts import e413_consolidar as C,entregas_integral_e405 as E
    from src.v4.formatos import ponte_mapa_atlas as B
    n={'id':'n1','fatos':['f1'],'mostrar':'Onde fica','necessidade':'territorio','solicitacao_atlas':{'objetivo':'localizacao'}}
    rep={'publish':False,'case':{'id':'c1','atlas_reviews':[{'need_id':'n1'}]},'cobertura':[{'necessidade_id':'n1','estado':'DELEGAR_ATLAS'}],'triagem':[n]}
    (tmp_path/'m.mp4').write_bytes(b'v');(tmp_path/'p.json').write_text('{}');usos=[]
    monkeypatch.setattr(E,'review_scope',lambda n,m,c:m);monkeypatch.setattr('src.v4.formatos.escala_cartografica_e409.detalhe',lambda m:m);monkeypatch.setattr(B,'validar_comprovante',lambda r:[]);monkeypatch.setattr(C,'CACHE',tmp_path/'cache')
    prod=lambda *a:usos.append(1) or {'local_source':str(tmp_path/'m.mp4'),'atlas_proof':str(tmp_path/'p.json')}
    for _ in range(2):
        atlas,audit=C.mapas(rep,produtor=prod);assert atlas['n1']['necessidade_id']=='n1' and audit[0]['status']=='COMPROVANTE_GERADO'
    assert usos==[1]

def test_motor_pronto_adulterado_nunca_executa(monkeypatch,tmp_path):
    import lzma
    from scripts import visual_recovery_jobs as J
    man=json.loads((J.HERE/'visual_recovery_engine.json').read_text());assert man['revision']==J.WEIGHTS['sdcpp']['revision'] and {'cpu-avx2','cpu-avx512','cuda13-sm75'}==set(man['builds'])
    marca=tmp_path/'executou';ruim=lzma.compress(f'#!/bin/sh\ntouch {marca}\n'.encode())
    monkeypatch.setattr(J,'fetch',lambda r,d:Path(d).write_bytes(ruim))
    assert J.prebuilt_sdcpp(tmp_path,'cpu') is None and not marca.exists()
