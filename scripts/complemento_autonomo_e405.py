"""Generic run-local clean explanatory assets, never theme templates.

Only explicitly registered explanatory obligations may enter this lane.
A separate accounted pixel reviewer must pass the decoded candidate. The
existing E314, E213, Taiwan and final-film checks still run. The run-local
registry is archived and never committed or used as production approval.
"""
import hashlib,json,math,os,re,subprocess
from pathlib import Path
from src.v4.formatos import asset_first_e405 as AF,diretor_visual_e202 as D,politica_animacao as PA,complemento_integral_e314 as E
from src.v4.formatos.ciclo_e202 import sondar
from src.v4.formatos import cena_declarativa_e202 as CD
from scripts.qa_pixels_finais_e405 import accounted_ask,extract,sha
from scripts.prova_complemento_novo_e405 import compile_proposal

POLICY=PA.ROOT/'motor4/remotion/src/formatos/animation-policy.json'
RULES=('fact','action','labels','composition','quality','conceptual')
ART_REVIEW_VERSION='coringa.native.editorial.v2'
def write(path,x):
    Path(path).write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n',encoding='utf8')

# §737 C1: the request is adapted to what the gap needs; a real action is
# never replaced by an illustration (refused before any model call).
ORIENTACAO_TIPO={
    'mecanismo_conceitual':'Mostre as etapas do mecanismo em ordem, uma ação por beat, elementos ligados pela relação descrita.',
    'relacao_causal':'Mostre causa e efeito: primeiro o agente que causa, depois a consequência, na mesma cena.',
    'comparacao':'Compare lado a lado os casos citados, com os mesmos elementos e rótulos curtos; a diferença deve ser visível, sem valores inventados.',
    'dado_quantitativo':'Use somente números, unidades e escopo presentes na frase; se faltar número na frase, devolva scene null.',
    'contexto':'Mostre a relação conceitual mínima que a frase afirma, sem acrescentar contexto não citado.',
    # E406: a real behaviour explained (never imitated) next to real footage.
    'mecanismo_comportamento':'Explique o processo da frase como esquema conceitual simplificado (silhuetas ou ícones reconhecíveis, sem realismo, sem aparência de filmagem), uma etapa por beat, na ordem descrita. Declare o agente físico como protagonista ativo e use um ícone existente ou SVG reconhecível, sem alternativa de primitiva para o protagonista. Não invente quantidades, profundidades, velocidades, escala ou anatomia; use rótulos curtos com os termos da frase.',
}
def _tipo(n,unit):
    return n.get('tipo_lacuna') if n.get('reconstrucao_explicativa') else AF.tipo_lacuna(n,unit['text'])
FALHA_CATEGORIAS=(('E405-NATIVE-DECLINED','RECUSA_DO_MODELO'),('E405-NATIVE-PROPOSAL','FORMATO_DA_PROPOSTA'),('E405-NATIVE-SCENE','ESTRUTURA_DA_CENA'),
    ('E405-NATIVE-FACTS','VINCULO_FACTUAL'),('E407-NATIVE-UNRECOGNIZABLE','REPRESENTACAO_FISICA_INSUFICIENTE'),('GEOMETRIA','GEOMETRIA_DO_COMPILADOR'),('E405-NATIVE-FORMAT','FORMATO_TECNICO'),
    ('E405-NATIVE-LANES','FAIXAS_RESERVADAS'),('E405-NATIVE-EMPTY-OR-STATIC','PALCO_VAZIO_OU_ESTATICO'),('E405-NATIVE-QUASE-ESTATICA','MOVIMENTO_INSUFICIENTE'),('PIXELS','REVISAO_DE_PIXELS'),
    ('E405-NATIVE-REVIEW-FORMAT','FORMATO_DA_REVISAO'),('PROPOSTA_REPETIDA','PROPOSTA_REPETIDA'),('CalledProcessError','RENDER'),('TimeoutExpired','RENDER'))
def indisponibilidade_provedor(texto):
    t=str(texto or '').lower()
    return any(x in t for x in ('429','resource_exhausted','quota','cota','faturamento','e405-pixel-resource','orcamento-reserva-nao-liquidada','503 unavailable','503 service unavailable','high demand','provider unavailable'))

def categoria_falha(texto):
    t=str(texto or '')
    if indisponibilidade_provedor(t):return 'RECURSO_PROVEDOR'
    return next((c for k,c in FALHA_CATEGORIAS if k in t),'OUTRA')

def _canonica(x):
    return json.dumps(x,sort_keys=True,ensure_ascii=False)

def obligations(report,packets):
    if report.get('publish') is not False:raise ValueError('E405-NATIVE-PRIVATE')
    case=report['case'];policy=case.get('editorial_asset_first') or {};u=AF.units(case) if policy else {}
    rows={x['necessidade_id']:x for x in report['cobertura']}
    core=set(policy.get('core_units',[]))
    out=[]
    for n in report['triagem']:
        k=policy.get('complement_units',{}).get(n['id'])
        if n['id'] in packets or n['necessidade']!='lacuna_explicativa' or rows[n['id']]['estado']!='LACUNA_PENDENTE' or rows[n['id']].get('bloqueio_factual') or k not in u:continue
        if n['fatos']!=[u[k]['fact']] or not n.get('lacuna'):raise ValueError('E405-NATIVE-SCOPE')
        if AF.tipo_lacuna(n,u[k]['text'])=='acao_real_indispensavel':continue
        # E409: an anaphoric fact ("o chão está acima DISSO") is only
        # demonstrable with its verified antecedent sentences (run 48637421190:
        # n6_3 declined because the 3,000 m of f5:1 was not in its request).
        dep=AF.dependencias(case,u)
        cadeia=[];k0=k
        while dep.get(k0) and len(cadeia)<3:
            k0=dep[k0][0];cadeia.insert(0,{'unidade':k0,'frase':u[k0]['text'],'fonte':u[k0]['source']})
        out.append((n,{**u[k],'antecedentes':cadeia} if cadeia else u[k],k in core))
    return sorted(out,key=lambda x:not x[2])

def catalogo_disponivel(n,unit):
    """Supply real shape identifiers rather than asking the model to guess
    what the renderer supports. A match is a lead, not factual approval.
    """
    from src.v4.formatos import formas_e202 as F
    try:keys=sorted(F._icones())
    except (FileNotFoundError,OSError,ValueError):return 'Catálogo local indisponível; não invente um nome de ícone.'
    import re
    queries=(n.get('pesquisa') or {}).get('consultas_en',[])
    words=set(re.findall(r'[a-z0-9]+',' '.join(str(x) for x in [n.get('sujeito'),n.get('mostrar'),unit['text'],*queries]).casefold()))
    words-=set('a an the of in for to and with from de da do em e um uma para video animation image footage'.split())
    ranked=sorted(keys,key=lambda k:(-len(words&set(k.split('-'))),len(k),k))
    matches=[k for k in ranked if words&set(k.split('-'))][:60]
    # For unmatched Portuguese terms the complete catalogue is still
    # available: supply its actual keys once rather than guessing.
    if not matches:matches=keys
    return 'Identificadores reais disponíveis (candidatos; escolha apenas se fiel ao fato): '+', '.join(matches)


def request(n,unit):
    return """Diretor visual: crie uma única cena declarativa conceitual, não uma reconstrução de uma instalação ou local.
Use só a frase e fonte verificadas abaixo. Se o fato não pode ser demonstrado sem inventar, devolva {"scene":null,"reason":"..."}.
Um esquema conceitual NÃO exige dados numéricos, geometria real ou planta da instalação. Use o catálogo de ícones e contornos já suportado pelo E202 para representar objetos reconhecíveis, quando forem fiéis à fonte. Use uma primitiva genérica para uma relação abstrata, recipiente ou fluxo quando ela realmente explica o fato, nunca como substituto automático de um organismo ou máquina reconhecível. Se não houver forma fiel ou se o mecanismo não puder ser demonstrado visualmente, devolva scene null; não transforme o fato num conjunto de caixas rotuladas.
Represente TODAS as entidades nomeadas na frase como atores distintos, com rótulos exatamente da frase, e oriente cada fluxo de acordo com a frase (de onde para onde, e qual agente o causa); não troque nem duplique entidades.
A cena precisa mostrar a relação e a ação real do modelo, com elementos reconhecíveis, legíveis, ocupando a área útil. Escolha o ator principal e uma composição que mostre o processo com clareza mesmo sem ler os rótulos; use movimento para explicar, não para cumprir um medidor. Somente trajetórias territoriais que afirmam localização ou percurso geográfico real precisam de referência geográfica fundamentada; recuse o mapa genérico se essa referência não estiver disponível, para que o diretor considere a rota ATLAS existente. Em comportamento animal ou mecanismo conceitual sem afirmação geográfica, não exija coordenadas: a relação local pode ser demonstrada por esquema reconhecível, sem inventar posições geográficas.
Não faça slide, setas isoladas, ícones decorativos, nem invente valores, geometria industrial, anatomia, escala ou dados.
Crie 1 ou 2 beats; cada beat contém uma ação. Defina uma hierarquia visual: ator principal grande, relações próximas e legíveis, detalhes subordinados e continuidade espacial entre beats. Não organize os atores como cartões isolados. Use rótulos em português, curtos, apenas quando ajudam a identificar o referente, com contraste, sem títulos ou legendas editoriais no desenho.
MOVIMENTO: o filme reprova qualquer trecho de 4,5 s em que o palco fique quase parado. Partículas pequenas passando entre atores parados NÃO bastam. O ator que realiza a ação da frase deve agir de forma visível enquanto o processo acontece (por exemplo "mover" o próprio ator pela cena, "afastar", "transformar" ou "revelar_interior"), junto com o fluxo, quando isso for fiel à frase. Use 2 beats com ações que durem do início ao fim de cada beat (inicio perto de 0, fim perto de 1).
Use o vocabulário E202 e estrutura da cena do contrato. A fonte deve sustentar a demonstração.
LIMITES DO COMPILADOR (uma cena fora deles é recusada antes do render): papel de cada ator só entre """+', '.join(CD.PAPEIS)+"""; verbos só entre """+', '.join(CD.VERBOS)+"""; relações só entre """+', '.join(CD.RELACOES)+"""; rótulo de ator com 1 a 26 caracteres; "girar" exige "alvo" (ator declarado) e "graus" relativos entre -180 e 180; "fala" de cada beat com 3 a 34 palavras; "inicio" e "fim" de cada ação entre 0 e 1; toda ação referencia apenas atores declarados; em cada beat pelo menos o ator em foco permanece visível dentro do palco (não faça todos saírem ou sumirem).
TIPO DE LACUNA: """+_tipo(n,unit)+'. '+ORIENTACAO_TIPO.get(_tipo(n,unit),'')+"""
Retorne exclusivamente um objeto JSON com as chaves scene e reason. reason deve justificar em pelo menos 30 caracteres a relação conceitual. scene tem a estrutura abaixo, não um episódio ou lista de cenas. Use exatamente o id da necessidade e os ids dos fatos fornecidos.
{"scene":{"id":"ID DA NECESSIDADE","verbo":"DEMONSTRAR","acontecimento":"ação a mostrar","modalidade":"cena_declarativa","justificativa_modalidade":"limite do esquema","atores":[{"id":"a","rotulo":"rótulo curto","papel":"origem","forma":{"tipo":"primitiva","nome":"recipiente","cor":"#3985AF"},"fatos":["ID DO FATO"]}],"relacoes":[],"beats":[{"fala":"frase baseada no fato","etapa":"etapa","fatos":["ID DO FATO"],"acoes":[{"verbo":"fluxo","de":"a","para":"b","item":{"rotulo":"Água","cor":"#55BAEA"},"quantidade":6,"inicio":0.1,"fim":0.9}],"camera":{"foco":"b","enquadramento":"geral","motivo":"mostrar a relação"}}]},"reason":"justificativa concreta"}
O exemplo de campos não é uma cena pronta: declare todos os atores usados e ajuste forma, ações e relações ao fato.
""" + D.VOCABULARIO + '\n'+catalogo_disponivel(n,unit)+'\nUm desenho SVG próprio simples (svg_ia) é permitido quando baseado na forma visual reconhecível do referente, sem copiar referência protegida, inventar anatomia ou escala; não recuse por ausência de ícone se essa representação conceitual for fiel.\nNECESSIDADE: '+json.dumps({'id':n['id'],'mostrar':n['mostrar'],'fatos':n['fatos'],'fact':unit['text'],'source':unit['source']},ensure_ascii=False)+(
        '\nANTECEDENTES VERIFICADOS (frases narradas imediatamente antes, já curadas com fonte; use-os só para resolver referências como "disso"/"lá" e os valores que elas citam, sem acrescentar outros): '
        +json.dumps(unit['antecedentes'],ensure_ascii=False) if unit.get('antecedentes') else '')

def require_recognizable_action(n,scene):
    """Physical behavior is not a flowchart. The actor performing the action
    must resolve to a recognizable shape, not a primitive or a missing-icon
    fallback. Abstract scientific relations keep the normal compiler route.
    This is a necessary pre-render condition, not factual or aesthetic approval.
    """
    if n.get('reconstrucao_explicativa') is not True:
        return
    from src.v4.formatos import formas_e202 as F
    actors={a.get('id'):a for a in (scene.get('atores') or []) if isinstance(a,dict)}
    active=set()
    for beat in scene.get('beats') or []:
        for act in beat.get('acoes') or []:
            if act.get('verbo') in ('aparecer','destacar'):
                continue
            active.update(v for k in ('alvo','de','para','a','b','filtro','interior') if isinstance((v:=act.get(k)),str))
    # A recognisable decoration does not qualify. Require every active
    # protagonist to resolve faithfully and at least one such protagonist.
    principal=[a for i,a in actors.items() if i in active and a.get('papel')=='protagonista']
    if not principal:
        raise ValueError('E407-NATIVE-UNRECOGNIZABLE: declare o agente físico como protagonista ativo, não apenas partículas ou recipientes')
    for actor in principal:
        shape=actor.get('forma') or {}
        if shape.get('tipo') not in ('icone','svg_ia'):
            raise ValueError('E407-NATIVE-UNRECOGNIZABLE: protagonista físico não pode ser círculo, caixa ou grade genérica')
        resolved,reason=F.resolver(shape)
        if not resolved or reason!='ok':
            raise ValueError('E407-NATIVE-UNRECOGNIZABLE: forma reconhecível ausente; não substituir ícone por primitiva')


def proposal(n,unit,answer):
    # Normalize the one-scene E202 envelope accepted by the existing compiler.
    # Never discard a second scene, assign missing facts, or invent a reason.
    if isinstance(answer,list) and len(answer)==1 and isinstance(answer[0],dict):answer=answer[0]
    if isinstance(answer,dict) and isinstance(answer.get('cenas'),list) and len(answer['cenas'])==1 and isinstance(answer['cenas'][0],dict):
        scene=answer['cenas'][0];answer={'scene':scene,'reason':scene.get('justificativa_modalidade')}
    if isinstance(answer,dict) and answer.get('modalidade')=='cena_declarativa':
        answer={'scene':answer,'reason':answer.get('justificativa_modalidade')}
    if not isinstance(answer,dict) or set(answer)!={'scene','reason'}:raise ValueError('E405-NATIVE-PROPOSAL-ENVELOPE '+str(list(answer)[:12] if isinstance(answer,dict) else type(answer).__name__))
    if answer['scene'] is None:raise ValueError('E405-NATIVE-DECLINED '+str(answer['reason'])[:200])
    if not isinstance(answer['scene'],dict) or not isinstance(answer['reason'],str) or len(answer['reason'].strip())<30:raise ValueError('E405-NATIVE-PROPOSAL-CONTENT')
    scene=answer['scene'];beats=scene.get('beats')
    # E406: the model often names an actor's role by its function ("filtro",
    # "agente"); map only those synonyms onto the compiler's role vocabulary.
    for a in scene.get('atores') or []:
        if isinstance(a,dict) and a.get('papel') in PAPEIS_SINONIMOS:a['papel']=PAPEIS_SINONIMOS[a['papel']]
    if scene.get('id')!=n['id'] or scene.get('modalidade')!='cena_declarativa' or not isinstance(beats,list) or not 1<=len(beats)<=2:raise ValueError('E405-NATIVE-SCENE')
    if any(not isinstance(x,dict) or not x.get('acoes') or x.get('fatos')!=n['fatos'] for x in beats):raise ValueError('E405-NATIVE-FACTS')
    require_recognizable_action(n,scene)
    # Plan for natural narration; exact durations remain under the E254 gate.
    frames=min(240,max(90,round(len(unit['text'].split())/2.55*30)))
    duration=[(frames//len(beats)+(i<frames%len(beats)))/30 for i in range(len(beats))]
    return {'case_id':None,'need_id':n['id'],'acao':n['mostrar'],'fatos':n['fatos'],'fonte':unit['source'],'scope':answer['reason'],'origin':'PROPOSTA_ASSISTIDA_NAO_REVISADA','publish':False,'durations':duration,'scene':scene},frames

PAPEIS_SINONIMOS={'filtro':'meio','agente':'protagonista','processo':'meio','fonte':'origem','alvo':'destino','resultado':'produto','receptor':'destino','emissor':'origem'}

CONCEITUAL_PADRAO='Verifique se o fato é uma relação conceitual que filmagem externa não demonstra diretamente, não um comportamento animal ou evento real que faltou encontrar.'
# E406: a real behaviour may be EXPLAINED by a schematic, never imitated.
CONCEITUAL_RECONSTRUCAO=('Este candidato explica um comportamento real que aparecerá em filmagem real ao lado. "conceptual" só é PASS se o desenho for '
    'claramente um esquema (formas simplificadas, sem aparência fotográfica, rótulo ESQUEMA CONCEITUAL visível) que não pode ser confundido com registro real, '
    'e se mostrar somente o processo afirmado na frase, sem números, escala, anatomia ou etapas não citadas.')

def review_pixels(n,unit,video,frames,ask):
    times=[(frames-1)/30*f for f in (.03,.16,.30,.46,.62,.78,.96)]
    images=[extract(video,t) for t in times]
    prompt="""Você é um fiscal independente do candidato visual. Veja os sete quadros reais em ordem.
REPROVE se o desenho for rudimentar, tiver aparência de slide, áreas vazias evitáveis, texto pequeno/cortado, sobreposição, elementos fora do palco, ou se a ação/mecanismo não for claro. Não aceite só porque há movimento.
O objeto ou agente deve ser reconhecível; demonstre causa, ação e efeito, não apenas caixas, círculos ou partículas com rótulos. Um esquema simples é válido quando a relação fica clara nos pixels. Percursos geográficos exigem referência espacial fundamentada. Observe se os elementos relevantes ocupam a área útil do palco, não apenas a existência de movimento; não exija preenchimento decorativo.\nExija fidelidade à frase fornecida; não invente escalas, fluxos, geometria, valores, contexto ou funcionamento específico. Exija rótulo de esquema conceitual, sem marca/título/legenda editorial incorporados. Não trate como filmagem.
"""+(CONCEITUAL_RECONSTRUCAO if n.get('reconstrucao_explicativa') else CONCEITUAL_PADRAO)+"""
JSON exato {"fact":"PASS|FAIL","action":"PASS|FAIL","labels":"PASS|FAIL","composition":"PASS|FAIL","quality":"PASS|FAIL","conceptual":"PASS|FAIL","observation":"descrição concreta da ação, elementos e falhas observadas"}.
""" + json.dumps({'need':n['mostrar'],'fact':unit['text'],'source':unit['source']},ensure_ascii=False)
    a=ask(prompt,images)
    if not isinstance(a,dict) or set(a)!=set(RULES)|{'observation'} or any(a[k] not in ('PASS','FAIL') for k in RULES) or not isinstance(a['observation'],str) or len(a['observation'].strip())<40:raise ValueError('E405-NATIVE-REVIEW-FORMAT')
    return {'publish':False,'review_version':ART_REVIEW_VERSION,'sha256':sha(video),'need_id':n['id'],'fact':unit['text'],'source':unit['source'],'samples':[{'time':t,'sha256':hashlib.sha256(im).hexdigest()} for t,im in zip(times,images)],'rules':{k:a[k] for k in RULES},'observation':a['observation'],'status':'PASS' if all(a[k]=='PASS' for k in RULES) else 'FAIL'}

def review_pixels_retry(n,unit,video,frames,ask):
    # A malformed response is not a failed visual design. Re-read the SAME
    # clip once; never regenerate it merely to repair the response envelope.
    try:return review_pixels(n,unit,video,frames,ask)
    except ValueError as exc:
        if str(exc)!='E405-NATIVE-REVIEW-FORMAT':raise
        return review_pixels(n,unit,video,frames,ask)

def technical(video,frames):
    import numpy as np
    q=sondar(video)
    if (q['largura'],q['altura'],q['quadros'],q['fps'],q['audio'])!=(1080,1920,frames,'30/1',False):raise ValueError('E405-NATIVE-FORMAT')
    # Decode every frame at reduced size. Reserved lanes must be black and
    # the central stage must contain substantial changing content.
    raw=subprocess.check_output(['ffmpeg','-v','error','-xerror','-i',str(video),'-vf','scale=270:480,format=rgb24','-f','rawvideo','-'],timeout=90)
    a=np.frombuffer(raw,np.uint8).reshape(-1,480,270,3)
    if len(a)!=frames or max(int(a[:,:110].max()),int(a[:,340:].max()))>12:raise ValueError('E405-NATIVE-LANES')
    stage=a[:,114:336].astype(np.int16)
    if min(float((x.max(axis=2)>38).mean()) for x in stage)<.035 or float((np.abs(stage[1:]-stage[:-1]).max(axis=3)>15).any(axis=0).mean())<.01:raise ValueError('E405-NATIVE-EMPTY-OR-STATIC')
    # E406 (run 48233826574): the SAME pixel-motion gate the final film applies
    # (fiscal_progressao), on the stage only. A native that would be refused at
    # render is refused here, before any voice, and corrected by the retry.
    from src.v4.formatos import fiscal_progressao as FP
    g=FP.diagnosticar_nativo(video,frames/30)
    q['movimento_palco']={k:g.get(k) for k in ('status','longest_gap_s','medida')}
    if g.get('status')=='REVISAR_CENA_QUASE_ESTATICA':
        raise ValueError(f"E405-NATIVE-QUASE-ESTATICA maior trecho quase parado {g['longest_gap_s']:.1f}s (limite 4,5 s): a área em movimento do palco é pequena demais")
    return q

def render(props,frames,unit,dest):
    graph=props['shots'][0]['scene_graph'];pj=dest/'clean-props.json';video=dest/'portrait.mp4'
    write(pj,{'graph':graph,'frames':frames,'source':unit['source']})
    subprocess.run(['npx','--no-install','remotion','render','remotion/src/e405-clean-graph-index.tsx','CleanSceneGraphE405',str(video.resolve()),'--props='+str(pj.resolve()),'--codec=h264','--crf=20','--concurrency=1','--public-dir=remotion/public','--log=error'],cwd='motor4',check=True,timeout=360)
    return video

def register(n,unit,video,frames,review,q,run):
    if review.get('status')!='PASS' or review.get('publish') is not False or review.get('sha256')!=sha(video) or review.get('need_id')!=n['id'] or review.get('fact')!=unit['text'] or review.get('source')!=unit['source'] or set(review.get('rules',{}))!=set(RULES) or any(v!='PASS' for v in review['rules'].values()) or q.get('sha256')!=review['sha256']:raise ValueError('E405-NATIVE-NOT-VERIFIED')
    digest=review['sha256'];key='native_e405_'+digest[:24]
    entry={'status':'CANDIDATO','reference_sha256':digest,'reference_run':int(run),'frames':frames,'fps':30,'dimensions':[1080,1920],'clean_layout':'E402_EXPANDED_TAIWAN_PRIVATE','source':unit['source'],'credit':'Esquema conceitual próprio · '+unit['source'],'allowed_actions':[n['mostrar']],'routing_actions':[n['mostrar']]}
    packet={'publicar':False,'direitos_aprovados':False,'origem':'INSPECAO_ASSISTIDA_PRIVADA','necessidade_id':n['id'],'fatos':n['fatos'],'acao':n['mostrar'],'lacuna':n['lacuna'],'midia_adequada':False,'revisao_id':hashlib.sha256(json.dumps(review,sort_keys=True,ensure_ascii=False).encode()).hexdigest(),'justificativa':review['observation'],'motivo_lacuna':'IMPOSSIVEL_FILMAR','renderer':key,'sha256':digest,'referencia':unit['source'],'local_source':str(video)}
    if review.get('review_version')==ART_REVIEW_VERSION:
        packet['art_review']=review
    return key,entry,packet

def art_review_current(packet,n,unit,video):
    """Bind a review to exact rendered bytes, need, factual text and version.
    A prior technical PASS cannot implicitly certify the new editorial rules.
    """
    r=packet.get('art_review')
    return (isinstance(r,dict) and r.get('review_version')==ART_REVIEW_VERSION
        and r.get('publish') is False and r.get('status')=='PASS'
        and r.get('need_id')==n['id'] and r.get('fact')==unit['text']
        and r.get('source')==unit['source'] and r.get('sha256')==packet.get('sha256')==sha(video)
        and set(r.get('rules') or {})==set(RULES) and all(v=='PASS' for v in r['rules'].values())
        and isinstance(r.get('observation'),str) and len(r['observation'].strip())>=40
        and hashlib.sha256(json.dumps(r,sort_keys=True,ensure_ascii=False).encode()).hexdigest()==packet.get('revisao_id'))

def revalidar_arte_reutilizada(report,packets,root,*,ask=accounted_ask):
    """Before generating or narrating, re-review old native clips under the
    current artistic contract. Reuse accepted bytes; preserve rejected bytes
    and diagnostics separately. No calls for a current exact review.
    Provider failure propagates: never interpret unavailable review as FAIL
    and spend another generation. External registered candidates keep their
    independent E314 contract (not native proof).
    """
    import shutil
    units={n['id']:(n,u) for n,u,_ in obligations(report,{})}
    rows={r['necessidade_id']:r for r in report['cobertura']}
    kept=dict(packets);audit=[]
    baseline_path=os.getenv('CORINGA_ART_REPLAY_BASELINE')
    baseline={}
    if baseline_path:
        raw=json.loads(Path(baseline_path).read_text())
        if raw.get('private_review_only') is not True:raise ValueError('E406-ART-BASELINE-PRIVADA')
        baseline={s['animation_proof']['sha256']:s['id'] for s in raw['shots'] if s.get('type')=='animation_clip' and (s.get('animation_proof') or {}).get('sha256')}
    for i,p in packets.items():
        if PA.quarantined(p.get('renderer'),p.get('sha256')):
            kept.pop(i,None);audit.append({'id':i,'status':'E422-QUARENTENA-ARTISTICA','sha256':p.get('sha256')});continue
        # E409: deterministic data scenes also need the current pixel art review.
        if not str(p.get('renderer','')).startswith(('native_e405_','external_e406_','dados_e409_')):continue
        if i not in units:
            kept.pop(i);audit.append({'id':i,'status':'REUSO_FORA_DO_ESCOPO_ATUAL'});continue
        n,unit=units[i]
        video=E.source_path(p['local_source'])
        E.entrega(n,rows[i],p,canonical=True)
        if p['sha256'] in baseline and str(p['renderer']).startswith('native_e405_'):
            # The owner rejected the prior film's abstract native graphics.
            # Keep its exact bytes for comparison, but require a genuinely
            # new directed proposal instead of another approval of that clip.
            dest=Path(root)/'complementos-autonomos'/i
            archive=dest/'art-review-history'/p['sha256'];archive.mkdir(parents=True,exist_ok=True)
            archived=archive/'portrait.mp4'
            if not archived.is_file():shutil.copyfile(video,archived)
            if sha(archived)!=p['sha256']:raise ValueError('E406-ART-HISTORICO-BYTES')
            write(archive/'prior-packet.json',p)
            write(dest/'feedback-art-replay.json',{'publish':False,'id':i,'prior_sha256':p['sha256'],'baseline_shot':baseline[p['sha256']],'feedback':'Filme anterior reprovado artisticamente: não reutilizar representação abstrata com círculos/caixas/partículas rotuladas. Criar uma representação reconhecível, ação visual inequívoca, protagonista grande, relação espacial contínua e sem áreas vazias evitáveis. Não inventar fatos, anatomia, escala ou geografia.'})
            kept.pop(i);audit.append({'id':i,'status':'REFAZER_NATIVO_DO_FILME_REPROVADO','sha256':p['sha256']});continue
        if art_review_current(p,n,unit,video):
            audit.append({'id':i,'status':'REUSO_ARTISTICO_ATUAL','sha256':p['sha256']});continue
        entry=PA.POLICY['external_candidates'][p['renderer']]
        if entry.get('vector_receipt') is not None:
            from scripts.e432_animar import revalidate_vector
            q=revalidate_vector(video,entry)
        else:q=technical(video,entry['frames'])
        if str(p['renderer']).startswith('external_e406_'):
            from scripts.animacoes_externas_e406 import inspect
            review=inspect(n,unit,{'pagina':entry['external_origin']['page']},video,entry['frames'],ask)
        else:review=review_pixels(n,unit,video,entry['frames'],ask)
        dest=Path(root)/'complementos-autonomos'/i
        archive=dest/'art-review-history'/p['sha256']
        archive.mkdir(parents=True,exist_ok=True)
        archived=archive/'portrait.mp4'
        if not archived.is_file():shutil.copyfile(video,archived)
        if sha(archived)!=p['sha256']:raise ValueError('E406-ART-HISTORICO-BYTES')
        write(archive/'prior-packet.json',p)
        write(archive/'review.json',review)
        if review.get('status')!='PASS':
            kept.pop(i)
            audit.append({'id':i,'status':'REUSO_REPROVADO_ARTISTICAMENTE','sha256':p['sha256'],'rules':review['rules']})
            continue
        updated={**p,'art_review':review,'justificativa':review['observation'],
                 'revisao_id':hashlib.sha256(json.dumps(review,sort_keys=True,ensure_ascii=False).encode()).hexdigest()}
        if not art_review_current(updated,n,unit,video):raise ValueError('E406-ART-REVISAO-VINCULO')
        E.entrega(n,rows[i],updated,canonical=True)
        kept[i]=updated
        write(dest/'proof.json',{'publish':False,'coverage_credit':'CANONICAL_BRIDGE_REQUIRED',
            'entry':entry,'packet':updated,'technical':q,'visual_review':review})
        audit.append({'id':i,'status':'REUSO_REVISADO_SEM_RENDER','sha256':p['sha256']})
    return kept,audit

BLOQUEIOS_REUTILIZAVEIS=('REVISAO_DE_PIXELS','RECUSA_DO_MODELO','FORMATO_DA_REVISAO','PROPOSTA_REPETIDA','GEOMETRIA_DO_COMPILADOR','MOVIMENTO_INSUFICIENTE','REPRESENTACAO_FISICA_INSUFICIENTE','PALCO_VAZIO_OU_ESTATICO')

def versao_nativa():
    """Fingerprint of the native compiler, review and request code: a change
    in any of them invalidates every cached blocked decision."""
    import hashlib
    h=hashlib.sha256()
    base=Path(__file__).resolve().parents[1]
    for rel in ('scripts/complemento_autonomo_e405.py','src/v4/formatos/cena_declarativa_e202.py','src/v4/formatos/formas_e202.py','src/v4/formatos/complemento_integral_e314.py','motor4/remotion/src/formatos/SceneGraphCoreE201.ts'):
        f=base/rel
        h.update(rel.encode()+(f.read_bytes() if f.is_file() else b''))
    return h.hexdigest()[:16]

def produce(report,packets,root,*,ask=accounted_ask,renderer=render):
    if not PA.native_generation_allowed():
        return {},[{'status':'E424_NATIVE_QUARANTINE_NO_GENERATION','publish':False}]
    # Strictly private, canonical workflow, no publication or paid services.
    if os.getenv('CORINGA_E405_CANONICAL')!='1' or os.getenv('CORINGA_SEM_COTA_DOCUMENTAL')!='1' or os.getenv('CAIXA_TETO_USD')!='0':raise ValueError('E405-NATIVE-AUTHORIZATION')
    run=os.environ['GITHUB_RUN_ID'];case=report['case'];base=json.loads(POLICY.read_text());entries={};results={};audit=[]
    provider_stop=None
    for n,unit,central in obligations(report,packets):
        dest=root/'complementos-autonomos'/n['id'];dest.mkdir(parents=True,exist_ok=True)
        if provider_stop:
            audit.append({'id':n['id'],'status':'DEFERRED','categoria':'RECURSO_PROVEDOR','reason':provider_stop,'attempt':0})
            continue
        failure=None;answer=None;previous_scene=None
        # E407: the same obligation, fact and native engine already failed for a
        # reason the same inputs cannot repair (pixel review, refusal,
        # geometry): reuse that decision instead of ~7 min of proposals,
        # renders and reviews. Provider/resource failures are always retried.
        prev_block=dest/'bloqueio-anterior.json'
        if prev_block.is_file() and not (dest/'feedback-art-replay.json').is_file():
            try:pb=json.loads(prev_block.read_text())
            except ValueError:pb={}
            if (pb.get('publish') is False and pb.get('need')==n['id'] and pb.get('fact')==unit['text'] and pb.get('versao_nativa')==versao_nativa()
                and pb.get('categoria') in BLOQUEIOS_REUTILIZAVEIS):
                audit.append({'id':n['id'],'status':'BLOCKED','attempt':0,'reason':'BLOQUEIO_REUTILIZADO: '+str(pb.get('reason'))[:300],'categoria':pb['categoria'],'tipo_lacuna':_tipo(n,unit),'reutilizado':True})
                write(dest/'blocked.json',{**pb,'reutilizado_de_execucao_anterior':True})
                continue
        feedback=dest/'feedback-art-replay.json'
        archived=dest/'proposta-reaproveitada.json'
        prior_art=json.loads(feedback.read_text()) if feedback.is_file() and os.getenv('CORINGA_ART_REPLAY_BASELINE') else None
        if prior_art:
            if prior_art.get('publish') is not False or prior_art.get('id')!=n['id']:raise ValueError('E406-ART-FEEDBACK-ESCOPO')
            if archived.is_file():
                prev=json.loads(archived.read_text())
                if prev.get('need')==n['id'] and prev.get('fact')==unit['text'] and prev.get('publish') is False:
                    answer=prev.get('response')
                    if isinstance(answer,dict) and isinstance(answer.get('scene'),dict):previous_scene=_canonica(answer['scene'])
        # three directed model attempts (each corrected by the concrete failure
        # of the previous one); an archived proposal for the same obligation
        # costs no model call and does not consume one of them
        for attempt in ((1,2,3,4) if (dest/'proposta-reaproveitada.json').is_file() and not prior_art else (1,2,3)):
            try:
                prompt=request(n,unit)
                if prior_art:
                    prompt+='\nREVISÃO ARTÍSTICA DO FILME ANTERIOR (humana): '+prior_art['feedback']
                    if attempt==1 and answer:prompt+='\nNão repita a proposta anterior: '+json.dumps(answer,ensure_ascii=False)[:12000]
                anterior=dest/'proposta-reaproveitada.json'
                if attempt==1 and not failure and anterior.is_file() and not prior_art:
                    prev=json.loads(anterior.read_text())
                    if prev.get('need')==n['id'] and prev.get('fact')==unit['text'] and prev.get('publish') is False:
                        answer=prev['response'];write(dest/'proposta-resposta-1.json',{'publish':False,'need':n['id'],'response':answer,'reaproveitada':True})
                        p,frames=proposal(n,unit,answer);p['case_id']=case['id']
                        previous_scene=_canonica(p['scene'])
                        props,alerts=compile_proposal(case,n,p)
                        if alerts:raise ValueError('GEOMETRIA '+json.dumps(alerts,ensure_ascii=False)[:1000])
                        video=renderer(props,frames,unit,dest);q=technical(video,frames)
                        review=review_pixels_retry(n,unit,video,frames,ask);write(dest/'pixel-review.json',review)
                        if review['status']!='PASS':raise ValueError('PIXELS regras_reprovadas='+','.join(k for k,v in review['rules'].items() if v!='PASS')+' '+review['observation'][:1000])
                        key,entry,packet=register(n,unit,video,frames,review,q,run)
                        PA.POLICY['external_candidates'][key]=entry
                        row=next(r for r in report['cobertura'] if r['necessidade_id']==n['id'])
                        try:E.entrega(n,row,packet,canonical=True)
                        except Exception:
                            PA.POLICY['external_candidates'].pop(key,None);raise
                        entries[key]=entry;results[n['id']]=packet
                        write(dest/'proof.json',{'publish':False,'coverage_credit':'CANONICAL_BRIDGE_REQUIRED','entry':entry,'packet':packet,'technical':q,'visual_review':review})
                        audit.append({'id':n['id'],'status':'CANDIDATO_PRIVADO_VERIFICADO','attempt':attempt,'sha256':entry['reference_sha256'],'proposta_reaproveitada':True})
                        break
                if failure:
                    prompt+='\nCorrija a falha concreta da tentativa anterior ('+categoria_falha(failure)+'), sem alterar o fato. Uma proposta igual à anterior será recusada sem revisão: '+failure[:1500]+'\nProposta anterior: '+json.dumps(answer,ensure_ascii=False)[:12000]
                    if categoria_falha(failure)=='MOVIMENTO_INSUFICIENTE':
                        prompt+='\nA tentativa anterior foi reprovada por ficar quase parada: faça o ator que realiza a ação se deslocar ou se transformar de modo visível durante todo o processo, em vez de só emitir partículas entre atores imóveis.'
                answer=ask(prompt,[])
                write(dest/f'proposta-resposta-{attempt}.json',{'publish':False,'need':n['id'],'response':answer})
                p,frames=proposal(n,unit,answer);p['case_id']=case['id']
                # A directed correction must change something: never spend a
                # render and a pixel review on the same proposal twice.
                if previous_scene is not None and _canonica(p['scene'])==previous_scene:raise ValueError('PROPOSTA_REPETIDA sem alteração significativa')
                previous_scene=_canonica(p['scene'])
                props,alerts=compile_proposal(case,n,p)
                if alerts:raise ValueError('GEOMETRIA '+json.dumps(alerts,ensure_ascii=False)[:1000])
                video=renderer(props,frames,unit,dest);q=technical(video,frames)
                review=review_pixels_retry(n,unit,video,frames,ask);write(dest/'pixel-review.json',review)
                if review['status']!='PASS':raise ValueError('PIXELS regras_reprovadas='+','.join(k for k,v in review['rules'].items() if v!='PASS')+' '+review['observation'][:1000])
                key,entry,packet=register(n,unit,video,frames,review,q,run)
                # Register only the exact verified candidate in this runner.
                PA.POLICY['external_candidates'][key]=entry
                row=next(r for r in report['cobertura'] if r['necessidade_id']==n['id'])
                try:E.entrega(n,row,packet,canonical=True)
                except Exception:
                    PA.POLICY['external_candidates'].pop(key,None);raise
                entries[key]=entry;results[n['id']]=packet
                write(dest/'proof.json',{'publish':False,'coverage_credit':'CANONICAL_BRIDGE_REQUIRED','entry':entry,'packet':packet,'technical':q,'visual_review':review})
                audit.append({'id':n['id'],'status':'CANDIDATO_PRIVADO_VERIFICADO','attempt':attempt,'sha256':entry['reference_sha256']})
                break
            except Exception as exc:
                failure=type(exc).__name__+': '+str(exc)[:1200]
                audit.append({'id':n['id'],'status':'BLOCKED','attempt':attempt,'reason':failure,'categoria':categoria_falha(failure),'tipo_lacuna':_tipo(n,unit)})
                (dest/'portrait.mp4').unlink(missing_ok=True)
                category=categoria_falha(failure)
                if category=='RECURSO_PROVEDOR':
                    provider_stop=failure
                    break
                # A refusal states a limitation of the facts or available
                # primitives; the same inputs cannot repair it. Re-route
                # upstream to archived material or a genuinely new capability.
                if category in ('RECUSA_DO_MODELO','FORMATO_DA_REVISAO','PROPOSTA_REPETIDA'):break
        if n['id'] not in results:write(dest/'blocked.json',{'publish':False,'coverage_credit':False,'reason':failure,'categoria':categoria_falha(failure),'need':n['id'],'fact':unit['text'],'versao_nativa':versao_nativa(),
                                                            'tipo_lacuna':_tipo(n,unit),'tentativas':[a for a in audit if a['id']==n['id']]})
    # Local-only policy consumed by the unchanged Python and TS checks.
    # No registered repository change or global approval.
    if entries:
        base['external_candidates'].update(entries);write(POLICY,base)
    reg=root/'registro-nativo-execucao.json'
    if os.getenv('CORINGA_E405_RECUPERACAO')=='r1' and reg.is_file():
        prior=json.loads(reg.read_text())
        if prior.get('publish') is False and prior.get('run')==run and prior.get('case_id')==case['id']:
            used={p.get('renderer') for p in packets.values()}
            entries={**{k:v for k,v in prior.get('entries',{}).items() if k in used},**entries}
    write(reg,{'publish':False,'run':run,'case_id':case['id'],'entries':entries,'audit':audit,'production_release':False})
    return results,audit
