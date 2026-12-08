"""Read-only recovery proof for interrupted private validation 47411428965.
No origin media, provider calls, settlement, release creation or production.
"""
import hashlib, json, os, re, sys
from pathlib import Path
from urllib.parse import urlsplit
import requests
from scripts import cofre_release_resiliente as C
from src.v4.checkpoint_incremental_e405 import ObjetosPersistentes
from src.v4.aquisicao_dirigida_e405 import PersistenciaAquisicao

SOURCE_RUN=47411428965
SOURCE_SHA='458da2e38cde'
RELEASES={'jubartes':469641441,'hidro_reversivel':469641641,'estuario':469641868}

def read(path):
    return json.loads(path.read_text(encoding='utf8'))

class CofreBloqueado(Exception):
    """Propagates through the manifest reader; never treat a 403 as corruption."""
    def __init__(self, response):
        self.status=response.status_code
        self.headers={k:response.headers.get(k) for k in ('X-RateLimit-Limit','X-RateLimit-Remaining','X-RateLimit-Reset','X-RateLimit-Resource','Retry-After') if response.headers.get(k) is not None}
        super().__init__('COFRE_HTTP_'+str(self.status))

class LeituraExata:
    def __init__(self):
        self.session=requests.Session()
        self.session.headers.update({'Authorization':'Bearer '+os.environ['GH_TOKEN'],'Accept':'application/vnd.github+json','X-GitHub-Api-Version':'2022-11-28'})
    def response(self,path,*,accept=None,stream=False):
        r=self.session.get('https://api.github.com'+path,headers={'Accept':accept} if accept else {},allow_redirects=False,timeout=(10,60),stream=stream)
        if r.status_code in (403,429):
            try:raise CofreBloqueado(r)
            finally:r.close()
        return r
    def get(self,path):
        with self.response(path) as r:
            if r.status_code!=200:raise ValueError('COFRE_HTTP_'+str(r.status_code))
            return r.json()
    def asset(self,a,destino):
        path=f'/repos/{C.REPO}/releases/assets/{a["id"]}'
        with self.response(path,accept='application/octet-stream',stream=True) as r:
            if r.status_code in (301,302,303,307,308):
                url=r.headers.get('Location','')
                u=urlsplit(url)
                if u.scheme!='https' or u.hostname not in ('release-assets.githubusercontent.com','objects.githubusercontent.com','github-releases.githubusercontent.com') or u.username or u.password or u.port not in (None,443):
                    raise ValueError('COFRE_REDIRECT_INVALIDO')
                # The temporary signed asset URL must never receive our credential.
                with requests.get(url,stream=True,allow_redirects=False,timeout=(10,120)) as download:
                    if download.status_code in (403,429):raise CofreBloqueado(download)
                    self.write(download,a,destino)
            else:self.write(r,a,destino)
    @staticmethod
    def write(r,a,destino):
        if r.status_code!=200:raise ValueError('COFRE_ASSET_HTTP_'+str(r.status_code))
        digest=a.get('digest','')
        if not re.fullmatch('sha256:[0-9a-f]{64}',digest) or type(a.get('size')) is not int or a['size']<=0:raise ValueError('COFRE_ASSET_METADATA')
        destino=Path(destino);tmp=destino.with_name(destino.name+'.parcial')
        h=hashlib.sha256();n=0
        try:
            with tmp.open('wb') as f:
                for b in r.iter_content(1024*1024):
                    n+=len(b)
                    if n>a['size']:raise ValueError('COFRE_ASSET_TAMANHO')
                    h.update(b);f.write(b)
            if n!=a['size'] or 'sha256:'+h.hexdigest()!=digest:raise ValueError('COFRE_ASSET_SHA')
            os.replace(tmp,destino)
        finally:tmp.unlink(missing_ok=True)

class TransporteHistorico:
    def __init__(self,client,rel,tag):
        if rel.get('draft') is not True or rel.get('tag_name')!=tag:raise ValueError('COFRE_RECUPERACAO_ESCOPO')
        self.client=client;self.assets={}
        for page in range(1,101):
            batch=client.get(f'/repos/{C.REPO}/releases/{rel["id"]}/assets?per_page=100&page={page}')
            if not isinstance(batch,list):raise ValueError('COFRE_ASSETS_INVALIDOS')
            for a in batch:
                name=a.get('name')
                if not isinstance(name,str) or name in self.assets or type(a.get('id')) is not int:raise ValueError('COFRE_ASSET_DUPLICADO')
                self.assets[name]=a
            if len(batch)<100:break
        else:raise ValueError('COFRE_PAGINACAO')
    def listar(self):return sorted(self.assets)
    def existe(self,nome):return nome in self.assets
    def baixar(self,nome,destino):
        self.client.asset(self.assets[nome],destino)
        return Path(destino)
    def enviar(self,*args):raise ValueError('COFRE_SOMENTE_LEITURA')


def diagnostico_central():
    """Read only the exact report objects; no video, providers or production."""
    root=Path('qa_e405_cofre_recuperado').resolve()
    root.mkdir(parents=True,exist_ok=True)
    client=LeituraExata()
    meta=client.get('/repos/'+C.REPO)
    if meta.get('private') is not True or meta.get('id')!=1454059520:
        raise ValueError('COFRE_PRIVADO_NAO_CONFIRMADO')
    rid=472959262
    tag='review-objetos-e405-rota-jubartes-47930527034-0f61f1e1d3e4'
    rel=client.get(f'/repos/{C.REPO}/releases/{rid}')
    if rel.get('id')!=rid:raise ValueError('COFRE_RECUPERACAO_ESCOPO')
    t=TransporteHistorico(client,rel,tag)
    # Resolve latest versions by scanning manifests only. Do not restore their media.
    o=ObjetosPersistentes(t,raiz=root,limites=[root/'stage_documental/e254'])
    if o.invalidos:raise ValueError('MANIFESTOS_INVALIDOS')
    names={'revisao.json','diretor-aquisicao-e405.json','diagnostico-editorial-e405.json','operacao.json','reserva-aquisicao-medicao.json','progresso.json'}
    selected={k:v for k,v in o.mapa.items() if Path(k).name in names and k.startswith('stage_documental/e254/')}
    if not any(Path(k).name=='revisao.json' for k in selected):
        raise ValueError('RELATORIO_FINAL_AUSENTE')
    o._carregar=lambda: selected
    o.mapa=selected
    o.restaurar(root)
    docs={Path(k).name:read(root/k) for k in selected}
    report=docs['revisao.json']
    if report.get('publish') is not False or docs.get('operacao.json',{}).get('case_id')!='jubartes':
        raise ValueError('RELATORIO_ESCOPO')
    science='eae9bbea4656'
    def compact(c):
        a=c.get('aquisicao') or {};d=c.get('decisao') or {};w=c.get('selecao_janela') or {}
        return {'id':c.get('source_id'),'sha':str(a.get('sha256') or c.get('sha256') or '')[:16],
                'estado':d.get('estado'),'motivo':str(d.get('motivo') or '')[:240],
                'janela':{k:v for k,v in w.items() if k in ('inicio_s','fim_s','duracao_s','estado','revisao_id')},
                'janelas':[{'inicio':(j.get('pacote') or {}).get('inicio_s'),'estado':(j.get('decisao') or {}).get('estado'),
                            'motivo':str((j.get('decisao') or {}).get('motivo') or '')[:180]}
                           for j in (c.get('janelas') or []) if isinstance(j,dict)][:24]}
    rows=[];scientific=[]
    for row in report.get('cobertura',[]):
        nid=row.get('necessidade_id');cands=[c for r in row.get('rodadas',[]) for c in r.get('pesquisa',{}).get('candidatos',[]) if isinstance(c,dict)]
        opts=[compact(c) for c in cands if (c.get('decisao') or {}).get('estado')=='PERTINENTE_PRIVADO']
        hits=[compact(c) for c in cands if science in str(c.get('source_id','')) or science in str((c.get('aquisicao') or {}).get('sha256','')) or science in str(c.get('sha_catalogo','')) or '17889131' in str(c.get('source_id',''))]
        if hits:scientific.append({'need':nid,'candidatos':hits})
        rows.append({'need':nid,'estado':row.get('estado'),'total':len(cands),'pertinentes':len(opts),'opcoes':opts[:12] if nid in ('n3_1','n3_2','n4_1') else []})
    director=report.get('diretor_aquisicao') or {}
    full=docs.get('diretor-aquisicao-e405.json') or {}
    result={'status':'DIAGNOSTICO_PRIVADO','publish':False,'source_run':47930527034,
            'relatorios':list(selected),'cobertura':rows,'cientifico':scientific,
            'parada':director.get('parada'),'contadores':director.get('contadores'),
            'plano_global':director.get('plano_global'),'deficit_temporal':director.get('deficit_temporal_estimado_s'),
            'consumo':(report.get('cobertura_documentario') or {}).get('consumo'),
            'visao':report.get('visao_chamadas_logicas'),'provedor_interrompido':report.get('provedor_interrompido'),
            'medicao':docs.get('reserva-aquisicao-medicao.json'),
            'diretor_campos':list(full),'editorial_campos':list(docs.get('diagnostico-editorial-e405.json') or {})}
    (root/'diagnostico.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
    print('DIAGNOSTICO_CENTRAL',json.dumps(result,ensure_ascii=False),flush=True)

def main():
    args=sys.argv[1:]
    if args==['--diagnostico-central']:
        return diagnostico_central()
    if args not in ([],['--latest-jubartes']):raise ValueError('E405-RECUPERACAO-ESCOPO')
    latest=bool(args)
    source_run,source_sha,releases=(47424519815,'5c79aed3c693',{'jubartes':469718786}) if latest else (SOURCE_RUN,SOURCE_SHA,RELEASES)
    root=Path('qa_e405_cofre_recuperado').resolve()
    root.mkdir(parents=True,exist_ok=True)
    result={'publish':False,'production_release':False,'source_run':source_run,'cases':[]}
    def save():
        (root/'diagnostico.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
    client=LeituraExata()
    try:
        meta=client.get('/repos/'+C.REPO)
        if meta.get('private') is not True or meta.get('id')!=1454059520:raise ValueError('COFRE_PRIVADO_NAO_CONFIRMADO')
    except CofreBloqueado as exc:
        result['status']='PARADA_SEGURA_LIMITE_GITHUB';result['http']=exc.status;result['limite']=exc.headers
        save();print(json.dumps({'status':result['status'],'http':exc.status,'limite':exc.headers}),flush=True)
        raise SystemExit(1)
    for case,rid in releases.items():
        slug=case.replace('_','-')
        tag=f'review-objetos-e405-rota-{slug}-{source_run}-{source_sha}'
        row={'case':case,'release_id':rid,'tag':tag,'status':'PENDENTE'}
        result['cases'].append(row);save()
        try:
            limit=client.get('/rate_limit')['resources']['core']
            row['rate_remaining_before']=limit['remaining'];row['rate_reset']=limit['reset']
            if limit['remaining']<(800 if latest else 400):
                row['status']='PARADA_SEGURA_LIMITE_GITHUB';save();break
            rel=client.get(f'/repos/{C.REPO}/releases/{rid}')
            if rel.get('id')!=rid or rel.get('draft') is not True or rel.get('tag_name')!=tag:
                raise ValueError('COFRE_RECUPERACAO_ESCOPO')
            t=TransporteHistorico(client,rel,tag)
            row['assets']=len(t.assets)
            dest=root/case
            stage=dest/'stage_documental/e254'
            o=ObjetosPersistentes(t,raiz=dest,limites=[stage])
            o.restaurar(dest)
            row['arquivos_verificados']=len(o.mapa)
            row['manifestos_invalidos']=list(dict.fromkeys(o.invalidos))
            op=read(stage/'operacao.json')
            if op.get('case_id')!=case or op.get('publish') is not False:raise ValueError('COFRE_RECUPERACAO_OPERACAO')
            p=stage/PersistenciaAquisicao.DIR
            journal=read(p/'progresso.json') if (p/'progresso.json').is_file() else {}
            if journal and (journal.get('schema')!=PersistenciaAquisicao.SCHEMA or journal.get('publicar') is not False):
                raise ValueError('COFRE_RECUPERACAO_DIARIO')
            reviews=list(journal.get('concluidas',{}).values())
            row['revisoes_concluidas']=len(reviews)
            row['revisoes_aprovadas']=sum(x.get('estado')=='PERTINENTE_PRIVADO' for x in reviews)
            row['pacotes']=sum((d/'index.json').is_file() for d in (p/'pacotes').glob('*'))
            row['recibo_final_presente']=(stage/'reserva-aquisicao.json').is_file()
            row['medicao_final_presente']=(stage/'reserva-aquisicao-medicao.json').is_file()
            row['estado_descoberta_preservado']=(p/'estado-descoberta.json').is_file()
            row['status']='RECUPERADO' if not row['manifestos_invalidos'] else 'RECUPERADO_PARCIAL'
        except CofreBloqueado as exc:
            row['status']='PARADA_SEGURA_LIMITE_GITHUB';row['http']=exc.status;row['limite']=exc.headers
            save();print(json.dumps(row,ensure_ascii=False),flush=True);break
        except Exception as exc:
            row['status']='BLOQUEADO';row['erro']=type(exc).__name__+': '+(str(exc)[:200] if isinstance(exc,ValueError) else 'Falha de leitura')
        save()
        print(json.dumps(row,ensure_ascii=False),flush=True)
    if len(result['cases'])!=len(releases) or any(x['status']!='RECUPERADO' for x in result['cases']):
        raise SystemExit(1)

if __name__=='__main__':main()
