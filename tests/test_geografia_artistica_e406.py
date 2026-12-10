import hashlib,json
from src.v4.formatos import geografia_documental_e406 as G,cena_declarativa_e202 as CD
from src.v4.contratos_editoriais_e405 import VERIFICADA
from scripts.entregas_integral_e405 import review_scope

def test_location_binds_named_coordinates_to_exact_verified_document(tmp_path):
    d=tmp_path/'documentos-factuais';d.mkdir()
    passage='Lake Example: Latitude 38.12 N, Longitude 79.81 W'
    p=d/'original.txt';p.write_text(passage)
    h=hashlib.sha256(p.read_bytes()).hexdigest();url='https://example.gov/location';rel=str(p.relative_to(tmp_path))
    (d/'indice.json').write_text(json.dumps({'publicar':False,'documentos':{url:{'estado':'OBTIDO','origem':'REDE','arquivo':rel,'texto':rel,'sha256':h,'texto_sha256':h}}}))
    ev={'url':url,'origem':'REDE','documento':rel,'sha256':h,'documento_original_sha256':h,'contexto':passage,'trecho':passage}
    vf={'publicar':False,'afirmacoes':[{'id':'f','estado_verificacao':VERIFICADA,'evidencia_documental':[ev]}]}
    n={'id':'n1','necessidade':'territorio','fatos':['f'],'sujeito':'Lake Example','mostrar':'Localizar Lake Example','solicitacao_atlas':{'objetivo':'localizacao'}}
    result=G.resolve(n,{'id':'example'},tmp_path,vf)
    assert result['atlas']['lonlat']==[-79.81,38.12]
    assert review_scope(n,result,'example')==result
    assert G.resolve({**n,'sujeito':'Lake Other'}, {'id':'example'},tmp_path,vf) is None
    assert G.resolve({**n,'solicitacao_atlas':{'objetivo':'rota'}}, {'id':'example'},tmp_path,vf) is None
    p.write_text('alterado')
    assert G.resolve(n,{'id':'example'},tmp_path,vf) is None

def test_focal_layout_respects_actor_relations_and_stage():
    scene={'atores':[{'id':k} for k in ('a','b','c')],'relacoes':[],'beats':[]}
    shapes={k:{'view':[0,0,100,100]} for k in ('a','b','c')}
    res=CD._arranjar(['a','b','c'],scene,shapes,foco='a')
    assert res['a'][2]>=max(res['b'][2],res['c'][2])
    for x,y,s in res.values():
        assert CD.CAIXA[0]<=x-s/2 and x+s/2<=CD.CAIXA[2]
        assert CD.CAIXA[1]<=y-s/2 and y+s/2<=CD.CAIXA[3]
    paired=CD._arranjar(['a','b','c'],{**scene,'relacoes':[{'tipo':'ao_lado','a':'a','b':'b'}]},shapes,foco='a')
    assert paired['a'][2]==paired['b'][2]
