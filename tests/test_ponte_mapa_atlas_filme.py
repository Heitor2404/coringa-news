"""Ponte real, sem usar o renderizador vetorial elementar ou IA simulada de qualidade.

Prova: plano ATLAS aprovado -> arquivo Formato original -> mídia autenticada
-> FilmEditorial. Sem MP4 válido, mapa não entra; sem licença, não entra.
"""
import copy
import hashlib
import json
from pathlib import Path
import pytest

from src.v4.formatos import ponte_mapa_atlas as BR
from src.v4.formatos import filme_editorial as FILM
from src.v4.formatos import plano as ATLAS
from src.v4.formatos import direcao_eventos as D
from src.v4.formatos import contrato_visual_comum as C

ROOT=Path(__file__).resolve().parents[1]
ATLAS_FIX=ROOT/"tests/dados/formatos_atlas_resolvido.json"
FILME_FIX=ROOT/"docs/v4/formatos/filme_taiwan_prova.json"


def _atlas():
    p=json.loads(ATLAS_FIX.read_text(encoding="utf-8"))
    return ATLAS.resolver_tempos(p,[])


def _film():
    return json.loads(FILME_FIX.read_text(encoding="utf-8"))


def _primeiro_intervalo(p):
    # Não inventar centro do país; usar mapa e ROI que já existem no ATLAS.
    keys=[x for x in p["palco"] if x["tipo"]=="mapa"]
    assert keys
    a=keys[0]["t"]
    idx=p["palco"].index(keys[0])
    end=p["palco"][idx+1]["t"] if idx+1<len(p["palco"]) else p["duracao"]
    return float(a), min(3.0,float(end)-float(a))


def test_fiscal_original_valida_o_mapa_antes_de_preparar():
    p=_atlas()
    assert not [x for x in ATLAS.validar(p) if x['gravidade']=='erro']
    a,d=_primeiro_intervalo(p)
    q=BR.verificar_plano(p,a,d)
    assert q["palco"]=="PalcoMapa/MapLibre"
    assert q["rasters_ativos"] and q["roi"]
    assert all(len(r["sha256"])==64 for r in q["rasters_ativos"])


def test_fonte_rejeita_raster_ausente_ou_alterado():
    p=_atlas();p["rasters"]=[]
    a,d=_primeiro_intervalo(p)
    with pytest.raises(ValueError,match="reprovação no fiscal ATLAS"):
        BR.verificar_plano(p,a,d)


def test_ponte_so_aceita_intervalo_cartografico_do_atlas():
    p=_atlas(); a,d=_primeiro_intervalo(p)
    with pytest.raises(ValueError):
        BR.verificar_plano(p,a,p["duracao"]+1)
    with pytest.raises(ValueError):
        BR.verificar_plano(p,-1,d)


def test_props_usam_palco_original_e_copiam_raster_byte_a_byte(tmp_path):
    p=_atlas();a,d=_primeiro_intervalo(p)
    r=BR.preparar(p,a,d,tmp_path/"stage",tmp_path/"public")
    props=json.loads((tmp_path/"stage/props_atlas_formato.json").read_text())
    assert r["renderer"]=="ATLAS/Formato/PalcoMapa/MapLibre"
    assert props["formato"]=="atlas"
    assert props["palco"] and props["rasters"] and props["geo"]["topo"]
    assert r["frame_inicio"]>=0 and r["frame_fim_inclusivo"]>r["frame_inicio"]
    assert r["status"]=="PREPARADO_NAO_RENDERIZADO"
    for rr in props["rasters"]:
        cp=tmp_path/"public"/rr["src"]
        assert cp.exists()
        assert BR.sha256(cp)==ATLAS.raster_info(rr["nome"])["sha256"]
    assert (ROOT/"motor4/remotion/src/formatos/NarrativeMapStage.tsx").exists() is False


def _prova(tmp_path,plano_film):
    """Comprovante sintético explicitamente usado só para teste do gate, não QA real."""
    clip=Path("stage_atlas/carteira/mapa.mp4")
    proof=Path("stage_atlas/carteira/comprovante_atlas.json")
    (tmp_path/clip).parent.mkdir(parents=True,exist_ok=True)
    (tmp_path/clip).write_bytes(b"clipe-NAO-REAL-para-teste-de-integridade"*3400)
    sh=hashlib.sha256((tmp_path/clip).read_bytes()).hexdigest()
    span=plano_film["shots"][0]["end"]-plano_film["shots"][0]["start"]
    data={"schema":1,"renderer":"ATLAS/Formato/PalcoMapa/MapLibre",
          "status":"PRONTO_PARA_REVISAO_HUMANA",
          "mapeamento":{"roi":[116.0,19.0,126.0,27.0],
                        "rasters_ativos":[{"nome":"ne2_asia_leste","sha256":"a"*64,
                          "atribuicao":"Natural Earth II"}]},
          "video_sha256":sh,"duracao_s":span,"quadros_reais":[{"t":1.0,"luminancia":75}],
          "aprovacao_humana":"PENDENTE","publicado":False}
    (tmp_path/proof).write_text(json.dumps(data))
    return clip,proof


def test_filme_aceita_so_clipe_atlas_autenticado_sem_alterar_outros_planos(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    p=_film()
    old=copy.deepcopy(p)
    clip,proof=_prova(tmp_path,p)
    res=BR.inserir_no_filme(p,p["shots"][0]["id"],clip,proof)
    assert p==old
    assert res["shots"][0]["type"]=="atlas_map"
    assert res["shots"][0]["evidence"]=="explainer"
    assert res["shots"][1:]==old["shots"][1:]
    assert res["shots"][0]["atlas_direcao"]["palco"]=="ATLAS/Formato/PalcoMapa"
    assert FILM.avaliar(res)["pronto"], FILM.avaliar(res)["bloqueios"]
    shared=C.auditar(res)
    assert shared["estrutura_declarada_ok"]
    assert shared["prova_visual"]=="NAO_INSPECIONADA"
    assert shared["aprovacao_humana"]=="PENDENTE"


def test_mesmo_clipe_alterado_e_reprovado_antes_da_montagem(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    p=_film();clip,proof=_prova(tmp_path,p)
    res=BR.inserir_no_filme(p,p["shots"][0]["id"],clip,proof)
    (tmp_path/clip).write_bytes(b"substituicao-tentou-se-passar-por-mapa"*5000)
    errs={e["codigo"] for e in FILM.avaliar(res)["bloqueios"]}
    assert "F-ATLAS-COMPROVANTE" in errs
    with pytest.raises(ValueError,match="não validado"):
        BR.inserir_no_filme(p,p["shots"][0]["id"],clip,proof)


def test_falta_de_comprovante_bloqueia_mapa(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    p=_film();clip,proof=_prova(tmp_path,p)
    res=BR.inserir_no_filme(p,p["shots"][0]["id"],clip,proof)
    (tmp_path/proof).unlink()
    assert "F-ATLAS-COMPROVANTE" in {e["codigo"] for e in FILM.avaliar(res)["bloqueios"]}


def test_mapa_elementar_continua_proibido_sem_fallback():
    p=_film()
    p["shots"][0]["type"]="map"
    p["shots"][0]["map"]={"kind":"country"}
    assert "F-MAPA-PROIBIDO" in {e["codigo"] for e in FILM.avaliar(p)["bloqueios"]}


def test_intencoes_geograficas_roteadas_ao_atlas_comprovado(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    p=_film();clip,proof=_prova(tmp_path,p)
    r=BR.inserir_no_filme(p,p["shots"][0]["id"],clip,proof)
    assert not D.verificar([r["shots"][0]])
    q=copy.deepcopy(r["shots"][0]);q["type"]="photo"
    assert "D-EXIGE-CARTOGRAFIA-ATLAS" in {e["codigo"] for e in D.verificar([q])}


def test_nao_inventa_timbre_gemini_ou_publicacao(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    p=_film();clip,proof=_prova(tmp_path,p)
    r=BR.inserir_no_filme(p,p["shots"][0]["id"],clip,proof)
    assert r["tipo"]=="PROVA_VISUAL_PRIVADA"
    assert "narrador" not in r or (r["narrador"].get("motor") != "edge")
    r["tipo"]="PRODUCAO"
    assert "F-VOZ-TESTE-EM-PRODUCAO" in {x["codigo"] for x in FILM.avaliar(r)["bloqueios"]}


def test_nao_exporta_quadro_escuro_na_virada_do_palco():
    original=json.loads((ROOT/"src/v4/formatos/planos/reuso/atlas_chips_v2_prova_25s.json").read_text())
    voz=json.loads((ROOT/"tests/dados/atlas_chips_v2_tts_real_run_44450584008.json").read_text())
    p=ATLAS.resolver_tempos(original,voz["palavras"],duracao_audio=voz["duracao_audio"])
    idx=next(i for i,k in enumerate(p["palco"]) if k["tipo"]=="mapa")
    assert idx>0 and p["palco"][idx-1]["tipo"]!="mapa"
    inicio=p["palco"][idx]["t"]
    with pytest.raises(ValueError,match="F-ATLAS-ENTRADA-ESCURA"):
        BR.verificar_plano(p,inicio,2.6)
    pronto=BR.verificar_plano(p,inicio+.55,2.6)
    assert pronto["palco"]=="PalcoMapa/MapLibre"
    assert pronto["rasters_ativos"]


def test_nao_aceita_trecho_que_cruza_mapa_para_outro_palco():
    p=_atlas()
    ks=p["palco"]
    ix=next(i for i,k in enumerate(ks[:-1]) if k["tipo"]=="mapa"
            and ks[i+1]["t"]-k["t"]>1.5)
    t0=float(ks[ix]["t"])
    end=float(ks[ix+1]["t"])
    with pytest.raises(ValueError,match="F-ATLAS-ATRAVESSA-BEAT"):
        BR.verificar_plano(p,t0,end-t0+0.2)


def test_documentary_map_layout_preserves_pixels_and_attribution():
    from src.v4.formatos.qa_area_segura import carregar
    p={'palco':[{'tipo':'mapa','camera':{'zoom':8}}],'rasters':[{'nome':'r'}],
       'creditos':{'caixa':[0,0,100,100],'datasets':{'s2':'credit'},'obrigatorias':['s2']},
       'camadas':[{'componente':'editorial.titleOrPayoff','caixa':{'x':0,'y':0,'w':100,'h':100},'p':{'linhas':['Title']}}]}
    old=copy.deepcopy(p)
    q=BR.layout_documental_privado(p)
    assert p==old and q['palco']==p['palco'] and q['rasters']==p['rasters']
    assert q['creditos']['datasets']==p['creditos']['datasets']
    assert q['camadas']==[] and p['camadas']
    x,y,r,b=carregar()['universal']
    a,c,w,h=q['creditos']['caixa']
    # §505 portrait credit lane intentionally outside the conservative UI
    # intersection, below the Taiwan subtitle (bottom 1410). No UI approval.
    assert [a,c,w,h]==[454,1574,583,192]
    assert c>1410 and a+w<=1080 and c+h<=1920
    assert q['creditos']['px']==21 and q['creditos']['linha']==24
    assert q['creditos']['obrigatorias']==p['creditos']['obrigatorias']
    assert q['seguro']=={'esq':x,'topo':y+240,'base':b-200,'direita':[],'dir_max':r}
    with pytest.raises(ValueError,match='ESCOPO'):
        BR.layout_documental_privado({**p,'camadas':[{'componente':'atlas.geoPin'}]})


def test_e403_stage_path_preserves_canonical_map_gate(tmp_path,monkeypatch):
    from scripts.qa_e403_atlas_coverage import staging_path,validate_delivery
    monkeypatch.chdir(tmp_path)
    clip,proof=_prova(tmp_path,_film())
    target=staging_path('kilauea_ilha_e403');target.mkdir(parents=True)
    import shutil
    shutil.copyfile(clip,target/'mapa.mp4');shutil.copyfile(proof,target/'comprovante_atlas.json')
    media={'local_source':str(target/'mapa.mp4'),'atlas_proof':str(target/'comprovante_atlas.json'),
           'expected_sha256':BR.sha256(clip)}
    validate_delivery(media)
    invalid=Path('qa_e403_atlas/mapa.mp4');invalid.parent.mkdir();shutil.copyfile(clip,invalid)
    with pytest.raises(ValueError,match='staging'):
        validate_delivery({**media,'local_source':str(invalid)})
    with pytest.raises(ValueError,match='E403-ATLAS-ID'):staging_path('../escape')
    (target/'mapa.mp4').write_bytes(b'alterado')
    with pytest.raises(ValueError,match='SHA'):validate_delivery(media)


def test_e405_focal_map_uses_authorized_staging():
    import ast
    tree=ast.parse((ROOT/'scripts/qa_e405_explicacao.py').read_text())
    node=next(n for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='MAP' for t in n.targets))
    assert isinstance(node.value,ast.Call) and isinstance(node.value.func,ast.Name) and node.value.func.id=='Path'
    path=Path(ast.literal_eval(node.value.args[0]))
    assert not path.is_absolute() and path.parts[0]=='stage_atlas' and '..' not in path.parts


def test_native_bridge_creates_nested_staging_from_clean_checkout(tmp_path):
    p=_atlas();a,d=_primeiro_intervalo(p)
    dest=tmp_path/'stage_atlas'/'e405-explain'
    assert not dest.parent.exists()
    result=BR.preparar(p,a,d,dest,tmp_path/'public')
    assert (dest/'preparo_atlas.json').is_file()
    assert result['frame_fim_inclusivo']>=result['frame_inicio']
