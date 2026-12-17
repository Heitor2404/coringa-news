"""E414: autoridade única de tela, gatilho de expansão, mapas que chegam ao lugar e inspetor."""
import json,subprocess
import numpy as np,pytest
from PIL import Image
from src.v4.formatos import tela_e414 as T,expansao_e413 as X,ponte_cobertura_filme as P
from src.v4.formatos.escala_cartografica_e409 import aproximar
from scripts import e414_inspetor_tela as I
from tests.test_e413_estrutura import foto,video,_mapa,S
pt=lambda *bs:[{'at':i*1.,'elementos':[{'nome':'x','bbox':list(b)}]} for i,b in enumerate(bs)]
def janela(q,k):
    w,h=q['dims'];v=1080/(w*k[3]);return k[1]-v/2,k[1]+v/2

def test_prova_que_cabe_enche_a_tela_desde_o_primeiro_quadro():
    q=T.planejar(video(pontos=pt([.4,.1,.6,.9])));assert q['modo']=='COBERTURA' and q['preenchimento_medio']==1
    for k in q['camera']:
        a,b=janela(q,k);assert a<=.4+1e-6 and b>=.6-1e-6

def test_prova_em_movimento_e_seguida():
    q=T.planejar(video(pontos=pt([.1,.1,.3,.9],[.4,.1,.6,.9])));assert q['modo']=='ACOMPANHA' and q['camera'][1][1]>q['camera'][0][1] and q['preenchimento_medio']==1

def test_prova_mais_larga_e_percorrida_inteira_em_velocidade_legivel():
    q=T.planejar(video(pontos=pt([.2,.1,.7,.9])));ks=q['camera'];w=q['dims'][0];assert q['modo']=='PERCORRE' and q['preenchimento_medio']==1
    j=[janela(q,k) for k in ks];assert min(a for a,_ in j)<=.2+1e-6 and max(b for _,b in j)>=.7-1e-6
    assert all(abs(b[1]-a[1])*w*b[3]/(b[0]-a[0])<=T.VEL_MAX*1.1 for a,b in zip(ks,ks[1:]))

def test_quadro_largo_abre_inteiro_centralizado_e_avanca_ao_nucleo():
    q=T.planejar(video(pontos=pt([.5,.1,.7,.9],[0,0,1,1])));ks=q['camera'];assert q['modo']=='APROXIMACAO' and ks[0][1:3]==[.5,.5]
    assert abs(ks[-1][1]-.6)<.02 and T.preenchimento(ks[-1],*q['dims'])==1 and q['preenchimento_medio']>=.85

def test_grafico_nunca_e_recortado_e_nao_passa_por_tela_cheia():
    e=video(mostrar='Gráfico do nível do lago');q=T.planejar(e);assert q['modo']=='INTEGRAL' and not q['vazio_evitavel'] and P.ocupacao_cinematografica(e)<.45

def test_diptico_vira_paineis_que_enchem_a_tela(tmp_path):
    a=np.random.default_rng(0).integers(60,200,(1200,2400,3),np.uint8);a[:,1192:1212]=5;Image.fromarray(a).save(tmp_path/'d.png')
    e=foto(wh=(2400,1200),local_source=str(tmp_path/'d.png'));e['candidate']['aquisicao']['sha256']='d'*64
    q=T.planejar(e);assert q['modo']=='EMPILHADO' and [p['rect'] for p in q['paineis']]==[[0,0,1080,960],[0,960,1080,1920]]

def test_baixa_resolucao_nao_e_ampliada_alem_do_limite():
    q=T.planejar(video(wh=(1280,720),pontos=pt([.4,.1,.6,.9])));assert max(k[3] for k in q['camera'])<=T.ESC_MAX and q['vazio_evitavel']

def test_vazio_evitavel_dispara_expansao_so_em_cena_comum():
    larga=video(pontos=pt([0,0,1,1]));assert T.planejar(larga)['vazio_evitavel'] and X.elegivel(larga)
    assert T.planejar(video())['justificativa']=='SEM_REGIAO_REVISADA' and P.ocupacao_cinematografica(video())<.45
    sat=video(titulo='GOES-17 satellite loop',pontos=pt([0,0,1,1]));assert not T.planejar(sat)['vazio_evitavel'] and not X.elegivel(sat)
    assert T.planejar({**larga,'expansao':{'x':1}})['preenchimento_medio']==1

def test_integridade_da_camera():
    q=T.planejar(video(pontos=pt([.4,.1,.6,.9])));assert T.conferir(q,S,(1920,1080))['modo']=='COBERTURA'
    for torto in ({**q,'sha256':'b'*64},{**q,'camera':[[0,.5,.5,9.]]},{**q,'camera':[[1,.5,.5,1.]]}):
        with pytest.raises(ValueError):T.conferir(torto,S,(1920,1080))

def test_mapa_chega_ao_lugar_nomeado_sem_sair_da_regiao_revisada():
    m=_mapa([55.,40.,65.,49.],[59.6,45.],'Mar de Aral');q=aproximar(m);o,s,l,n=q['atlas']['roi']
    assert l-o<=4.51 and 55<=o<59.6<l<=65 and 40<=s<45<n<=49 and q['delta']>=2 and q['atlas']['lonlat']==m['atlas']['lonlat']

def test_mapa_atravessa_antimeridiano_com_longitude_desenrolada():
    q=aproximar(_mapa([-179.,-32.,-163.,-10.],[-175.38,-20.55],'Hunga Tonga'))['atlas'];assert abs(q['lonlat'][0]-184.62)<1e-6 and q['roi'][0]<184.62<q['roi'][2]

def test_relacao_entre_lugares_distantes_mantem_regiao_inteira():
    m={**_mapa([-179.,-25.,-140.,66.],[-152.,64.],'Alasca'),'mostrar':'Localizar o Alasca em relação a Tonga'};assert aproximar(m) is m

def _filme(p,y0,y1,cor='gray'):
    subprocess.run(['ffmpeg','-v','error','-y','-f','lavfi','-i',f'color=black:s=1080x1920:r=30:d=2','-f','lavfi','-i',f'testsrc2=s=1080x{y1-y0}:r=30:d=2','-filter_complex',f'[0][1]overlay=0:{y0}','-pix_fmt','yuv420p',str(p)],check=True)
def test_inspetor_pega_vazio_e_desvio_de_centro_nos_pixels(tmp_path):
    cam=[[0,.5,.5,.5625],[2,.5,.5,.5625]];shot={'id':'a','type':'video','start':0,'end':2,'documentary_tela_e414':{'modo':'INTEGRAL','dims':[1920,1080],'camera':cam}}
    _filme(tmp_path/'alto.mp4',120,728);r=I.inspecionar({'shots':[shot]},tmp_path/'alto.mp4');assert not r['aprovada'] and {'E414-VAZIO-EVITAVEL','E414-DESCENTRADO'}<=set(r['cenas'][0]['erros'])
    cheio={**shot,'documentary_tela_e414':{'modo':'COBERTURA','dims':[1920,1080],'camera':[[0,.5,.5,1.7778],[2,.5,.5,1.7778]]}}
    _filme(tmp_path/'ok.mp4',0,1920);assert I.inspecionar({'shots':[cheio]},tmp_path/'ok.mp4')['aprovada']
    assert not I.inspecionar({'shots':[cheio]},tmp_path/'alto.mp4')['aprovada']      # o plano diz cheio, os pixels desmentem

@pytest.mark.parametrize('x,esperado',[
    ({'estado':'direta','referente':'Mar de Aral','mudanca':'Redução visível da área alagada','referencia_estavel':'A linha de costa original'},'DIRETA_DECLARADA'),
    ({'correspondencia_acao':'direta','referente':'corpo hídrico','mudanca':'redução da área de água','referencia_estavel':'a bacia em volta não muda'},'DIRETA_DECLARADA'),
    ({'estado':'parcial','referente':'Mar de Aral','mudanca':'Redução visível da área alagada','referencia_estavel':'A linha de costa original'},'REVISAR_ACAO_ESPECIFICA'),
    ({'estado':'direta','classe':'parcial','referente':'Mar de Aral','mudanca':'Redução visível da área alagada','referencia_estavel':'A linha de costa original'},'FORMATO_INVALIDO'),
    ({'estado':'direta','referente':'Mar de Aral','mudanca':'mudou','referencia_estavel':'A linha de costa original'},'FORMATO_INVALIDO'),
    ({'referente':'Mar de Aral','mudanca':'Redução visível da área alagada','referencia_estavel':'A linha de costa original'},'FORMATO_INVALIDO')])
def test_resposta_explicita_do_revisor_nao_cai_por_forma_e_resposta_fraca_continua_fora(x,esperado):
    from src.v4.formatos import especificidade_movimento_e331 as M
    assert M.avaliar({'correspondencia_acao':x})['estado']==esperado

def test_diptico_com_datas_da_fonte_vai_em_ordem_cronologica(tmp_path):
    a=np.random.default_rng(0).integers(60,200,(1200,2400,3),np.uint8);a[:,1192:1212]=5;Image.fromarray(a).save(tmp_path/'d.png')
    e=foto(wh=(2400,1200),local_source=str(tmp_path/'d.png'),descricao='(Aral Sea: left 2014 and right 2000, 1960 extent black line)');e['candidate']['aquisicao']['sha256']='e'*64
    ps=T.planejar(e)['paineis'];assert [p['data'] for p in ps]==['2000','2014'] and [p['rect'][1] for p in ps]==[0,960] and ps[0]['limites'][0]>.5
    assert T.datas_diptico({'descricao':'Aral Sea in 2014'}) is None
