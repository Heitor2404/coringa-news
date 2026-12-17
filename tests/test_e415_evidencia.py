"""E415: cronologia, letreiro, prova por frase, relação entre lugares, emenda factual e visualização de dados."""
import json,subprocess
import numpy as np,pytest
from src.v4 import planejador_global_e405 as PG
from src.v4.formatos import cronologia_e415 as K,letreiro_e415 as L,mapa_relacao_e415 as MR,emenda_factual_e415 as EM,revisao_documental as R

def _video(p,quadros,fps=8):
    r=subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','320x180','-r',str(fps),'-i','pipe:0','-c:v','libx264','-crf','12','-pix_fmt','yuv420p',str(p)],stdin=subprocess.PIPE)
    r.communicate(b''.join(np.ascontiguousarray(q,np.uint8).tobytes() for q in quadros));assert r.returncode==0
def _cena(n,semente=0):
    rng=np.random.default_rng(semente);a=np.kron(rng.integers(20,230,(9,64,3)),np.ones((20,20,1))).astype(np.uint8)
    return [np.roll(a,-8*i,1)[:,:320] for i in range(n)]

def test_laco_e_detectado_e_o_plano_para_antes(tmp_path):
    c=_cena(40);_video(tmp_path/'laco.mp4',c+c[:24]);q,m=K.limite(tmp_path/'laco.mp4','laco',2.,5.5);assert m=='REINICIO' and 2.5<=q<=3.1
    e={'kind':'video','cap':5.5,'min':1.4,'window':{'source_in_seconds':2.},'candidate':{'local_source':str(tmp_path/'laco.mp4'),'aquisicao':{'sha256':'laco'}}}
    assert K.limitar(e)['cap']<=3.1 and K.limitar({**e,'min':5.}) is None

def test_cena_que_avanca_ou_fica_parada_nao_e_reinicio(tmp_path):
    _video(tmp_path/'a.mp4',_cena(64));assert K.limite(tmp_path/'a.mp4','avanca',0.,8.)==(8.,None)
    _video(tmp_path/'p.mp4',[_cena(1)[0]]*64);assert K.limite(tmp_path/'p.mp4','parada',0.,8.)==(8.,None)

def test_vai_e_volta_e_inversao(tmp_path):
    c=_cena(32);_video(tmp_path/'v.mp4',c+c[::-1]);q,m=K.limite(tmp_path/'v.mp4','volta',0.,8.);assert m in('INVERSAO','REINICIO') and q<=4.6

def test_letreiro_nao_sai_cortado():
    b=[[.60,.90,.99,.95]];j=lambda x,y,s:[x-1080/(1920*s)/2,y-1920/(1080*s)/2,x+1080/(1920*s)/2,y+1920/(1080*s)/2]
    assert L.cortados(b,j(.6,.5,1.7778)) and not L.cortados(b,j(.2,.5,1.7778))
    x,y,s,ok=L.ajustar(b,.6,.5,1.7778,[1920,1080],nucleo=[.5,.2,.62,.7],esc_max=2.06);assert ok and not L.cortados(b,j(x,y,s)) and x-540/(1920*s)<=.51 and x+540/(1920*s)>=.61

def test_letreiro_fixo_e_achado_e_textura_comum_nao(tmp_path):
    import cv2
    qs=[]
    for f in _cena(32):
        f=cv2.GaussianBlur(np.ascontiguousarray(f),(31,31),0)//2;f=cv2.resize(f,(1280,720));cv2.putText(f,'GOES-17 CH-13',(700,690),cv2.FONT_HERSHEY_SIMPLEX,1.4,(255,255,255),3);qs.append(cv2.resize(f,(1280,720)))
    p=tmp_path/'l.mp4';r=subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','1280x720','-r','8','-i','pipe:0','-crf','12','-pix_fmt','yuv420p',str(p)],stdin=subprocess.PIPE);r.communicate(b''.join(q.tobytes() for q in qs))
    b=L.blocos(p,'letra',0,3.8);assert len(b)==1 and b[0][0]<.56 and b[0][2]>.75 and b[0][1]>.85
    _video(tmp_path/'s.mp4',_cena(32));assert L.blocos(tmp_path/'s.mp4','sem',0,3.8)==[]

def _op(ch,sha):return {'chave':ch,'reserva':{'sha':sha},'cap':3.8,'min':1.4,'qualidade':.5,'modalidade':'photo'}
def test_foto_unica_de_uma_frase_vence_foto_reserva_de_outra():
    """Caso real da hidrelétrica: n1_3_s1 (reserva do núcleo) tomava a única foto de f5:2."""
    n={'a':{'central':True,'nucleo':'f1:1','unidade':'f1:1'},'a_s1':{'central':True,'nucleo':'f1:1','unidade':'f1:1'},'b':{'central':True,'nucleo':None,'unidade':'f5:2'}}
    o={'a':[_op('a0','x')],'a_s1':[_op('s0','y')],'b':[_op('b0','y')]}
    r=PG.planejar(n,o,lambda p,q:p['sha']==q['sha'],minimo_s=1);assert set(r['escolha'])=={'a','b'} and r['pontuacao']['unidades']==2

def test_nucleo_continua_na_frente_de_frase_opcional():
    n={'a':{'central':True,'nucleo':'f1:1','unidade':'f1:1'},'b':{'central':True,'nucleo':None,'unidade':'f5:2'}};o={'a':[_op('a0','y')],'b':[_op('b0','y')]}
    assert set(PG.planejar(n,o,lambda p,q:p['sha']==q['sha'],minimo_s=1)['escolha'])=={'a'}

def test_mapa_de_relacao_mostra_os_dois_lugares_e_para_no_destino():
    T={'name':'Tonga','lat':-20.5532,'lon':-175.3841,'source':'https://x.y','scope':'place'};A={'name':'Alasca','lat':63.83,'lon':-152.,'source':'https://x.y','scope':'place'}
    from src.v4.formatos import plano as P
    _,p,r=MR.planejar({'raster':'ne2_pacifico','points':[T,A]});o,d=p['rotulos'];assert r['mode']=='RELACAO_DOIS_LUGARES' and o['t1']-o['t0']>=1.1
    for x,t in ((o,o['t0']),(o,o['t1']),(d,d['t0']),(d,4.9)):
        a,b=P.projetar(P.camera_em(p['palco'],t),*x['lonlat']);assert 48<=a<=1032 and 120<=b<=1800
    assert P.camera_em(p['palco'],4.0)['zoom']==pytest.approx(P.camera_em(p['palco'],4.9)['zoom'],abs=1e-3)
    with pytest.raises(ValueError):MR.planejar({'raster':'ne2_pacifico','points':[{**T,'source':''},A]})

def _rel():
    v='A técnica surgiu na Europa. Nos Estados Unidos começou em 1930.'
    c={'id':'x','tema':'T','fatos':[{'id':'f7','descricao':v,'fonte':'https://a.b','curadoria_documental':{'texto_revisado':v}}],'necessidades':[{'id':'n1','fatos':['f7'],'mostrar':'a'},{'id':'dyn','fatos':['f7'],'mostrar':'Registro | Frase factual: Nos Estados Unidos começou em 1930.'}],
       'chapters':[{'title':'C','speech':v,'source':'https://a.b','needs':['n1','dyn']}],'editorial_asset_first':{'schema':'coringa.asset_first.v1','core_units':['f7:1'],'motion_units':[],'review_units':{'n1':'f7:1','dyn':'f7:2'},'complement_units':{},'subject_queries':['x']}}
    return {'publish':False,'case':c,'triagem':[dict(n,necessidade='registro') for n in c['necessidades']],'cobertura':[{'necessidade_id':'n1'},{'necessidade_id':'dyn'}],'asset_first':{'options':[{'id':'n1','unit':'f7:1'},{'id':'dyn','unit':'f7:2'}]}}
def test_emenda_troca_a_frase_descarta_so_a_prova_antiga_e_liga_o_mapa(monkeypatch):
    from src.v4.formatos import asset_first_e405 as AF
    monkeypatch.setattr(AF,'units',lambda c:{f"f7:{i}":{'fact':'f7','text':t,'source':'s'} for i,t in enumerate(c['fatos'][0]['descricao'].split('. '),1)})
    n='A técnica surgiu na Europa. Nos Estados Unidos começou em 1929, em Connecticut.'
    need={'id':'m1','fatos':['f7'],'mostrar':'Localizar','necessidade':'territorio'};at={'need_id':'m1','fatos':['f7'],'mostrar':'Localizar','fonte_localizacao':'https://c.d','publish':False}
    em={'fatos':[{'id':'f7','descricao':n,'curadoria_documental':{'texto_revisado':n,'estado':'REVISADA','fontes':[{'url':'https://c.d'}]}}],'mapas':[{'unidade':'f7:2','necessidade':need,'atlas_review':at}]}
    r,_,rec=EM.aplicar(_rel(),em);assert rec['provas_descartadas']==['dyn'] and r['case']['chapters'][0]['needs']==['n1','m1'] and r['case']['chapters'][0]['speech']==n and r['cobertura'][-1]['estado']=='DELEGAR_ATLAS'
    assert EM.aplicar(r,em)[0]==r
    em['fatos'][0]['curadoria_documental']['texto_revisado']='outra'
    with pytest.raises(ValueError):EM.aplicar(_rel(),em)

def test_visualizacao_de_dados_so_quando_pedida_e_de_instituicao():
    n={'evidencia_visual':'movimento','mostrar':'Mostrar a onda em visualização baseada em dados de satélite | Frase factual: x'};c={'titulo':'GOES-17 satellite loop','credito':'NASA/Goddard'}
    assert R.visualizacao_de_dados(n,c) and not R.visualizacao_de_dados({**n,'mostrar':'Mostrar a onda'},c) and not R.visualizacao_de_dados(n,{'titulo':'wave','credito':'Fulano'}) and not R.visualizacao_de_dados(n,{**c,'descricao':'computer generated simulation'})

def test_registro_de_emendas_e_valido():
    d=json.loads(EM.REGISTRO.read_text());assert d['publicar'] is False
    for c in d['casos'].values():
        for f in c.get('fatos') or []:assert f['curadoria_documental']['texto_revisado']==f['descricao'] and all(x['ancoras'] for x in f['curadoria_documental']['fontes'])

def test_resposta_malformada_de_uma_fonte_nao_derruba_a_descoberta(tmp_path):
    from src.v4 import descoberta_universal_e407 as U
    p=U.Portfolio(tmp_path/'c.json');assert p.discover('estuary',lambda k,q:{}['message'],provider='ruim')==[] and p.errors[0]['error']=='KeyError'
    ok=lambda k,q:[U.lead('https://a.org/x',k if k in('image','video') else 'web','estuary photo',provider='boa')];assert p.discover('estuary',ok,provider='boa')

def test_fila_usa_acervo_nao_revisado_e_exige_autorizacao(monkeypatch):
    from src.v4.formatos import fila_evidencia_e415 as F,asset_first_e405 as AF
    monkeypatch.setattr(AF,'units',lambda c:{'f1:1':{'text':'a b c'},'f2:1':{'text':'d e'}});monkeypatch.setattr(F,'janelas',lambda c,**k:[1.0])
    v=lambda t,s,**k:{'titulo':t,'tipo':'video','local_source':'x','aquisicao':{'sha256':s},'fonte':'commons_video','pagina':'https://a/'+s,**k}
    r={'case':{'editorial_asset_first':{'core_units':['f2:1'],'review_units':{'n1':'f1:1','n2':'f2:1'},'subject_queries':['Hunga Tonga']}},
       'triagem':[{'id':'n1','evidencia_visual':'movimento','consultas_en':['lightning plume satellite']},{'id':'n2','evidencia_visual':'movimento','consultas_en':['tsunami coast wave']}],
       'cobertura':[{'necessidade_id':'n1','rodadas':[{'pesquisa':{'candidatos':[v('Tsunami wave reaches coast','a',decisao={'estado':'x'}),v('Lightning inside eruption plume','b')]}}]}]}
    q=F.montar(r,{'reviewed_units':[]});assert [(f['unidade'],f['acao']) for f in q['fila']]==[('f2:1','REVISAR_ACERVO'),('f1:1','REVISAR_ACERVO')] and q['fila'][1]['acervo'][0]['sha256']=='b' and q['credito_cobertura'] is False
    base={'limites':{'chamadas_visao':16},'casos':{'c':{'livro':'l','necessidades':{}}}};p=F.plano_dirigido(q,base,'c',1);assert list(p['casos']['c']['necessidades'])==['n2'] and p['limites']['chamadas_visao']==1
    with pytest.raises(ValueError):F.plano_dirigido(q,base,'c',0)

def test_credito_em_tela_nao_mostra_codigo_html():
    from src.v4.formatos.ponte_cobertura_filme import credito_em_tela as C
    assert C('Aral — CSU/CIRA &amp; NOAA (Public domain), Wikimedia Commons')=='CSU/CIRA & NOAA (Public domain), Wikimedia Commons'

def test_moldura_de_escaneio_sai_do_quadro_e_ceu_continua(tmp_path):
    import cv2,numpy as np
    from src.v4.formatos import moldura_e415 as M,tela_e414 as T
    rng=np.random.default_rng(1);foto=rng.integers(70,190,(1500,1900,3),np.uint8)
    f=np.full((1500,1900,3),255,np.uint8);f[25:-25,30:-30]=0;f[60:-60,60:-60]=foto[60:-60,60:-60]
    p=tmp_path/'a.png';cv2.imwrite(str(p),f);u=M.area_util(p,'m1');assert u and .03<u[0]<.045 and .95<u[2]<.97
    ceu=foto.copy();ceu[:400]=250;q=tmp_path/'b.png';cv2.imwrite(str(q),ceu);assert M.area_util(q,'m2') is None
    preto=np.zeros_like(foto);preto[500:1000,600:1300]=foto[500:1000,600:1300];r=tmp_path/'c.png';cv2.imwrite(str(r),preto);assert M.area_util(r,'m3') is None
    e={'kind':'photo','cap':3.8,'need':{'mostrar':'peça'},'candidate':{'titulo':'peca','local_source':str(p),'aquisicao':{'sha256':'m1','width':1900,'height':1500},'decisao':{'evidencia_direta_normalizada':{'bbox':[.2,.2,.75,.85],'escala_origem':'xy_0_1000'}}}}
    t=T.planejar(e);assert t['sha256']=='m1' and t['dims']==[1900,1500] and t['moldura_fonte']==u and t['preenchimento_medio']>=.98
    for k in t['camera']:
        vw,vh=1080/(1900*k[3]),1920/(1500*k[3]);assert k[1]-vw/2>=u[0]-1e-3 and k[1]+vw/2<=u[2]+1e-3 and k[2]-vh/2>=u[1]-1e-3 and k[2]+vh/2<=u[3]+1e-3
    assert T.conferir(t,'m1',(1900,1500))['modo']==t['modo']
