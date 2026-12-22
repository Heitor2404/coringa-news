"""E413 — fluxo único e retomável: revisões reais -> mapas -> planejador -> expansões -> MP4 1080x1920.

CPU, sem IA, sem voz, sem publicação, US$ 0. Cada etapa tem cache por conteúdo; refazer só o
que mudou. Pedidos de expansão saem prontos para visual_recovery_jobs, mas NÃO são enviados.
  python -m scripts.e413_consolidar <pasta com revisao.json e originais/> <saida> [--store S] [--sem-render]
"""
import argparse,hashlib,json,os,re,shutil,time
from pathlib import Path

CACHE=Path('stage_atlas/e413-cache')

def ler(p):return json.loads(Path(p).read_text())
def gravar(p,x):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True);t=p.with_suffix('.tmp');t.write_text(json.dumps(x,ensure_ascii=False,indent=1,default=str));os.replace(t,p)

def religar(root,destino):
    """Pacote do cofre -> caminhos locais reais; o SHA de cada original continua conferido pelo planejador."""
    root=Path(root).resolve().relative_to(Path.cwd().resolve());t=(root/'revisao.json').read_text()
    for l in sorted(set(re.findall(r'"local_source": *"([^"]+)"',t)),key=len,reverse=True):
        f=root/'originais'/Path(l).name
        if f.is_file():t=t.replace(json.dumps(l),json.dumps(str(f)))
    destino=Path(destino);destino.mkdir(parents=True,exist_ok=True);(destino/'revisao.json').write_text(t)
    for n in ('strict-capacity.json',):
        if (root/n).is_file():shutil.copyfile(root/n,destino/n)
    return json.loads(t)

REGISTRO=Path('benchmarks/e409/localizadores_comerciais_20261214.json')

def mapa_amplo(n,m,root,op):
    """Área ampla (país, oceano, antimeridiano): base Natural Earth do repositório, sem rede.
    Pontos do cadastro verificado ou, na falta, o ponto já revisado do próprio brief."""
    from scripts import qa_e409_native_commercial as C,qa_documentario_geografia_e219 as G
    from src.v4.formatos import ponte_mapa_atlas as B
    reg=next((x for x in ler(REGISTRO)['cases'] if x['case']==m['case_id'] and x['need']==n['id']),None) if REGISTRO.is_file() else None
    q=m['atlas'];specs=[reg] if reg else [];erros=[];span=min(C.SPAN,m['duration_s'])   # 5 s: duração que o fiscal ATLAS aceita nesta rota
    pontos=reg['points'] if reg else [{'name':q['label'],'lat':q['lonlat'][1],'lon':q['lonlat'][0],'source':m['fonte_localizacao']}]
    specs+=[{'raster':r,'points':pontos} for r in ('ne2_mundo','ne2_pacifico') if not reg or r!=reg['raster']]
    from src.v4.formatos import mapa_relacao_e415 as MR
    if len(pontos)>1:
        destinos=[x for x in pontos[1:] if 'offshore' not in str(x.get('scope'))] or pontos[1:]
        specs=[{'raster':s['raster'],'points':[pontos[0],d],'relacao':True} for s in specs for d in destinos]+specs
    for spec in specs:
        try:ch,p,recibo=(MR.planejar if spec.get('relacao') else C.plan)(spec,span=span)
        except (ValueError,KeyError,FileNotFoundError) as e:erros.append(str(e)[:120]);continue
        dest=Path('stage_atlas/e413-amplo')/m['case_id']/n['id'];dest.mkdir(parents=True,exist_ok=True);antes=G.MAP;G.MAP=dest
        try:clip,prova=G.mapclip(ch,span,plano_resolvido=p,documentary_layout=True)
        finally:G.MAP=antes
        gravar(dest/'planejamento.json',{'publish':False,'case':m['case_id'],'need':n['id'],'receipt':recibo})
        return {'local_source':str(clip),'atlas_proof':str(prova)}
    raise ValueError('E413-MAPA-AMPLO '+str(erros))

def precisa_mapa_amplo(m):
    """A rota multiescala recusa área ampla ("usar mapa normal"); aqui a recusa vira rota."""
    from scripts import qa_atlas_multiscale as Q
    try:Q.escalas(m['atlas']['roi'],m.get('delta',1.6),fonte_continua=m.get('fonte_continua') is True,max_tile_zoom=(m.get('facility_detail') or {}).get('max_tile_zoom',12))
    except ValueError as e:
        if m.get('objective')!='localizacao' or not any(k in str(e) for k in ('GEO-ESCALA','GEO-COBERTURA','GEO-ROI','GEO-ORCAMENTO')):raise
        return True
    return False

def produzir_mapa(n,m,root,op,transporte):
    from scripts import entregas_integral_e405 as E
    from src.v4.formatos.geometria_registrada_e426 import match
    if match(n,m):return E.map_render(n,m,root,None)
    from src.v4.formatos.escala_cartografica_e409 import aproximar
    if not precisa_mapa_amplo(aproximar(m) if transporte else m) and transporte is None:raise ValueError('E413-MAPA-SEM-REDE')
    return E.map_render(n,m,root,transporte() if transporte else None)

def mapas(report,*,transporte=None,produtor=None,geo_temporal=None):
    """Mapas já revisados no brief, com reuso pela revisão geográfica exata."""
    from scripts import entregas_integral_e405 as E
    from src.v4.formatos import ponte_mapa_atlas as B
    if not report['case'].get('atlas_reviews') and not geo_temporal:return {},[]
    def com_cache(n,m,root,op):
        # Registered geometry owns its whole authenticated package, including props.
        from src.v4.formatos.geometria_registrada_e426 import match
        if match(n,m):return (produtor or (lambda a,b,c,o:produzir_mapa(a,b,c,o,transporte)))(n,m,root,op)
        # mapa com base regional (rede) vale sempre; o localizador sem rede só serve enquanto ele não existe
        chaves=[hashlib.sha256(json.dumps([m,n['mostrar'],n['fatos'],v],sort_keys=True,ensure_ascii=False).encode()).hexdigest()[:24] for v in (('e435-verified-geometric-destination-v1',))]
        d=next((CACHE/k for k in chaves if (CACHE/k/'mapa.mp4').is_file()),CACHE/chaves[-1])
        base={'necessidade_id':n['id'],'fatos':n['fatos'],'mostrar':n['mostrar'],'origem':'CURADORIA_GEOGRAFICA_VERIFICADA','local_source':str(d/'mapa.mp4'),'atlas_proof':str(d/'comprovante_atlas.json')}
        if (d/'mapa.mp4').is_file() and (d/'comprovante_atlas.json').is_file():
            r={**base,'expected_sha256':B.sha256(d/'mapa.mp4')}
            if not B.validar_comprovante(r):print('E413 MAPA REUTILIZADO',n['id'],flush=True);return r
        r=(produtor or (lambda a,b,c,o:produzir_mapa(a,b,c,o,transporte)))(n,m,root,op);d.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(r['local_source'],d/'mapa.mp4');shutil.copyfile(r['atlas_proof'],d/'comprovante_atlas.json')
        r={**base,'expected_sha256':B.sha256(d/'mapa.mp4')};e=B.validar_comprovante(r)
        if e:raise ValueError('E413-MAPA-COMPROVANTE '+str(e)[:150])
        return r
    op={'publish':False,'case_id':report['case']['id'],'authorization':{'mode':'private_validation'}}
    ent,audit=E.prepare(report,op,Path('.'),map_producer=com_cache,fetch=None,geo_temporal=geo_temporal or {})
    return ent['atlas'],audit['atlas']

def complementos_externos(root):
    """Pacotes da rota canônica de animação externa; o registro do ativo viaja junto e a quarentena continua valendo."""
    from src.v4.formatos import politica_animacao as PA
    f=Path(root)/'complementos-e426.json';pf=Path(root)/'animation-policy.json'
    if not f.is_file() or not pf.is_file():return None
    reg=ler(pf)['external_candidates'];out=[]
    for p in ler(f):
        k=p['renderer']
        if not k.startswith('external_e406_') or PA.quarantined(k,p.get('sha256')) or k not in reg:continue
        clip=next((x for x in Path(root).rglob('portrait.mp4') if x.parent.name==p['necessidade_id']),None)
        if clip is None:continue
        PA.POLICY['external_candidates'][k]=reg[k];out.append({**p,'local_source':str(clip.resolve().relative_to(Path.cwd().resolve()))})
    if out:
        a=PA.ROOT/'motor4/remotion/src/formatos/animation-policy.json';b=ler(a);b['external_candidates'].update({p['renderer']:reg[p['renderer']] for p in out});gravar(a,b)
    return out or None

def executar(root,out,*,store=None,rede=False,render=True):
    from scripts import e412_integration as I
    from src.v4.formatos.expansao_e413 import Indice
    out=Path(out);out.mkdir(parents=True,exist_ok=True);t0=time.time();tempos={};report=religar(root,out/'review')
    from src.v4.formatos import emenda_factual_e415 as EM
    em=EM.ler(report['case']['id'])
    if em:      # E415: aqui só mapas; frase trocada exige a porta factual do estágio canônico
        report,_,rec=EM.aplicar(report,{'mapas':em.get('mapas') or []});gravar(out/'review'/'revisao.json',report);gravar(out/'emenda-e415.json',rec)
    transporte=None
    if rede:
        from src.v4.aquisicao_documental import Transporte
        transporte=lambda:Transporte(max_bytes=128_000_000,max_http=180,max_wait=30,max_elapsed=480)
    # Reviewed planning fields -> explicit request; absent fields are a no-op.
    from scripts.geo_temporal_handoff_e449 import prepare as temporal_handoff
    temporal_handoff(root,report)
    if (Path(root)/'geo-temporal-requests-e448.json').is_file():
        from scripts.geo_temporal_catalog_e448 import process_requests
        process_requests(root,report['case'],network=rede)
    from src.v4.formatos.geo_temporal_intake_e448 import load_envelopes
    atlas,audit=mapas(report,transporte=transporte,geo_temporal=load_envelopes(root,report['case']['id']));tempos['mapas_s']=round(time.time()-t0,1);t=time.time()
    comp=complementos_externos(root)      # E426: animação existente, licenciada e revisada, já ligada à frase
    estado=I.compile_render(out/'review',out,atlas=atlas,**({'complementos':comp} if comp else {}),indice=Indice(store) if store else None,limite_parcial=2700,render=render);tempos['plano_e_render_s']=round(time.time()-t,1)
    gate=ler(out/'strict-gate.json')
    if ler(out/'review'/'revisao.json')['case'].get('editorial_asset_first'):
        from src.v4.formatos import fila_evidencia_e415 as FE
        gravar(out/'fila-evidencia.json',FE.montar(ler(out/'review'/'revisao.json'),ler(out/'editorial.json'),limite=12))
    prioridade=sorted(gate.get('pedidos_expansao',[]),key=lambda p:-p.get('tela_vazia_s',0))
    pedidos={f"{report['case']['id'][:24]}-{p['need']}".replace('_','-'):p for p in prioridade}
    gravar(out/'pedido-expansao.json',pedidos)
    estado={**estado,'caso':report['case']['id'],'capacidade_s':gate['capacidade_s'],'lacunas':[(x['id'],x['motivo']) for x in gate['lacunas']],'mapas':audit,'pedidos_expansao':len(pedidos),
            'tempos':tempos,'publish':False,'cost_usd':0}
    gravar(out/'consolidado.json',estado);print('E413',json.dumps(estado,ensure_ascii=False,default=str),flush=True);return estado

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root');p.add_argument('out');p.add_argument('--store');p.add_argument('--rede',action='store_true');p.add_argument('--sem-render',action='store_true')
    a=p.parse_args();executar(a.root,a.out,store=a.store,rede=a.rede,render=not a.sem_render)
