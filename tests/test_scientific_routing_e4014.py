from src.v4.formatos.scientific_routing_e4014 import route,load_registry
def request():
    n={'mostrar':'mostrar fitas','fatos':['f']}
    s={'origin':'CURADORIA_HUMANA','family':'molecular','subject':'dna_b_dodecamer','capability':'show_double_helix','representation':'coordinate_trace','acao':n['mostrar'],'fatos':['f']}
    e=next(e for e in load_registry() if e['id']=='dna')
    p={'dna':{'run':e['run'],'qa':{'publish':False,'technical_gate':True,'errors':[],'sha256':e['sha'],'frames':240},'delivery':{'publish':False,'complete':True,'items':[{'original_sha256':e['sha'],'telegram_type':'video'}]}}}
    return n,{'escopo_cientifico':s},p
def test_review_only():
    n,r,p=request()
    d=route(n,r,p);assert d['decisao']=='REVISAR_CANDIDATO_CIENTIFICO_PRIVADO' and not d['pronto_para_render']
def test_hash_and_scope():
    n,r,p=request();p['dna']['qa']['sha256']='0'*64
    assert route(n,r,p)['decisao']=='REPLANEJAR_MIDIA_REAL_OU_DECLARAR_LACUNA'
    r['escopo_cientifico']['fatos']=['other']
    assert route(n,r,p)['decisao']=='REVISAR_ESCOPO_CIENTIFICO'
def test_no_inferred_subject():
    n,r,p=request();r['escopo_cientifico']['subject']='rna'
    assert route(n,r,p)['decisao']=='REPLANEJAR_MIDIA_REAL_OU_DECLARAR_LACUNA'
def test_rejected_stays_rejected():
    n,r,p=request();r['escopo_cientifico'].update(family='anatomy',subject='human_heart',capability='identify_mitral_valve',representation='internal_volumes')
    d=route(n,r,p);assert d['decisao']=='REPLANEJAR_MIDIA_REAL_OU_DECLARAR_LACUNA'
    assert d['rejeitados'][0]['reason']=='REJECTED_VISUAL'
