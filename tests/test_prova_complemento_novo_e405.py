import json,pytest,copy
from pathlib import Path
from scripts.prova_complemento_novo_e405 import proposals,compile_proposal
from src.v4.formatos import diretor_visual_e202 as D

def test_assisted_proposals_compile_without_coverage_or_paid_api():
    spec=json.loads(Path('benchmarks/e405/validacao_integral_nova.json').read_text())
    for p in proposals():
        case=next(c for c in spec['cases'] if c['id']==p['case_id'])
        tri=D.triagem_documental(case['necessidades'],case['fatos'],progressivo=True)
        n=next(n for n in tri if n['id']==p['need_id'])
        props,alerts=compile_proposal(case,n,p)
        assert props['preview'] and props['private_review_only']
        assert props['shots'][0]['type']=='scene_graph'
        assert props['duracao']==pytest.approx(5.4)
        assert props['shots'][0]['evidence']=='explainer'
        assert isinstance(alerts,list)
        for bad in ({**p,'publish':True},{**p,'acao':'different'},{**p,'fatos':['wrong']},{**p,'fonte':'https://example.org'}):
            with pytest.raises(ValueError):compile_proposal(case,n,bad)
