import copy,json
import pytest
from src.v4 import revisor_local_e426 as J,veto_semantico_e426 as V,recuperador_e426 as R
CEGO={'medium':'photo_or_video','main_subject':'metal boxes with cylinders over a creek','visible_action':'water runs','readability':'clear'}
def juizo(**k):return {'source_says_it_is':'x y','statement_needs':'x y','same_thing':'same_thing','needed_object_visible':'yes','needed_action_visible':'not_needed','problem':'none','viewer_would_be_misled':'no','verdict':'demonstrates',**k}

@pytest.mark.parametrize('cego,j,mov,esp',[
    ({},{},False,('direta','DEMONSTRA_A_FALA')),
    ({},{'same_thing':'different_thing'},False,('recusa','FONTE_DECLARA_OUTRA_COISA')),           # rodas de oração, carneiro hidráulico
    ({'readability':'unclear'},{},False,('recusa','IMAGEM_ILEGIVEL')),                             # válvula que era um borrão
    ({},{'viewer_would_be_misled':'yes'},False,('recusa','ESPECTADOR_SERIA_ENGANADO')),
    ({},{'needed_object_visible':'no'},False,('recusa','OBJETO_PEDIDO_AUSENTE')),
    ({},{'same_thing':'source_does_not_say'},False,('contexto','SO_CONTEXTO_VERDADEIRO')),
    ({},{'needed_action_visible':'no'},True,('contexto','ACAO_NAO_VISIVEL')),
    ({},{'verdict':'only_related_background','needed_action_visible':'no'},False,('contexto','SO_CONTEXTO_VERDADEIRO')),
    ({},{'verdict':'only_related_background'},False,('direta','OBJETO_IDENTIFICADO_E_VISIVEL')),
    ({},{'verdict':'does_not_support'},False,('recusa','OBJETO_PEDIDO_AUSENTE'))])
def test_quem_decide_e_o_codigo_e_a_duvida_nunca_vira_prova(cego,j,mov,esp):
    assert J.decidir({**CEGO,**cego},juizo(**j),movimento=mov)==esp

def test_primeira_pergunta_e_cega_e_juizo_nao_se_repete():
    vistos=[]
    def p(im,t,s):vistos.append(t);return CEGO if s is J.CEGO else juizo()
    r=J.Revisor(p,modelo='m');n={'mostrar':'Mostrar SEGREDO | Frase factual: SEGREDO','sujeito':'SEGREDO','evidencia_visual':'estatica'}
    a=r.julgar([b'i'],n,'SEGREDO fala',{'titulo':'t','descricao':'SEGREDO'});b=r.julgar([b'i'],n,'SEGREDO fala',{'titulo':'t','descricao':'SEGREDO'})
    assert 'SEGREDO' not in vistos[0] and 'SEGREDO' in vistos[1] and len(vistos)==2 and r.reusos==1 and a is b and a['publicar'] is False
    r.julgar([b'i'],n,'outra fala',{'titulo':'t'});assert len(vistos)==3          # a descrição cega dos mesmos quadros é reusada

def test_vetos_registrados_cobrem_as_tres_cenas_da_hidro_e_o_alcance_e_respeitado():
    v=json.loads(V.ARQ.read_text());q={x['necessidade']:x for x in v['vetos'] if x['pauta']=='hidro'};assert {'n6_1','n4_2','n2_2','n8_1','n5_3'}<=set(q)
    for i in('n6_1','n4_2','n2_2'):
        x=q[i];assert x['alcance']=='sujeito' and V.motivo({'sujeito':x['sujeito'],'mostrar':'qualquer outro pedido'},{'aquisicao':{'sha256':x['sha256']}})
        assert V.motivo({'sujeito':'Outra pauta sobre budismo','mostrar':x['pedido']},{'aquisicao':{'sha256':x['sha256']}}) is None
    x=q['n5_3'];assert V.motivo({'sujeito':x['sujeito'],'mostrar':'outro pedido'},{'aquisicao':{'sha256':x['sha256']}}) is None

def _rel(sha,sel=True):
    d={'estado':'PERTINENTE_PRIVADO','necessidade_id':'n','revisao_id':'r','publicar':False}
    c={'fonte':'commons','source_id':1,'titulo':'a','aquisicao':{'sha256':sha},'decisao':d,'selecao_janela':{'x':1},'janelas':[{'decisao':dict(d)}]}
    x=next(v for v in json.loads(V.ARQ.read_text())['vetos'] if v['necessidade']=='n6_1')
    return {'triagem':[{'id':'n','sujeito':x['sujeito'],'mostrar':x['pedido']}],'cobertura':[{'necessidade_id':'n','estado':'CANDIDATO_PRIVADO_REVISADO','selecionado':['commons',1],'rodadas':[{'pesquisa':{'candidatos':[c]}}]}]},x
def test_prova_vetada_nao_volta_de_checkpoint_antigo_nem_por_janela():
    _,x=_rel('0'*64);r,_=_rel(x['sha256']);assert len(V.limpar(r))==1
    c=r['cobertura'][0]['rodadas'][0]['pesquisa']['candidatos'][0];assert c['decisao']['estado']=='INSUFICIENTE' and c['janelas'][0]['decisao']['estado']=='INSUFICIENTE' and 'selecao_janela' not in c and 'selecionado' not in r['cobertura'][0] and r['cobertura'][0]['estado']=='LACUNA_PENDENTE'
    assert V.limpar(r)==[];r,_=_rel('1'*64);assert V.limpar(r)==[] and r['cobertura'][0]['selecionado']
def test_decisao_canonica_respeita_o_veto_antes_de_qualquer_revisao():
    from src.v4.formatos import revisao_documental as RD
    _,x=_rel('0'*64);d=RD.decidir({'id':'n','sujeito':x['sujeito'],'mostrar':x['pedido']},{'aquisicao':{'sha256':x['sha256']}},{},tipo='video');assert d['estado']=='INSUFICIENTE' and d['motivo']=='E426-PROVA-SEMANTICA-REPROVADA'
def test_juizo_local_so_veta_depois_de_homologado_e_so_o_mesmo_pedido():
    c={'aquisicao':{'sha256':'a'*64},'juizos_locais':[{'sha256':'a'*64,'classe':'recusa','motivo':'X','pedido':'Mostrar A | Frase factual: b','homologado':False}]}
    n={'sujeito':'s','mostrar':'Mostrar A'};assert V.motivo(n,c) is None;c['juizos_locais'][0]['homologado']=True;assert V.motivo(n,c) and V.motivo({**n,'mostrar':'Mostrar B'},c) is None

@pytest.mark.parametrize('c,ok',[({'fonte':'commons','licenca':'CC BY 4.0','credito':'Ana (CC BY 4.0)'},1),({'fonte':'commons','licenca':'CC BY-NC 4.0','credito':'Ana'},0),({'fonte':'commons','licenca':'CC BY-ND 4.0','credito':'Ana'},0),
    ({'fonte':'openverse','licenca':'','credito':'Ana'},0),({'fonte':'commons','licenca':'CC BY 4.0','credito':'Autor desconhecido (CC BY 4.0)'},0),({'fonte':'archive_video','licenca_url':'https://creativecommons.org/licenses/by-nc/4.0/'},0),({'fonte':'archive_video','licenca_url':'https://creativecommons.org/publicdomain/mark/1.0/'},1)])
def test_licenca_incompativel_com_monetizacao_cai_antes_do_download(c,ok):assert R.comercial(c) is bool(ok)

def _caso():
    f=lambda i,t:{'id':i,'descricao':t,'fonte':'https://a.b'}
    c={'id':'x','tema':'Tema','fatos':[f('f1','Uma frase curta aqui.'),f('f2','Outra frase curta aqui.')],'necessidades':[{'id':'n1','fatos':['f1'],'sujeito':'S','mostrar':'m'},{'id':'n2','fatos':['f2'],'sujeito':'S','mostrar':'m'}],
       'chapters':[{'speech':'Uma frase curta aqui.','needs':['n1']},{'speech':'Outra frase curta aqui.','needs':['n2']}],'editorial_asset_first':{'schema':'coringa.asset_first.v1','core_units':['f1:1'],'motion_units':[],'review_units':{'n1':'f1:1','n2':'f2:1'},'complement_units':{},'subject_queries':['tema']}}
    return {'publish':False,'case':c,'triagem':copy.deepcopy(c['necessidades']),'cobertura':[{'necessidade_id':'n1'},{'necessidade_id':'n2'}]}
class Aq:
    def __init__(s):s.pool={'p':{'c':{'titulo':'Usina','tipo':'foto','fonte':'commons','source_id':9,'pagina':'p','licenca':'CC0','credito':'Ana'}}};s.ativos=[];s.assunto_en='usina';s.tentados={};s.cont={};s.baixou=0
    def buscar(s,q,t):pass
    def fila(s,q,m):return ['p']
    def afinidade(s,t,q):return 0.
    def adquirir(s,k,n):s.baixou+=1;s.ativos.append({'chave':'p','candidato':{**s.pool['p']['c'],'aquisicao':{'sha256':'a'*64},'local_source':'x'},'termos':set()})
def test_recuperador_cria_necessidade_so_com_prova_dupla_e_nao_reusa_a_mesma_imagem(monkeypatch,tmp_path):
    from scripts import e426_homologar as H
    monkeypatch.setattr(H,'quadros_de',lambda *a,**k:[b'q'])
    tiro={'thing_pt':'a usina identificada','kind':'still_photo','queries_en':['a b','c d']}
    def local(im,t,s,max_tokens=0):return {'things':[tiro,tiro]} if s is R.OPCOES else {'picks':[{'id':0,'shot':0},{'id':7,'shot':0}]}
    rep=_caso();aq=Aq();ret={'v':'PERTINENTE_PRIVADO'}
    rev=J.Revisor(lambda im,t,s:CEGO if s is J.CEGO else juizo(),modelo='m')
    monkeypatch.setattr(R.Recuperador,'canonica',lambda s,n,c,i:{**c,'decisao':{'estado':ret['v'],'necessidade_id':n['id'],'motivo':'M','grau_evidencia':'direta'}})
    x=R.Recuperador(rep,tmp_path,local=local,revisor=rev,aquisidor=aq);s=x.rodar(rodadas=2)
    novos=[n for n in rep['triagem'] if n['id'].startswith('e426-')];assert len(novos)==1 and novos[0]['id'] in rep['case']['chapters'][0]['needs'] and rep['case']['editorial_asset_first']['review_units'][novos[0]['id']]=='f1:1'
    assert aq.baixou==1 and [l['unidade'] for l in s['lacunas']]==['f2:1'] and any(e['etapa']=='REPETIDO' for e in x.log)
    ret['v']='INSUFICIENTE';rep=_caso();x=R.Recuperador(rep,tmp_path,local=local,revisor=rev,aquisidor=Aq());x.rodar(rodadas=1);assert not [n for n in rep['triagem'] if n['id'].startswith('e426-')]

def test_movimento_recebe_mudanca_medida_e_video_parado_nao_prova_acao():
    import cv2,numpy as np
    j=lambda v:cv2.imencode('.jpg',np.full((90,90,3),v,np.uint8))[1].tobytes();vistos=[]
    def p(im,t,s):vistos.append(t);return CEGO if s is J.CEGO else juizo(needed_action_visible='yes')
    n={'mostrar':'Mostrar a onda','sujeito':'S','evidencia_visual':'movimento'};r=J.Revisor(p,modelo='m')
    assert r.julgar([j(10),j(60),j(200)],n,'f',{})['classe']=='direta' and '100%' in vistos[1] and 'moving video' in vistos[1]
    assert r.julgar([j(10),j(10),j(10)],n,'f',{})['motivo']=='QUADROS_SEM_MUDANCA'
    assert r.julgar([j(10)],n,'f',{})['classe']=='contexto'

def test_um_comando_so_libera_com_nucleo_provado_e_sessenta_segundos_de_fala():
    from scripts.e426_documentario import estado_final as E
    g={'pronto_para_tts':True};assert E({'speech_words':160,'missing_core_units':[]},g)['estado']=='PRONTO_PARA_VOZ_APROVADA'
    assert E({'speech_words':150,'missing_core_units':[]},g)['estado']=='BLOQUEADO' and E({'speech_words':200,'missing_core_units':['f1:1']},g)['faltas']==['NUCLEO:f1:1'] and E({'speech_words':200},{'motivo':'X'})['faltas']==['X']
def test_acervo_baixado_entra_sem_download_e_sem_decisao_antiga(tmp_path):
    from src.v4.autonomia_e411.aquisicao import Aquisidor
    f=tmp_path/'a.jpg';f.write_bytes(b'x');aq=Aquisidor(tmp_path/'s','Aral Sea');c={'titulo':'Aral Sea port','tipo':'foto','fonte':'commons','pagina':'p','licenca':'CC0','credito':'Ana','aquisicao':{'sha256':'a'*64},'local_source':str(f),'decisao':{'estado':'INSUFICIENTE'},'revisao':{}}
    assert R.semear(aq,[c,c,{**c,'pagina':'q','licenca':'CC BY-NC 4.0'},{**c,'pagina':'z','local_source':'nada'}])==1 and 'decisao' not in aq.ativos[0]['candidato'] and aq.afinidade(aq.ativos[0]['termos'],['Aral Sea port'])==1.

def test_interior_de_navio_nao_vira_leito_seco_terceira_opiniao_cega():
    n={'mostrar':'Mostrar o leito seco','sujeito':'S','evidencia_visual':'estatica'};resp={'v':'no'}
    def p(im,t,s):
        if s is J.CONFERE:assert im and 'FONTE-X' not in t;return {'fills_most_of_the_picture':'ship','requested_thing':'seabed','requested_thing_is_what_the_picture_shows':resp['v']}
        return CEGO if s is J.CEGO else juizo(verdict='only_related_background')
    r=J.Revisor(p,modelo='m');assert r.julgar([b'i'],n,'f',{'titulo':'FONTE-X'})['motivo']=='IMAGEM_SOZINHA_NAO_MOSTRA_O_PEDIDO' and r.julgar([b'i'],n,'f',{'titulo':'FONTE-X'})['classe']=='contexto' and r.chamadas==3
    resp['v']='yes';assert J.Revisor(p,modelo='m').julgar([b'i'],n,'f',{})['classe']=='direta'

def test_replanejamento_preserva_checkpoint_sem_reabilitar_prova():
    _,x=_rel('0'*64)
    r,_=_rel(x['sha256'])
    original=json.dumps(r,sort_keys=True)
    for _ in range(2):
        local=V.para_planejamento(r)
        assert local['cobertura'][0]['estado']=='LACUNA_PENDENTE'
        assert 'selecionado' not in local['cobertura'][0]
        assert json.dumps(r,sort_keys=True)==original

def test_animacao_externa_so_entra_com_janela_que_demonstra(monkeypatch,tmp_path):
    from scripts import e426_animacao as A,animacoes_externas_e406 as AX,e426_homologar as H
    import cv2,numpy as np
    j=lambda v:cv2.imencode('.jpg',np.full((60,60,3),v,np.uint8))[1].tobytes();monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(AX,'source_info',lambda o:(12.,{}));monkeypatch.setattr(AX,'sha',lambda o:'h');monkeypatch.setattr(H,'quadros_de',lambda o,t,i,s=0:[j(int(i)),j(90),j(200)])
    seq=[{'verdict':'only_related_background'},{'needed_action_visible':'yes'},{'same_thing':'different_thing'}];k=iter(seq)
    r=J.Revisor(lambda im,t,s:CEGO if s is J.CEGO else juizo(**next(k)),modelo='m');n={'id':'n','mostrar':'m','sujeito':'s'}
    w=A.escolher_janela('o',n,{'text':'f'},r,{'titulo':'t'});assert w['selected']['start']==3. and len(w['reviewed_windows'])==3 and w['publish'] is False
    r=J.Revisor(lambda im,t,s:CEGO if s is J.CEGO else juizo(same_thing='different_thing'),modelo='m')
    with pytest.raises(ValueError,match='NO-RELEVANT-WINDOW'):A.escolher_janela('o',n,{'text':'f'},r,{})
def test_descricao_cega_e_reusada_entre_frases_mas_o_juizo_e_novo():
    c=[];r=J.Revisor(lambda im,t,s:(c.append(s is J.CEGO),CEGO if s is J.CEGO else juizo())[1],modelo='m');n={'mostrar':'m','evidencia_visual':'estatica'}
    r.julgar([b'i'],n,'a',{});r.julgar([b'i'],n,'b',{});assert c==[True,False,False]

def test_limite_de_taxa_em_um_termo_nao_cancela_a_busca_de_animacoes():
    from scripts.e426_animacao import acervo_do_tema as A
    n={'a':0};esp=[]
    def b(q):
        n['a']+=1
        if q=='x':raise RuntimeError('HTTP 429')
        if q=='y' and n['a']<5:raise RuntimeError('HTTP 429')
        return [{'source_id':q,'pagina':q}]
    p,f=A(['x','y','z','z'],b,dormir=esp.append);assert [c['source_id'] for c in p]==['y','z'] and len(f)==1 and esp==[60,120,60]

def test_quarentena_real_continua_fechada_para_geracao_e_reuso():
    from src.v4.formatos import politica_animacao as PA
    assert PA.native_generation_allowed() is False and PA.quarantined('native_e405_qualquer') and not PA.quarantined('external_e406_abc')

def test_pedido_da_pauta_vem_antes_e_o_modelo_so_nomeia_a_coisa(tmp_path):
    rep=_caso();rep['triagem'][0].update(necessidade='registro',mostrar='Mostrar a represa | Frase factual: x',evidencia_visual='estatica',pesquisa={'consultas_en':['dam a','dam b']})
    x=R.Recuperador(rep,tmp_path,local=lambda *a,**k:{'things':[{'thing_pt':'a represa','kind':'still_photo','queries_en':['q1 q','q2 q']},{'thing_pt':'o rio','kind':'still_photo','queries_en':['r1 r','r2 r']}]},revisor=None,aquisidor=Aq())
    o=x.opcoes({'unidade':'f1:1','fala':'f','movimento':False},[]);assert [y['shot_pt'] for y in o]==['Mostrar a represa','Mostrar o rio'] and o[0]['queries_en']==['dam a','dam b']
    assert [y['shot_pt'] for y in x.opcoes({'unidade':'f1:1','fala':'f','movimento':False},['Mostrar a represa'])]==['Mostrar o rio'] and R.OPCOES['properties']['things']['items']['properties']['thing_pt']['maxLength']==60

def test_partes_paralelas_se_juntam_sem_repetir_original_e_a_central_tem_preferencia():
    def parte(u,sha,i):
        r=_caso();x=R.Recuperador.__new__(R.Recuperador);x.r=r
        n={'id':i,'necessidade':'registro','fatos':[u.split(':')[0]],'sujeito':'S','mostrar':'Mostrar a | Frase factual: '+R.falas(r['case'])[u]+' | Exigir evidência direta.','evidencia_visual':'estatica','papel_visual':'detalhe','exigir_evidencia_direta':True}
        x.anexar(n,u,{'fonte':'commons','source_id':i,'pagina':i,'titulo':i,'aquisicao':{'sha256':sha},'decisao':{'estado':'PERTINENTE_PRIVADO'}});return r
    base=_caso();r,rec=R.juntar(base,[parte('f2:1','a'*64,'e426-x'),parte('f1:1','a'*64,'e426-y'),parte('f2:1','b'*64,'e426-z')])
    assert rec['juntadas']==2 and [x['unidade'] for x in rec['repetidas']]==['f2:1'] and {n['id'] for n in r['triagem']}=={'n1','n2','e426-y','e426-z'} and len(base['triagem'])==2 and not R.lacunas(r)

def test_acervo_do_tema_escolhe_pelo_sentido_e_so_o_que_monetiza(tmp_path):
    f=lambda t,**k:{'t':'File:'+t,'mime':'image/jpeg','w':3000,'h':2000,'lic':'CC0','autor':'Ana','desc':'',**k}
    ac=[f('Pumpspeicherwerk Wendefurth Turbinenhalle.jpg',desc='Maschinenhalle'),f('NC.jpg',lic='CC BY-NC 4.0'),f('pequena.jpg',w=640,h=480),f('tira.jpg',w=9000,h=2000),f('curto.webm',mime='video/webm',s=2)]
    assert [R.utilizavel(x) for x in ac]==[True,False,False,False,False] and not R.utilizavel(ac[0],True)
    rep=_caso();aq=Aq();aq.pool={};som=[];aq.somar=lambda c,q:som.append(c) or aq.pool.__setitem__(c['pagina'],{'c':c})
    x=R.Recuperador(rep,tmp_path,local=lambda im,t,s,max_tokens=0:{'picks':[{'id':0,'shot':0},{'id':9,'shot':0}]} if 'Wendefurth' in t and 'NC.jpg' not in t else {'picks':[]},revisor=None,aquisidor=aq,acervo=ac,resolver=lambda tp,t:[{'pagina':t,'titulo':t,'fonte':'commons','tipo':tp,'licenca':'CC0','credito':'Ana'}])
    k=x.do_acervo({'unidade':'f1:1','fala':'f','movimento':False},[{'shot_pt':'Mostrar a casa de máquinas','kind':'still_photo','queries_en':['powerhouse','turbine hall']}]);assert len(k)==1 and 'Wendefurth' in k[0][0] and som[0]['tipo']=='foto'

def test_quadro_ilegivel_nao_gasta_segunda_pergunta_e_conjunto_cabe_no_contexto():
    c=[];r=J.Revisor(lambda im,t,s:(c.append(1),{**CEGO,'readability':'unclear'})[1],modelo='m');assert r.julgar([b'i'],{'mostrar':'m','evidencia_visual':'estatica'},'f',{})['motivo']=='IMAGEM_ILEGIVEL' and len(c)==1
    import cv2,numpy as np
    from scripts.e426_modelo_local import reduzir
    b=cv2.imencode('.jpg',np.zeros((1920,1080,3),np.uint8))[1].tobytes();assert [cv2.imdecode(np.frombuffer(x,np.uint8),1).shape[:2] for x in reduzir([b,b])]==[(560,315)]*2


# ---- E426 r5: cronologia da mesma origem e revalidação de provas herdadas ----
def test_mesma_origem_nunca_volta_no_tempo():
    """Run 50196261775 (Tonga): mesma sequência de satélite em 1,5 → 25,3 → 13,0 → 32,0 s; o 13,0 sai."""
    from src.v4.formatos.ponte_cobertura_filme import cronologia_mesma_origem
    v=lambda sha,ini:{'kind':'video','candidate':{'aquisicao':{'sha256':sha}},'window':{'source_in_seconds':ini}}
    chosen={'n1_1':v('A',1.5),'n1_2':v('A',25.3),'n5_1':{'kind':'photo'},'n6_1':v('A',13.0),'n6_2':v('A',32.0),'n7_1':v('B',0.0),'n9_2':v('C',65.7),'n11_1':v('C',20.95)}
    ordem=['n1_1','n1_2','n5_1','n6_1','n6_2','n7_1','n9_2','n11_1','n12']
    assert cronologia_mesma_origem(ordem,chosen)==['n6_1','n11_1']
    # origens diferentes, fotos e a mesma janela repetida a partir do mesmo ponto não são regressão
    assert cronologia_mesma_origem(['a','b','c'],{'a':v('X',5),'b':v('Y',0),'c':v('X',5)})==[]


def _relatorio_herdado(tmp_path,grau):
    f=tmp_path/'o.jpg';f.write_bytes(b'x')
    c={'tipo':'foto','titulo':'San Jose Airplane Window','local_source':str(f),'aquisicao':{'sha256':'s'*64},
       'decisao':{'estado':'PERTINENTE_PRIVADO','grau_evidencia':grau},'selecao_janela':{'grau_evidencia':grau}}
    case={'editorial_asset_first':{'review_units':{'n9_2':'f9:2'},'complement_units':{}},'units':{}}
    return {'case':case,'triagem':[{'id':'n9_2','mostrar':'Avião sobre as montanhas do Tibete'}],
            'cobertura':[{'necessidade_id':'n9_2','estado':'CANDIDATO_PRIVADO_REVISADO','selecionado':'x','rodadas':[{'pesquisa':{'candidatos':[c]}}]}]},c


class _Rev:
    def __init__(self,classe):self.classe=classe;self.reusos=0;self.vistos=0
    def julgar(self,im,need,fala,c):
        self.vistos+=1;return {'classe':self.classe,'motivo':'FONTE_DECLARA_OUTRA_COISA' if self.classe=='recusa' else 'OK','modelo':'m','versao':'v','cego':{},'juizo':{}}


def _revalidar(monkeypatch,tmp_path,classe,grau,herdadas=True):
    import scripts.e426_homologar as H
    from src.v4 import recuperador_e426 as R
    monkeypatch.setattr(H,'quadros_de',lambda *a,**k:[b'q'])
    monkeypatch.setattr(R,'falas',lambda case:{'f9:2':'O avião cruza as montanhas.'})
    monkeypatch.setattr(R.VETO,'opcoes',lambda r:None)
    r,c=_relatorio_herdado(tmp_path,grau);rev=_Rev(classe)
    rc=R.Recuperador.__new__(R.Recuperador);rc.r=r;rc.rev=rev;rc.homologado=True;rc.log=[]
    return rc.revalidar(herdadas=herdadas),c,rev


def test_prova_herdada_do_revisor_remoto_cai_quando_o_juiz_local_recusa(monkeypatch,tmp_path):
    caiu,c,_=_revalidar(monkeypatch,tmp_path,'recusa','direta')
    assert caiu==['n9_2'] and c['decisao']['estado']=='INSUFICIENTE' and c['decisao']['motivo']=='E426-REVALIDACAO'
    assert c['juizos_locais'][-1]['revalidacao'] is True


def test_direta_herdada_rebaixada_a_contexto_cai_e_contexto_herdado_fica(monkeypatch,tmp_path):
    assert _revalidar(monkeypatch,tmp_path,'contexto','direta')[0]==['n9_2']
    caiu,c,_=_revalidar(monkeypatch,tmp_path,'contexto','contexto')
    assert caiu==[] and c['decisao']['estado']=='PERTINENTE_PRIVADO'


def test_sem_herdadas_prova_remota_nao_e_julgada_de_novo(monkeypatch,tmp_path):
    caiu,c,rev=_revalidar(monkeypatch,tmp_path,'recusa','direta',herdadas=False)
    assert caiu==[] and rev.vistos==0
