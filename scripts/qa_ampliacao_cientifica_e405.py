"""Acquire other authenticated supplementary films, not the already acquired S4.
One collection metadata traversal; each successful file gets a canonical private
checkpoint, no visual credit, no paid vision, no production."""
import hashlib,json,zipfile
from pathlib import Path
from scripts.qa_download_institucional_e405 import scientific_candidates,scientific_download
from src.v4.aquisicao_documental import Transporte
from src.v4 import fontes_cientificas as FC
from src.v4.formatos import ponte_cobertura_filme as PF,filme_editorial as FE
from src.v3.biblioteca import Biblioteca
from src.v3 import pacote_biblioteca as PB

def main():
    root=Path('qa_cientifico_ampliacao');root.mkdir(exist_ok=False)
    t=Transporte(max_http=60,max_bytes=650_000_000,max_elapsed=600,max_wait=15)
    report={'publish':False,'coverage_credit':False,'rights_approved':False,'collection_id':4687511,'results':[],'excluded_file_ids':[17889131,17889128]}
    lib=Biblioteca(db=root/'catalogo.sqlite3',armazem=root/'biblioteca')
    saved_ids=set()
    try:
        for r in scientific_candidates(4687511,t):
            if r['file_id'] in report['excluded_file_ids']:continue
            row={k:r[k] for k in ('article_id','file_id','title','bytes','doi','license_url')}
            report['results'].append(row)
            p=root/f"scientific-{r['file_id']}.mp4"
            try:
                a=scientific_download(r,t,p)
                h=a['sha256']
                if h in ('eae9bbea46565956148ce219ca8e139381471163b553f229cc4a2f4552f5318c','1018a9c1e3a208b23b501b7075966edad69a93cffe42550be984ce0002bfa854') or h in saved_ids:raise ValueError('ORIGINAL_REPETIDO')
                lic=FC.LICENSES[r['license_url']];page='https://doi.org/'+r['doi'];credit=', '.join(r['authors'])+' ('+lic+')'
                receipt={'provedor':'figshare','article_id':r['article_id'],'file_id':r['file_id'],'doi':r['doi'],'file_name':r['name'],'authors':r['authors'],'licenca_url':r['license_url'],'metadata_sha256':r['metadata_sha256'],'md5_declarado':r['md5'],'bytes':r['bytes'],'direitos':'PENDENTE_AUDITORIA_INDIVIDUAL'}
                c={'fonte':'figshare','source_id':f"{r['article_id']}:{r['file_id']}",'tipo':'video','titulo':r['title'],'descricao':r['description'],'pagina':page,'url':r['url'],'licenca':lic,'credito':credit,'direitos':'DECLARACAO_INDIVIDUAL_PENDENTE_AUDITORIA','recibo_cientifico':receipt,'publicar':False}
                FC.receipt_choices(c)
                acquisition={'width':a['width'],'height':a['height'],'duration_s':a['duration_s'],'sha256':h,'bytes':a['bytes'],'url_adquirida':c['url'],'status':'BYTES_VERIFIED_SEMANTICS_PENDING'}
                if not FE.recibo_documental_valido(PF.licenca_documental(c,acquisition) or {}):raise ValueError('PONTE_DIREITOS')
                saved=lib.ingerir(p,{'titulo':c['titulo'],'desc':c['descricao'],'url':c['url'],'pagina':page,'fonte':'figshare','wh':[a['width'],a['height']],'licenca_prova':'CC declarada; revisao individual pendente'})
                mid=saved['id'];key='documental:recibo:'+hashlib.sha256(page.encode()).hexdigest()
                lib.gravar_analise(h,key,{'publicar':False,'direitos_aprovados':False,'aquisicao':acquisition,'fonte':'figshare','pagina':page,'licenca_declarada':lic,'credito_declarado':credit,'recibos':{'recibo_cientifico':receipt}},origem='E258')
                package=root/mid;PB.exportar(lib,[mid],package,incluir_analises_privadas=True)
                z=root/(mid+'.zip')
                with zipfile.ZipFile(z,'w',compression=zipfile.ZIP_STORED) as zp:
                    for obj in sorted(package.iterdir()):zp.write(obj,obj.name)
                saved_ids.add(h)
                row.update(status='BYTES_VERIFIED_INDIVIDUAL_REVIEW_PENDING',sha256=h,duration_s=a['duration_s'],width=a['width'],height=a['height'],package=z.name,package_sha256=PB.sha(z))
            except Exception as exc:
                row.update(status='BLOCKED',error_type=type(exc).__name__,reason=str(exc) if str(exc) in ('ORIGINAL_REPETIDO','PONTE_DIREITOS','SCIENTIFIC_CHECKSUM','SCIENTIFIC_QUALITY','SCIENTIFIC_RECEIPT') else 'ACQUISITION_OR_CHECKPOINT_BLOCKED')
            finally:p.unlink(missing_ok=True)
        lib.exportar_manifesto(root/'manifesto-revisoes.jsonl')
    finally:
        lib.fechar()
        report['transport']=t.resumo()
        report['verified_files']=len(saved_ids)
        (root/'summary.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
        print('E405 ACERVO CIENTIFICO AMPLIADO',json.dumps(report,ensure_ascii=False),flush=True)
    if not saved_ids:raise SystemExit('NENHUM_NOVO_ORIGINAL_VERIFICADO')
if __name__=='__main__':main()
