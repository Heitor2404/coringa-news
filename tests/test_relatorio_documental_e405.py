import json,pytest
from scripts.relatorio_documental_e405 import write_standard
def test_report_uncapped_sentinel_is_json_null(tmp_path):
    p=tmp_path/'report.json'
    write_standard(p,{'budget':float('inf'),'nested':[{'bytes':float('inf'),'actual':7}]})
    assert json.loads(p.read_text())=={'budget':None,'nested':[{'bytes':None,'actual':7}]}
    for x in (float('nan'),float('-inf')):
        with pytest.raises(ValueError):write_standard(p,{'bad':x})
