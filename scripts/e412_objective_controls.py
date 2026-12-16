"""Deterministic visual controls: object displacement versus camera translation.
Diagnostic only; synthetic images never enter the documentary asset pool.
"""
import hashlib,io
from pathlib import Path

PROMPT="""Observe as três imagens sintéticas em ordem, índices 0, 1, 2.
Necessidade: a bola vermelha muda de posição em relação ao poste azul fixo,
indo da esquerda para a direita do poste. Se o poste e a bola se deslocam juntos
sem mudança relativa, isso NÃO demonstra a ação solicitada. Julgue somente os pixels.
Use veredito pertinente apenas quando a mudança relativa pedida estiver visível;
insuficiente caso contrário. natureza_visual deve indicar ilustracao.
Retorne os pontos com indice, observacao de 12 caracteres ou mais, elementos
com nome e bbox_xy (esquerda, topo, direita, base, números de 0 a 1).
Inclua inspecao de pelo menos 35 caracteres, mudanca_observada,
indices_mudanca e descricao_mudanca. correspondencia_acao:
estado direta|parcial|incerta|nao_corresponde, referente, mudanca,
referencia_estavel. Não invente posições nem causalidade."""

def fixtures():
    from PIL import Image,ImageDraw
    for name,positive in (("object_crosses_post",True),("camera_translation_only",False)):
        images=[]
        for k in range(3):
            im=Image.new("RGB",(640,360),"#eeeeee");draw=ImageDraw.Draw(im)
            shift=0 if positive else k*90
            post=300+shift
            ball=130+k*170 if positive else 130+shift
            for x in range(-200,841,80):
                draw.line((x+shift,0,x+shift,360),fill="#bbbbbb",width=2)
            draw.rectangle((post-10,65,post+10,295),fill="#0055cc")
            draw.ellipse((ball-26,154,ball+26,206),fill="#dd2222")
            b=io.BytesIO();im.save(b,format="JPEG",quality=94);images.append(b.getvalue())
        yield name,positive,images

def score(raw,expected):
    state=(raw.get("correspondencia_acao") or {}).get("estado")
    direct=raw.get("veredito")=="pertinente" and state=="direta"
    # Objective positive requires actual relative-motion identification,
    # while a negative cannot pass merely because the output was malformed.
    return {"expected_direct":expected,"observed_direct":direct,
            "pass":direct==expected and raw.get("natureza_visual")=="ilustracao" and
            (expected or raw.get("veredito")=="insuficiente" and state!="direta")}

def evaluate_objective(ask,out):
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    for name,expected,images in fixtures():
        files=[]
        for k,raw in enumerate(images):
            p=out/(name+"-"+str(k)+".jpg");p.write_bytes(raw)
            files.append({"name":p.name,"sha256":hashlib.sha256(raw).hexdigest()})
        row={"id":name,"expected_direct":expected,"samples":files,"publish":False,"coverage_credit":False}
        try:
            raw=ask(PROMPT,images)
            row.update(score(raw,expected),response=raw,state="VALID_SCHEMA")
        except Exception as e:
            row.update(state="UNRESOLVED",reason=type(e).__name__+":"+str(e)[:160],**{"pass":False})
        yield row
