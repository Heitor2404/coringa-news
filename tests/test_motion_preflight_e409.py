from scripts.qa_e409_motion_preflight import rank_rows

def test_motion_preflight_preserves_unknown_dimensions_and_rejects_photos():
    def lead(i,kind,title):
        return {'id':i,'kind':kind,'page':'https://example.org/'+i,'title':title,'provider':'fixture'}
    rows=rank_rows([lead('photo','image','Tibet'),lead('unknown','video','Tibet flight'),
                    lead('generic','video','Alps'),lead('tall','video','Tibet mountains'),
                    lead('unknown','video','Tibet flight')],['tibet'],{'tall':(2160,3840),'generic':(1080,1920)})
    assert [r['page'].split('/')[-1] for r in rows]==['tall','unknown','generic']
    assert rows[1]['geometry_hint']=='desconhecida'
    assert all(r['coverage_credit'] is False for r in rows)
