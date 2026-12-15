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

def test_exact_cache_replays_without_provider_and_never_matches_other_pixels(tmp_path):
    from scripts.e412_request_cache import ExactReviewCache
    from scripts.e411_source_checkpoint import read
    calls=[]
    def ask(p,images):
        calls.append((p,images));return {"veredito":"insuficiente"}
    a=ExactReviewCache(tmp_path/"cache.json",ask)
    assert a("scope a",[b"image a"])=={"veredito":"insuficiente"}
    b=ExactReviewCache(tmp_path/"new.json",ask,read(tmp_path/"cache.json"))
    assert b("scope a",[b"image a"])=={"veredito":"insuficiente"}
    assert b.hits==1 and len(calls)==1
    b("scope b",[b"image a"]);b("scope a",[b"image b"])
    assert len(calls)==3

def test_recovery_handoff_distinguishes_core_from_optional_context():
    from scripts.e412_recovery_tasks import recovery_tasks
    c={"id":"x","editorial_asset_first":{"core_units":["f1:1"],"motion_units":["f1:1"],"review_units":{"n1":"f1:1"}},
       "necessidades":[{"id":"n1","fatos":["f1"],"consultas_en":["exact action"]}]}
    q=recovery_tasks(c,{"missing_core_units":["f1:1","f2:1"]},{"provider_stopped":True})
    assert q["provider_stopped"] and not q["coverage_credit"] and len(q["tasks"])==1
    assert q["tasks"][0]["motion_required"] and q["tasks"][0]["queries"]==["exact action"]

def test_targeted_recovery_uses_exact_core_and_preserves_motion():
    from scripts.e412_targeted_recovery import tasks
    c={"titulo":"test","editorial_asset_first":{"core_units":["f1:1","f2:1"],"motion_units":["f1:1"],"review_units":{"a":"f1:1","b":"f1:1","c":"f2:1"}},
       "necessidades":[{"id":"a","fatos":["f1"],"mostrar":"action","mostrar_en":"animal feeding","consultas_en":["animal eating"]},{"id":"b","fatos":["f1"],"consultas_en":["feeding footage"]},{"id":"c","fatos":["f2"],"consultas_en":["other"]}],
       "fatos":[{"id":"f1","descricao":"fact","curadoria_documental":{"fontes":[{"url":"https://example.org","ancoras":["fact"]}]}},{"id":"f2"}]}
    q=list(tasks(c,{"f1:1"}))
    assert len(q)==1 and q[0]["motion"] and q[0]["need"]["evidencia_visual"]=="movimento"
    assert q[0]["queries"]==["animal feeding","animal eating","feeding footage"]
    assert q[0]["facts"][0]["id"]=="f1"

def test_targeted_resume_does_not_repeat_attempted_or_pending_review_units():
    from scripts.e412_targeted_recovery import pending_tasks
    c={"editorial_asset_first":{"core_units":["f1:1","f2:1","f3:1"],"motion_units":["f1:1"],
       "review_units":{"a":"f1:1","b":"f2:1","c":"f3:1"}},
       "necessidades":[{"id":i,"fatos":[f],"consultas_en":["footage"]} for i,f in zip("abc",["f1","f2","f3"])],
       "fatos":[{"id":f} for f in ["f1","f2","f3"]]}
    prior={"tasks":[{"unit":"f1:1","attempts":3,"admitted":0},{"unit":"f2:1","attempts":4,"admitted":1},{"unit":"f3:1","attempts":0,"admitted":0}]}
    assert [x["unit"] for x in pending_tasks(c,{"f1:1","f2:1","f3:1"},prior)]==["f3:1"]
