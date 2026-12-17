"""Independent CPU-only challenge of real E432 clips. No factual credit."""
import hashlib,json,sys
from pathlib import Path


def main(folder,model):
    from scripts.e432_animar import discover
    from scripts.e426_modelo_local import Local,identidade
    from scripts.e426_animacao import REGRAS
    from scripts.animacoes_externas_e406 import inspect
    from scripts.media_contract_e418 import verify
    import io
    from PIL import Image
    folder=Path(folder)
    cases=json.loads(Path('benchmarks/e426/gabarito.json').read_text())
    report={'model':identidade(model),'publish':False,'coverage_credit':False,'rows':[]}
    with Local(model,folder/'server.log',ctx=8192) as engine:
        def ask(prompt,images):
            small=[]
            for data in images:
                with Image.open(io.BytesIO(data)) as im:
                    im.thumbnail((450,800))
                    dst=io.BytesIO();im.save(dst,'JPEG',quality=94)
                    small.append(dst.getvalue())
            return engine(small,prompt+' Evaluate only the visible diagram. Describe the actual direction and visible endpoints. Omit focus.',REGRAS,max_tokens=460)
        for case in cases:
            if case['pauta']!='hidro' or case['necessidade'] not in ('n2_2','n4_2'):continue
            need={**case['need'],'id':case['necessidade']}
            unit=dict(text=case['fala'],source='Obrigação do roteiro em revisão. Sem autorização factual.')
            c,=discover(need,unit)
            mode=c['mode']
            clip=folder/f'mode{mode}.mp4'
            media=verify(clip,168)
            proof,=(folder/str(mode)).glob('portrait-*.json')
            original=json.loads(proof.read_text())
            if (original['media']['video_sha256']!=media['video_sha256'] or original['sha256']!=c['sha256']
                or original['mode']!=mode or original['publish'] is not False):raise ValueError('E434_BINDING')
            result=inspect(need,unit,c,clip,168,ask)
            report['rows'].append(result)
            (folder/'diagnostico.json').write_text(json.dumps(report,indent=2,ensure_ascii=False))
            print('E434_DIAGNOSTICO',case['necessidade'],result['status'],result['rules'],result['observation'],flush=True)
    if len(report['rows'])!=2:raise ValueError('E434_MISSING_MODES')


if __name__=='__main__':main(*sys.argv[1:])
