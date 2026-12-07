"""Reuse the exact verified scientific original in the existing library.
No origin requests, no visual approval, no new provider or production cost."""
import hashlib,json,shutil,zipfile
from pathlib import Path
from scripts.qa_recuperar_cofre_e405 import LeituraExata,TransporteHistorico,C
from src.v3.biblioteca import Biblioteca
from src.v3 import pacote_biblioteca as PB
from src.v4 import fontes_cientificas as FC
from src.v4.formatos import ponte_cobertura_filme as PF,filme_editorial as FE,reuso_documental as RE
from scripts.qa_documentario_geografia_e219 import probe,frame

RELEASE=472887553
TAG='review-institucional-e405-47918062168-1'
SHA='eae9bbea46565956148ce219ca8e139381471163b553f229cc4a2f4552f5318c'
MD5='574eff80a1c09fc86ce596e682729f09'
ASSETS={'scientific-17889131.mp4':847368730,'scientific-17889131.json':847368731,'summary.json':847368732}

def main():
    root=Path('qa_cientifico_reuso');root.mkdir(exist_ok=False)
    raw=root/'originais';raw.mkdir()
    client=LeituraExata()
    meta=client.get('/repos/'+C.REPO)
    if meta.get('private') is not True or meta.get('id')!=1454059520:raise ValueError('COFRE_PRIVADO')
    rel=client.get(f'/repos/{C.REPO}/releases/{RELEASE}')
    if rel.get('id')!=RELEASE:raise ValueError('COFRE_RELEASE')
    t=TransporteHistorico(client,rel,TAG)
    for name,ident in ASSETS.items():
        if t.assets[name]['id']!=ident:raise ValueError('COFRE_IDENTIDADE')
        t.baixar(name,raw/name)
    p=raw/'scientific-17889131.mp4'
    r=json.loads((raw/'scientific-17889131.json').read_text())
    s=json.loads((raw/'summary.json').read_text())
    if s.get('publish') is not False or s.get('coverage_credit') is not False or r.get('publish') is not False or r.get('coverage_credit') is not False or r.get('rights')!='INDIVIDUAL_REVIEW_REQUIRED':raise ValueError('RECIBO_PRIVADO')
    a=s['results'][0]['acquisition']
    with p.open('rb') as f:md5=hashlib.file_digest(f,'md5').hexdigest()
    if r.get('file_id')!=17889131 or r.get('article_id')!=9938075 or r.get('md5')!=MD5 or md5!=MD5 or PB.sha(p)!=SHA or a.get('sha256')!=SHA or r.get('bytes')!=p.stat().st_size or a.get('decode') is not True:raise ValueError('RECIBO_BYTES')
    lic=FC.LICENSES[r['license_url']];page='https://doi.org/'+r['doi'];credit=', '.join(r['authors'])+' ('+lic+')'
    receipt={'provedor':'figshare','article_id':r['article_id'],'file_id':r['file_id'],'doi':r['doi'],'file_name':r['name'],'authors':r['authors'],'licenca_url':r['license_url'],'metadata_sha256':r['metadata_sha256'],'md5_declarado':MD5,'bytes':r['bytes'],'direitos':'PENDENTE_AUDITORIA_INDIVIDUAL'}
    c={'fonte':'figshare','source_id':'9938075:17889131','tipo':'video','titulo':r['title'],'descricao':r['description'],'pagina':page,'url':r['url'],'licenca':lic,'credito':credit,'direitos':'DECLARACAO_INDIVIDUAL_PENDENTE_AUDITORIA','recibo_cientifico':receipt,'publicar':False}
    FC.receipt_choices(c)
    w,h,dur=probe(p)
    if (w,h)!=(1920,1080) or abs(dur-a['duration_s'])>.1:raise ValueError('COFRE_VIDEO')
    acquisition={'width':w,'height':h,'duration_s':dur,'sha256':SHA,'bytes':p.stat().st_size,'url_adquirida':c['url'],'status':'BYTES_VERIFIED_SEMANTICS_PENDING'}
    if not FE.recibo_documental_valido(PF.licenca_documental(c,acquisition) or {}):raise ValueError('PONTE_DIREITOS')
    lib=Biblioteca(db=root/'catalogo.sqlite3',armazem=root/'biblioteca')
    saved=lib.ingerir(p,{'titulo':c['titulo'],'desc':c['descricao'],'url':c['url'],'pagina':page,'fonte':'figshare','wh':[w,h],'licenca_prova':'CC BY declarada; revisao individual pendente'})
    mid=saved['id'];key='documental:recibo:'+hashlib.sha256(page.encode()).hexdigest()
    record={'publicar':False,'direitos_aprovados':False,'aquisicao':acquisition,'fonte':'figshare','pagina':page,'licenca_declarada':lic,'credito_declarado':credit,'recibos':{'recibo_cientifico':receipt}}
    lib.gravar_analise(SHA,key,record,origem='E258')
    lib.exportar_manifesto(root/'manifesto-revisoes.jsonl')
    package=root/'pacote';PB.exportar(lib,[mid],package,incluir_analises_privadas=True)
    lib.fechar()
    restored,report=PB.restaurar(package,db=root/'restaurado.sqlite3',armazem=root/'restaurado',restaurar_analises_privadas=True)
    local={'fonte':'biblioteca_v3','source_id':mid,'tipo':'video','sha_catalogo':SHA,'publicar':False,'pagina':page,'licenca':lic,'credito':credit,'recibo_restaurado':restored.analise(SHA,key)}
    meta,im,source=RE.amostra(restored,local,probe=probe,frame=frame)
    if not FE.recibo_documental_valido(PF.licenca_documental(local,meta) or {}) or PB.sha(source)!=SHA:raise ValueError('REUSO_CANONICO')
    restored.fechar()
    # Evidence samples only: times and exact hashes, no assumed action.
    windows=[]
    for start in range(0,int(dur)-4,4):
        for offset in (0,1.9,3.42):
            ts=round(start+offset,3)
            im=frame(source,ts,width=768).convert('RGB')
            dest=root/f'frame-{len(windows):03d}.jpg'
            im.save(dest,quality=88)
            windows.append({'timestamp_s':ts,'sha256':PB.sha(dest)})
    with zipfile.ZipFile(root/(mid+'.zip'),'w',compression=zipfile.ZIP_STORED) as z:
        for f in sorted(package.iterdir()):z.write(f,f.name)
    with zipfile.ZipFile(root/'amostras.zip','w',compression=zipfile.ZIP_STORED) as z:
        for f in sorted(root.glob('frame-*.jpg')):z.write(f,f.name)
    (root/'summary.json').write_text(json.dumps({'publish':False,'coverage_credit':False,'rights_approved':False,'origin_requests':0,'source_release':RELEASE,'sha256':SHA,'id':mid,'restoration':report,'duration_s':dur,'width':w,'height':h,'samples':windows,'status':'CANONICAL_PRIVATE_REUSE_PENDING_VISUAL_REVIEW'},ensure_ascii=False,indent=2))
    print('E405 SCIENTIFIC PRIVATE REUSE',mid,'samples',len(windows),'origin_requests',0,flush=True)
if __name__=='__main__':main()
