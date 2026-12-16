"""Classify actual final canonical gaps; no semantic promotion."""
def recovery_tasks(case,editorial,review_state):
    p=case.get("editorial_asset_first") or {}
    mapping=p.get("review_units") or {}
    needs={n["id"]:n for n in case.get("necessidades",[])}
    core=set(p.get("core_units") or [])
    missing=set(editorial.get("missing_core_units") or [])
    from scripts.visual_recovery_contract import provider_catalog
    result=[]
    for unit in sorted(core&missing):
        ids=[k for k,v in mapping.items() if v==unit and k in needs]
        entries=[needs[k] for k in ids]
        facts={f for n in entries for f in n["fatos"]}
        result.append({"unit":unit,"needs":ids,"facts":sorted(facts),"motion_required":unit in p.get("motion_units",[]) or any(n.get("evidencia_visual")=="movimento" for n in entries),
            "queries":list(dict.fromkeys(q for n in entries for q in n.get("consultas_en",[]))),
            "actions":["REUSE_EXACT_REVIEW","REVIEW_UNTRIED_WINDOWS","ACQUIRE_TARGETED_ALTERNATIVES","SOURCE_BOUND_EXPLANATORY_ROUTE","REFORMULATE_SAME_FACT_WITH_SOURCE_ANCHORS"],
            "illustrative_recovery":{"state":"BLOCKED_UNTIL_AUTHORIZED_GPU_AND_EDITORIAL_REVIEW","candidate_providers":provider_catalog(),"coverage_credit":False},"requires_new_canonical_review":True,"coverage_credit":False})
    return {"publish":False,"coverage_credit":False,"case":case["id"],"provider_stopped":bool(review_state.get("provider_stopped")),
            "provider_stop_reason":review_state.get("stop_reason"),"tasks":result,"never_replace_core_with_context":True}
