import json,pytest,copy
from pathlib import Path
from scripts.prova_complemento_novo_e405 import proposals,compile_proposal
from src.v4.formatos import diretor_visual_e202 as D

def test_assisted_proposals_compile_without_coverage_or_paid_api():
    spec=json.loads(Path('benchmarks/e405/validacao_integral_nova.json').read_text())
    # Historical anatomy regression remains offline; never reactivate its scope.
    spec['cases']+=json.loads(Path('benchmarks/e405/respiracao_congelada_20261202.json').read_text())['cases']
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


def test_lab_candidate_never_reaches_owner(monkeypatch,tmp_path):
    from scripts.prova_complemento_novo_e405 import send_candidate
    from src.v3 import previa_telegram as T
    path=tmp_path/'candidate.mp4';path.write_bytes(b'fixture')
    monkeypatch.setattr(T,'chat_autorizado',lambda:pytest.fail('chat must not be resolved'))
    monkeypatch.setattr(T,'_api',lambda *a,**k:pytest.fail('raw animation must never be sent'))
    with pytest.raises(ValueError,match='LAB-ENTREGA-PROIBIDA'):
        send_candidate(path,'estuario','n3_3')


def test_canonical_workflow_never_generates_raw_lab_video():
    wf=Path('.github/workflows/qa-documentario-integral-e254.yml').read_text()
    assert 'python -m scripts.prova_complemento_novo_e405' not in wf
    assert 'BLOCKED_UNREVIEWED_ANIMATION' in wf
    assert '--canonical' in wf
