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
    lote="REGRAS POR JANELA:" in prompt
    if lote and (images<3 or images%3 or images>9):raise ValueError("E412-LOCAL-BATCH-SCOPE")
    video=images==3 or lote
    p={"veredito":enum("pertinente","contexto","insuficiente"),
       "natureza_visual":enum("registro_compativel","mosaico_observacional","simulacao","ilustracao","hibrido","incerta"),
       "inspecao":txt(35,200)}
    # E451: a gramatica so deixa escrever o que os validadores canonicos aceitam como FORMA. Declarar "direta"
    # obriga detalhe e caixa; nenhuma opcao de recusa some (contextual, incerta e null continuam possiveis).
    if "evidencia_direta" in prompt:
        p["evidencia_direta"]={"anyOf":[obj({"classe":{"const":"direta"},"detalhe":txt(25,160),"escala":{"const":"xy_0_1000"},"bbox":box(True)}),
            obj({"classe":enum("contextual","incerta"),"detalhe":txt(0,120),"escala":{"const":"xy_0_1000"},"bbox":nullable(box(True))}),{"type":"null"}]}
    if "sujeito_visivel" in prompt:
        p.update(sujeito_visivel={"type":"boolean"},contexto_editorial={"anyOf":[obj({"classe":{"const":"especifico"},"ganho":txt(25,160),"limite":txt(12,120)}),
            obj({"classe":enum("generico","incerto"),"ganho":txt(0,120),"limite":txt(0,100)})]})
    # E451: o pedido oferece a regiao a preservar no corte vertical, mas a gramatica nao a deixava responder
    # (Niagara, run 50410272741: 20 de 35 provas cairam por E409-AREA-DE-EVIDENCIA-INSUFICIENTE).
    if "regiao_contextual" in prompt and not video:
        p["regiao_contextual"]=nullable(obj({"detalhe":txt(25,140),"escala":{"const":"xy_0_1000"},"bbox":box(True)}))
    if video:
        ponto=lambda i:obj({"indice":{"const":i},"observacao":txt(12,120),"elementos":arr(obj({"nome":txt(1,48),"bbox_xy":box(True)}),0,2)})
        p["pontos"]={"type":"array","prefixItems":[ponto(0),ponto(1),ponto(2)],"minItems":3,"maxItems":3}
        p.update(mudanca_observada={"type":"boolean"},indices_mudanca={"enum":[[],[0,1],[0,2],[1,2]]},descricao_mudanca=txt(20,140))
        if "correspondencia_acao" in prompt.lower():
            p["correspondencia_acao"]={"anyOf":[obj({"estado":{"const":"direta"},"referente":txt(3,64),"mudanca":txt(16,120),"referencia_estavel":txt(16,120)}),
                obj({"estado":enum("parcial","incerta","nao_corresponde"),"referente":txt(0,64),"mudanca":txt(0,96),"referencia_estavel":txt(0,96)})]}
    core=obj(p)
    if lote:
        n=images//3
        return obj({"janelas":{"type":"array","prefixItems":[obj({"janela":{"const":i},"resposta":core}) for i in range(n)],"minItems":n,"maxItems":n}})
    return core
