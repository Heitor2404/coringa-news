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
