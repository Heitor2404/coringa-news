from src.v4.autonomia_e411.capacidade import avaliar
from scripts.e412_integration import frames_for,partial

def test_action_is_not_a_photo_even_outside_hook():
    for kind,moving in (("foto",False),("video",False)):
        assert avaliar(None,{"candidato":{"tipo":kind}},{"movimento":moving},{"evidencia":"movimento"})==(None,0)

def test_partial_preserves_complete_facts_and_bound_windows():
    case={"chapters":[{"needs":["a","b"]},{"needs":["c"]},{"needs":["d"]}],
          "necessidades":[{"id":x,"fatos":[x]} for x in "abcd"],"fatos":[{"id":x} for x in "abcd"]}
    chosen={x:{"kind":"photo","cap":3.8} for x in "acd"}
    c,sel=partial(case,chosen)
    assert [x["needs"] for x in c["chapters"]]==[["c"],["d"]]
    assert set(sel)=={"c","d"} and frames_for(c,sel)==[114,228]
    assert len(case["chapters"])==3

def test_overload_fails_over_on_distinct_accounted_route(tmp_path):
    from scripts.e412_integration import AccountedRoutes
    operations=[]
    def ask(p,ims,*,rota):
        operations.append(rota)
        if rota[1]=="m1":raise RuntimeError("503 UNAVAILABLE")
        return {"review":"real response"}
    x=AccountedRoutes([(0,"m1"),(0,"m2"),(1,"m1")],ask,lambda:4-len(operations),tmp_path/"events.json")
    assert x("p",[])=={"review":"real response"}
    assert x("p",[])=={"review":"real response"}
    assert operations==[(0,"m1"),(0,"m2"),(0,"m2")]
    assert x.events[0]["reason"]=="PROVIDER_OVERLOAD"

def test_fallback_never_expands_durable_budget(tmp_path):
    import pytest
    from scripts.e412_integration import AccountedRoutes
    operations=[]
    def ask(p,ims,*,rota):
        operations.append(rota)
        raise RuntimeError("429 RESOURCE_EXHAUSTED")
    x=AccountedRoutes([(0,"m1"),(0,"m2"),(1,"m2")],ask,lambda:1-len(operations),tmp_path/"events.json")
    with pytest.raises(RuntimeError,match="AUTHORIZED-OPERATIONS"):x("p",[])
    assert len(operations)==1

def test_policy_error_does_not_fallback(tmp_path):
    import pytest
    from scripts.e412_integration import AccountedRoutes
    class OperacaoNegada(Exception):pass
    operations=[]
    def ask(p,ims,*,rota):
        operations.append(rota)
        raise OperacaoNegada("blocked")
    x=AccountedRoutes([(0,"m1"),(0,"m2")],ask,lambda:32,tmp_path/"events.json")
    with pytest.raises(OperacaoNegada):x("p",[])
    assert len(operations)==1

def test_resume_order_skips_only_exact_reviewed_windows():
    from scripts.e412_resume import resume_order,key
    c={"aquisicao":{"sha256":"a"*64},"pagina":"p","tipo":"video"}
    n={"id":"n1_1"}
    r={"need":n,"candidate":c,"kind":"video","starts":[0.,4.,8.],"uses":[{"central":True}]}
    alt={**r,"need":{"id":"n1_2"}}
    q=resume_order([r],[alt],{("n1_1",key(c)):{0.,8.}})
    assert q[0]["starts"]==[4.] and q[1]["starts"]==[0.,4.,8.]

def test_partial_accepts_one_direct_alternative_but_not_static_hook():
    from scripts.e412_integration import partial
    case={"chapters":[{"needs":["a","b"]},{"needs":["c","d"]}],
          "necessidades":[{"id":x,"fatos":["f1" if x in "ab" else "f2"]} for x in "abcd"],
          "fatos":[{"id":"f1"},{"id":"f2"}],
          "editorial_asset_first":{"motion_units":["f1:1"],"review_units":{"a":"f1:1","b":"f1:1","c":"f2:1","d":"f2:1"}}}
    chosen={x:{"kind":"photo","cap":3.8,"grau_evidencia":"direta"} for x in "ac"}
    c,sel=partial(case,chosen)
    assert list(sel)==["c"] and c["chapters"][0]["needs"]==["c"]
    chosen["a"]["kind"]="video"
    c,sel=partial(case,chosen)
    assert set(sel)=={"a","c"}
