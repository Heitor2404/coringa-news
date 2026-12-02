"""Inspect already archived, exact private artifacts, without regeneration."""
import json,hashlib,os,subprocess
from pathlib import Path
from scripts import espelhar_revisao_cofre as M
ASSETS=[
 ('e405-local-review-respiracao-46888292198-1','respiracao-report',{'revisao.json':'efae9eaf51771d8a26f57fc21dfd223304b0b7d1454573b40d23faaa4456e950'}),
 ('e405-relief-46888292198-1','relevo',{'mapa.mp4':'a7d89cdcdc2c5e0d500a437123153c5834007b1bacb75c950cb8adc453a8e30a','comprovante_atlas.json':'bf739f9af36a2c8721fcdf04bb78c14e19c971cd9521419cf403076543e4d457','delivery.json':'814f61b4509e1eafbc119afc9e312511b9f1fa9ee8e7b6bc035f8e9720fa01a7'}),
 ('e405-novo-estuario-n3-3-46819895285-1','estuario',{'candidato.mp4':'504eef205cbc049d845af72e01cc2e45fa2a77857c9384a7d1a929426aa0c06d','proof.json':'56748f72e466dc56000b43cb76fb9c05118b20681d817cc45610e1d2f2fb747c','candidato.props.json':'ddc5742ee5257c2876b5c0005db1bb94ec3786baec4813b6a4d834290d7dc0e5'}),
 ('e405-novo-hidro-reversivel-n2-2-46819895285-1','hidro',{'candidato.mp4':'d54464ecb04cf300fc9895cb1fd78d9604e632de58a01ea5f63f82b8fcdc7690','proof.json':'cd773d1a5c8f843bb32435f1d5c55dc260a3f1810e0a4cfa48bf57e2be4b2e16','candidato.props.json':'d30601bb34051c4742cd68b9377fb9b3bfa997b90ab4d5b3482e9e7f6a2e7ec4'}),
 ('e405-novo-respiracao-n4-1-46819895285-1','respiracao',{'candidato.mp4':'3ed7def10895ae98194fe942ee9f219cc4cdb83a3cf5997db967ad230f0d47e5','proof.json':'17f108ab4a657cd0164c858f85e6eabbb638347dbbe5681c35774eff55a937aa','candidato.props.json':'e1882b46edd62fe4a7f2de6ec65b847a5eb32ee7baab895e3a27cf3f96b108f5'}),
]
def main():
    if os.getenv('GITHUB_REF')!='refs/heads/atlas-direcao-visual-20261118':raise ValueError('E405-MIRROR-BRANCH')
    call=M.checked_api(os.environ['GH_TOKEN'])
    from scripts.portao_validacao_privada_e405 import ROOT
    hold=json.loads((ROOT/'docs/arquitetura/PORTAO_CONSOLIDACAO_E405.json').read_text())
    if hold['publication_allowed'] is not False or hold['production_hold'] is not True:raise ValueError('E405-MIRROR-PRIVATE')
    for folder,slug,assets in ASSETS:
        tag='review-'+folder
        draft=json.loads(subprocess.check_output(['gh','release','view',tag,'--repo',M.REPO,'--json','isDraft'],timeout=60))
        if draft['isDraft'] is not True:raise ValueError('E405-MIRROR-DRAFT')
        root=Path('qa_existing_proofs')/slug;root.mkdir(parents=True,exist_ok=True)
        paths=[]
        for name,sha in assets.items():
            subprocess.run(['gh','release','download',tag,'--repo',M.REPO,'--pattern',name,'--dir',str(root)],check=True,timeout=120)
            p=root/name
            if hashlib.sha256(p.read_bytes()).hexdigest()!=sha:raise ValueError('E405-MIRROR-SHA')
            paths.append(p)
        if slug=='respiracao-report':
            r=json.loads((root/'revisao.json').read_text())
            if r['publish'] is not False or r['case']['id']!='respiracao' or not r['modo_revisar_acervo']:raise ValueError('E405-MIRROR-REPORT')
            needs={n['id']:n for n in r['triagem']};rows=[]
            for q in r['cobertura']:
                i=q['necessidade_id'];n=needs[i]
                rows.append({'id':i,'mostrar':n['mostrar'],'necessidade':n['necessidade'],'estado':q['estado'],'diagnostico':q.get('diagnostico'),'encaminhamento':q.get('encaminhamento')})
            compact={'publish':False,'source_report_sha256':assets['revisao.json'],'rows':rows,'consumption':r['cobertura_documentario']['consumo'],'reused':r['reusos_analises']}
            p=root/'lacunas.json';p.write_text(json.dumps(compact,ensure_ascii=False,indent=2));paths.append(p)
            print('E405 RESP GAPS',json.dumps([{'id':x['id'],'estado':x['estado'],'parada':(x['diagnostico'] or {}).get('parada')} for x in rows],ensure_ascii=False),flush=True)
        files,entries=M.collect(paths)
        M.publish(files,entries,'e405-inspect-'+slug+'-'+os.environ['GITHUB_RUN_ID']+'-'+os.environ['GITHUB_RUN_ATTEMPT'],call)
if __name__=='__main__':main()
