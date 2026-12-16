"""Bounded JSON grammar for local review; no inferred or repaired verdicts."""
def obj(props,required=None):
    return {"type":"object","properties":props,"required":list(props) if required is None else required,"additionalProperties":False}
def txt(lo=0,hi=120):return {"type":"string","minLength":lo,"maxLength":hi}
def enum(*v):return {"enum":list(v)}
def arr(item,lo,hi):return {"type":"array","items":item,"minItems":lo,"maxItems":hi}
def nullable(x):return {"anyOf":[x,{"type":"null"}]}
def box(integer=False):
    return obj({k:{"type":"integer" if integer else "number","minimum":0,"maximum":1000 if integer else 1} for k in ("esquerda","topo","direita","base")})
def response_schema(prompt,images):
    if prompt.startswith("E412_OBJECTIVE_CONTACT_SHEET_V3\n"):
        if images!=1:raise ValueError("E412-SHEET-SCOPE")
        return obj({"positions":arr(enum("left","aligned","right","uncertain"),3,3)})
    # Diagnostic only: avoid the mismatch between Qwen's coordinate scale
    # and the canonical fractional bbox contract. No documentary approval.
    if prompt.startswith("E412_OBJECTIVE_RELATIVE_POSITION_V2\n"):
        if images!=3:raise ValueError("E412-OBJECTIVE-SCOPE")
        return obj({"positions":arr(enum("left","aligned","right","uncertain"),3,3),
                    "action":enum("left_to_right","right_to_left","no_crossing","uncertain"),
                    "explanation":txt(12,120)})
    video=images==3
    p={"veredito":enum("pertinente","contexto","insuficiente"),
       "natureza_visual":enum("registro_compativel","mosaico_observacional","simulacao","ilustracao","hibrido","incerta"),
       "inspecao":txt(35,160)}
    if "evidencia_direta" in prompt:
        p["evidencia_direta"]=nullable(obj({"classe":enum("direta","contextual","incerta"),"detalhe":txt(0,120),"escala":enum("xy_0_1000"),"bbox":nullable(box(True))}))
    if "sujeito_visivel" in prompt:
        p.update(sujeito_visivel={"type":"boolean"},contexto_editorial=obj({"classe":enum("especifico","generico","incerto"),"ganho":txt(0,120),"limite":txt(0,100)}))
    if video:
        p["pontos"]=arr(obj({"indice":{"type":"integer","minimum":0,"maximum":2},"observacao":txt(12,100),"elementos":arr(obj({"nome":txt(1,48),"bbox_xy":box()}),0,2)}),3,3)
        p.update(mudanca_observada={"type":"boolean"},indices_mudanca=arr({"type":"integer","minimum":0,"maximum":2},0,2),descricao_mudanca=txt(0,100))
        if "correspondencia_acao" in prompt:
            p["correspondencia_acao"]=obj({"estado":enum("direta","parcial","incerta","nao_corresponde"),"referente":txt(0,64),"mudanca":txt(0,96),"referencia_estavel":txt(0,96)})
    core=obj(p)
    if "REGRAS POR JANELA:" in prompt:
        if not video:raise ValueError("E412-LOCAL-BATCH-SCOPE")
        return obj({"janelas":arr(obj({"janela":enum(0),"resposta":core}),1,1)})
    return core
