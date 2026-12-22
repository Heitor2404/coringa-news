"""E426 — revisão multimodal LOCAL, gratuita e independente (llama.cpp, CPU, sem rede e sem chave).

O revisor remoto via a necessidade junto com a imagem e tendia a confirmar o pedido: rodas de oração viraram
"alternância de geração e recarga" embora a própria fonte dissesse o que eram. Aqui:

1. o modelo descreve os quadros às cegas, sem saber o que se procura;
2. recebe a fala, o registro pedido e o que a FONTE declara, e responde perguntas curtas e separadas;
3. quem decide é este código. Qualquer contradição, ausência ou dúvida derruba a prova.

O veredito do modelo nunca amplia o que a fonte declara. Nada aqui aprova publicação nem substitui Heitor.
"""
import hashlib,json,re
SCHEMA='coringa.e426.juizo.v1'
VERSAO='e426-v2'
def _o(p):return {'type':'object','properties':p,'required':list(p),'additionalProperties':False}
def _s(n):return {'type':'string','minLength':2,'maxLength':n}
def _e(*v):return {'enum':list(v)}
CEGO=_o({'medium':_e('photo_or_video','satellite_or_aerial_image','data_visualization_or_map','microscopy','diagram_or_animation','screen_text','unclear'),
    'main_subject':_s(140),'visible_action':_s(140),'readability':_e('clear','partly_clear','unclear')})
JUIZO=_o({'source_says_it_is':_s(160),'statement_needs':_s(160),
    'same_thing':_e('same_thing','same_category_valid_example','different_thing','source_does_not_say'),
    'needed_object_visible':_e('yes','partly','no'),'needed_action_visible':_e('yes','no','not_needed'),
    'problem':_s(180),'viewer_would_be_misled':_e('yes','no'),'verdict':_e('demonstrates','only_related_background','does_not_support')})
CONFERE=_o({'fills_most_of_the_picture':_s(120),'requested_thing':_s(120),'requested_thing_is_what_the_picture_shows':_e('yes','no')})
P_CONFERE="""Look only at the picture. No caption is available and none may be assumed.
Requested shot (Portuguese): "{mostrar}"
1) fills_most_of_the_picture: what occupies most of the picture. 2) requested_thing: the physical thing the shot asks to see, in English. 3) Is that requested thing itself what the picture mainly shows, recognisable by any viewer? If the picture mainly shows something else that merely stands on it, near it or belongs to the same place, answer no."""
# --- segunda via: perguntas mínimas e independentes (imagem sem texto; texto sem imagem)
FONTE=_o({'file_is':_s(140),'shot_asks_for':_s(140),'relation':_e('is_that_thing','is_an_example_of_that_kind','is_something_else','cannot_tell')})
P_FONTE="""Compare two texts. No picture.
FILE title: {titulo}
FILE description: {descricao}
FILE categories: {categorias}
SHOT asked (Portuguese), for a film about "{sujeito}": "{mostrar}"
1) file_is: what thing, place or event the file shows, with its purpose. 2) shot_asks_for: the thing, place or event the shot asks to see. 3) relation. is_that_thing: the same specific thing, place or event. is_an_example_of_that_kind: the shot asks for a kind of thing and the file is truly one of that kind AND fits the film's subject and region. is_something_else: another device or purpose, another species, another place or event, a conventional plant when a special type is asked, or only something located near or on it. A ship is not a canal, a seabed or a port. Be strict."""
ENGANO=_o({'file_place_date':_s(100),'sentence_place_date':_s(100),'conflict':_e('none','different_place','different_event','different_kind_of_thing','picture_of_wrong_year')})
P_ENGANO="""Compare two texts. No picture.
FILE: {titulo} | {descricao}
SENTENCE spoken while it is shown (Portuguese): "{fala}"
Would showing this file during the sentence make the viewer believe something false about WHAT or WHERE the picture is? A recent picture of the same place or kind of thing is no conflict. picture_of_wrong_year only if the sentence describes how something looked in a specific year and the file is from another year. Otherwise choose none."""
P_CEGO="""Look at the image(s). {quadros} Describe only what is physically visible. Do not guess a place, date or purpose. Name the main object concretely (what kind of thing it is). If it is dark, blurred or abstract, say so in readability."""
P_JUIZO="""You are a strict documentary fact-checker. A narrator says a sentence while these image(s) are on screen. Decide whether the image(s) honestly show it.

NARRATOR SAYS (Portuguese): {fala}
SHOT REQUESTED (Portuguese): {mostrar}
WHAT IS ON SCREEN: {tempo}
VIDEO TOPIC: {sujeito}

WHAT THE SOURCE ITSELF DECLARES ABOUT THE FILE:
title: {titulo}
description: {descricao}
categories: {categorias}

YOUR OWN EARLIER DESCRIPTION, made without knowing the request: {cego}

Rules:
- The source declaration outranks appearance. If the source says it is another device, species, place, date or event than the sentence is about, answer different_thing.
- Similar looks are not enough: a device with another purpose, a conventional plant for a special kind of plant, or another animal is a different_thing.
- same_category_valid_example only when the sentence is general and this is a true example of it.
- needed_object_visible: the specific object of the SHOT must be recognisable in the image(s), not assumed. Dark, blurred or cropped so it cannot be recognised = no.
- Several images are moments of ONE moving video, not separate photographs: judge the change between them. Never object that they are static.
- needed_action_visible: not_needed when sentence and shot describe a thing or a state. A satellite sequence, time-lapse or data visualization can show an action.
- A real satellite image or a visualization of observed data is valid evidence about sky, ocean, temperature, area or change over time.
- only_related_background = true subject of the video, but it does not show what is said.
- problem: write the strongest objection a viewer could raise, or "none"."""

def texto_fonte(c):
    j=lambda v:', '.join(map(str,v)) if isinstance(v,(list,tuple)) else str(v or '')
    l=lambda v,n:re.sub(r'\s+',' ',re.sub(r'<[^>]+>',' ',j(v))).strip()[:n] or 'not declared'
    d=' '.join(dict.fromkeys(str(c.get(k) or '') for k in('descricao_integral','descricao','source_title') if c.get(k)))
    return {'titulo':l(c.get('titulo'),220),'descricao':l(d,900),'categorias':l(c.get('categories') or c.get('categorias'),300)}

def mudanca(imagens):
    """Fração da cena que mudou entre o primeiro e o último quadro (medida, não opinião)."""
    import cv2,numpy as np
    q=[cv2.resize(cv2.imdecode(np.frombuffer(b,np.uint8),cv2.IMREAD_GRAYSCALE),(160,120),interpolation=cv2.INTER_AREA).astype(np.int16) for b in(imagens[0],imagens[-1])]
    return float((np.abs(q[0]-q[1])>14).mean())

def decidir(cego,j,*,movimento=False):
    """(classe, motivo). direta > contexto > recusa; só código decide."""
    if cego['readability']=='unclear' or cego['medium'] in('unclear','screen_text'):return 'recusa','IMAGEM_ILEGIVEL'
    if j['same_thing']=='different_thing':return 'recusa','FONTE_DECLARA_OUTRA_COISA'
    if j['viewer_would_be_misled']=='yes':return 'recusa','ESPECTADOR_SERIA_ENGANADO'
    if j['verdict']=='does_not_support' or j['needed_object_visible']=='no':return 'recusa','OBJETO_PEDIDO_AUSENTE'
    if movimento and j['needed_action_visible']=='no':return 'contexto','ACAO_NAO_VISIVEL'
    igual=j['same_thing'] in('same_thing','same_category_valid_example') and j['needed_object_visible']=='yes'
    if igual and j['verdict']=='demonstrates':return 'direta','DEMONSTRA_A_FALA'
    # quatro respostas concretas valem mais que o rótulo geral: mesma coisa, visível, sem engano, sem ação pendente
    if igual and not movimento and j['needed_action_visible']=='not_needed':return 'direta','OBJETO_IDENTIFICADO_E_VISIVEL'
    return 'contexto','SO_CONTEXTO_VERDADEIRO'

class Revisor:
    """perguntar(textos_e_imagens, schema) -> dict. Guarda juízo por (imagens, pedido, fonte, modelo): nunca repete."""
    def __init__(self,perguntar,*,modelo,cache=None):
        self.perguntar,self.modelo,self.cache=perguntar,modelo,cache if cache is not None else {}
        self.chamadas=0;self.reusos=0
    def chave(self,imagens,need,fala,fonte):
        return hashlib.sha256(json.dumps([VERSAO,self.modelo,[hashlib.sha256(i).hexdigest() for i in imagens],str(need.get('mostrar')).split('| Frase factual')[0].strip(),need.get('sujeito'),need.get('evidencia_visual'),fala,fonte],sort_keys=True,ensure_ascii=False).encode()).hexdigest()
    def julgar(self,imagens,need,fala,candidato):
        f=texto_fonte(candidato)
        if need.get('render_sample_times') is not None:
            f['times']=list(need['render_sample_times'])
        k=self.chave(imagens,need,fala,f)
        if k in self.cache:self.reusos+=1;return self.conferir(self.cache[k],need,imagens)
        mov=need.get('evidencia_visual')=='movimento'
        q=f'They are {len(imagens)} frames of one moving video, in time order; say what changes from the first to the last.' if len(imagens)>1 else 'It is one still picture.'
        tempo=f'one moving video, {len(imagens)} moments about 2 seconds apart; measured on the pixels, {mudanca(imagens):.0%} of the picture changes between the first and the last' if len(imagens)>1 else 'one still picture'
        if 'times' in f:
            if len(f['times'])!=len(imagens):raise ValueError('E431_FRAME_TIMES')
            tempo=tempo.replace('about 2 seconds apart',f"at seconds {f['times']}")
        # os mesmos quadros servem a várias frases: a descrição cega é feita uma vez só
        cego=self.cego(imagens)
        if cego['readability']=='unclear' or cego['medium'] in('unclear','screen_text'):      # resultado já decidido: não gasta a segunda pergunta
            return {'schema':SCHEMA,'versao':VERSAO,'modelo':self.modelo,'classe':'recusa','motivo':'IMAGEM_ILEGIVEL','cego':cego,'juizo':{'problem':'unreadable'},'fonte':f,'imagens_sha256':[hashlib.sha256(i).hexdigest() for i in imagens],'publicar':False,'revisao_humana':'PENDENTE'}
        j=self.perguntar(imagens,P_JUIZO.format(fala=fala,mostrar=str(need.get('mostrar')).split('| Frase factual')[0].strip(' |'),sujeito=need.get('sujeito') or '',tempo=tempo,cego=json.dumps(cego,ensure_ascii=False),**f),JUIZO);self.chamadas+=1
        c,m=decidir(cego,j,movimento=mov)
        if mov and len(imagens)<2 and c=='direta':c,m='contexto','FOTO_NAO_PROVA_MOVIMENTO'
        if mov and c=='direta' and len(imagens)>1 and mudanca(imagens)<.004:c,m='contexto','QUADROS_SEM_MUDANCA'
        r={'schema':SCHEMA,'versao':VERSAO,'modelo':self.modelo,'classe':c,'motivo':m,'cego':cego,'juizo':j,'fonte':f,'imagens_sha256':[hashlib.sha256(i).hexdigest() for i in imagens],'publicar':False,'revisao_humana':'PENDENTE'}
        self.cache[k]=r;return self.conferir(r,need,imagens)
    def cego(self,imagens):
        """Descrição às cegas, uma vez por conjunto de quadros (a mesma chave que `julgar` usa)."""
        q=f'They are {len(imagens)} frames of one moving video, in time order; say what changes from the first to the last.' if len(imagens)>1 else 'It is one still picture.'
        kc='cego:'+hashlib.sha256(json.dumps([VERSAO,self.modelo,q,[hashlib.sha256(i).hexdigest() for i in imagens]]).encode()).hexdigest()
        if kc not in self.cache:self.cache[kc]=self.perguntar(imagens,P_CEGO.format(quadros=q),CEGO);self.chamadas+=1
        else:self.reusos+=1
        return self.cache[kc]
    def simples(self,imagens,need,fala,f):
        """Só vale se as três respostas, dadas sem que uma veja a matéria da outra, concordarem."""
        m=str(need.get('mostrar')).split('| Frase factual')[0].strip(' |')
        a=self.perguntar(imagens,P_CONFERE.format(mostrar=m),CONFERE);b=self.perguntar([],P_FONTE.format(mostrar=m,sujeito=need.get('sujeito') or '',**f),FONTE);c=self.perguntar([],P_ENGANO.format(fala=fala,titulo=f['titulo'],descricao=f['descricao']),ENGANO);self.chamadas+=3
        ok=a['requested_thing_is_what_the_picture_shows']=='yes' and b['relation'] in('is_that_thing','is_an_example_of_that_kind') and c['conflict']=='none'
        return {'imagem':a,'texto':b,'engano':c,'aceita':ok}
    def conferir(self,r,need,imagens):
        """Aceite sem o "demonstra" do modelo precisa de terceira opinião, dada à imagem SEM o texto da fonte."""
        if r['motivo']!='OBJETO_IDENTIFICADO_E_VISIVEL':return r
        if 'requested_thing_is_what_the_picture_shows' not in (r.get('confere') or {}):
            r['confere']=self.perguntar(imagens,P_CONFERE.format(mostrar=str(need.get('mostrar')).split('| Frase factual')[0].strip(' |')),CONFERE);self.chamadas+=1
        if r['confere']['requested_thing_is_what_the_picture_shows']!='yes':r['classe'],r['motivo']='contexto','IMAGEM_SOZINHA_NAO_MOSTRA_O_PEDIDO'
        return r
