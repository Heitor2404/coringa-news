"""One actual 1080×1920/30 private source-bound relation via canonical ATLAS.
Only versioned Natural Earth raster and registered E425 points; zero external
acquisition, no voice, no GPU reservation, no public posting."""
from pathlib import Path
import json,subprocess,sys

def run(root):
    from scripts import qa_e409_native_commercial as M,qa_documentario_geografia_e219 as G
    from src.v4.formatos import mapa_relacao_e415 as MR,ponte_mapa_atlas as B
    root=Path(root);root.mkdir(parents=True,exist_ok=True)
    spec=next(x for x in json.loads(M.REG.read_text())["cases"] if x["id"]=="tonga_pacifico_registros")
    spec={**spec,"points":[spec["points"][0],next(x for x in spec["points"] if x["name"]=="San Diego")]}
    ch,plan,receipt=MR.planejar(spec,span=M.SPAN)
    B.jwrite(root/"planning.json",{"publish":False,"coverage_credit":False,"receipt":receipt,"plan":plan})
    old=G.MAP;G.MAP=root
    try:clip,proof=G.mapclip(ch,M.SPAN,plano_resolvido=plan,documentary_layout=True)
    finally:G.MAP=old
    q=json.loads(proof.read_text())
    if (q["video_sha256"]!=B.sha256(clip) or q["quadro_alvo"]!=[1080,1920] or
        q["quadros_decodificados"]!=150 or q["fps"]!=30 or q["publicado"] is not False):
        raise ValueError("E444-PRIVATE-PREVIEW-SHA")
    cam=q["camera_render_e444"]
    subprocess.run(["ffmpeg","-v","error","-y","-i",str(clip),"-vf","fps=2,scale=270:480,tile=5x2",
                    "-frames:v","1",str(root/"contact.jpg")],check=True,timeout=60)
    status={"publish":False,"coverage_credit":False,"human_approval":"PENDING","cost_usd":0,
            "dimensions":[1080,1920],"duration_s":5,"frames":150,"video_sha256":q["video_sha256"],
            "mode":cam["mode"],"pitch_max":cam["max_pitch"],"bearing_max":cam["max_abs_bearing"],
            "video":str(clip),"receipt":str(proof),"factual_approval":False}
    B.jwrite(root/"status.json",status);print("E444_PREVIEW",json.dumps(status),flush=True)
    return status

if __name__=="__main__":run(sys.argv[1])
