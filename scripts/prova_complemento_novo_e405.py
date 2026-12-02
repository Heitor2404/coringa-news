"""Generate new private proof candidates through the existing E202 compiler.
Never register, substitute or count a lab candidate as film coverage. A real
media selection or a verified E314 complement takes precedence.
"""
import json,sys,math,subprocess
from pathlib import Path
from src.v4.formatos import diretor_visual_e202 as D, ciclo_e202 as C

SPEC=Path('benchmarks/e405/propostas_complemento.json')

def proposals():
    doc=json.loads(SPEC.read_text())
    if doc.get('schema')!='coringa.e405.novel-proposal.private.v1' or doc.get('publish') is not False:
        raise ValueError('E405-NOVO-ESPEC')
    return doc['cases']

def compile_proposal(case,n,p):
    if (p.get('case_id')!=case['id'] or p.get('need_id')!=n['id'] or
        n.get('necessidade')!='lacuna_explicativa' or p.get('acao')!=n['mostrar'] or
        p.get('fatos')!=n['fatos'] or p.get('publish') is not False or
        p.get('origin')!='PROPOSTA_ASSISTIDA_NAO_REVISADA'):
        raise ValueError('E405-NOVO-ESCOPO')
    facts=[{'id':f['id'],'texto':f['descricao'],'fonte':f['fonte']} for f in case['fatos'] if f['id'] in n['fatos']]
    if {f['id'] for f in facts}!=set(n['fatos']) or p['fonte'] not in {f['fonte'] for f in facts}:
        raise ValueError('E405-NOVO-FONTE')
    scene=p['scene']
    if scene['id']!=n['id'] or any(set(b['fatos'])-set(n['fatos']) for b in scene['beats']):
        raise ValueError('E405-NOVO-FATOS')
    if any(not isinstance(x,(int,float)) or not math.isfinite(x) or x<=.5 or abs(x*30-round(x*30))>1e-6 for x in p['durations']):
        raise ValueError('E405-NOVO-TEMPO')
    plan={'titulo':'Esquema conceitual • revisão privada','acontecimento_central':scene['acontecimento'],'cenas':[scene]}
    result=D.filme({'plano':plan},{'fatos':facts},p['durations'])
    props=result['props']
    if props.get('preview') is not True or props.get('private_review_only') is not True:
        raise ValueError('E405-NOVO-PRIVADO')
    shots=props['shots']
    alerts=[g for s in shots for g in D.geometria(s['scene_graph'],s['id'])]
    return props,alerts

def send_candidate(target,cid,i):
    from src.v3 import previa_telegram as T
    chat,_=T.chat_autorizado()
    r=T._api('sendVideo',{'chat_id':chat,'caption':'CORINGA — laboratório privado, sem voz. '+cid+' / '+i+'. Esquema candidato, não homologado e não contabilizado como cobertura.','supports_streaming':'true'},arquivo=('video',str(target)),retry_ambiguous=False)
    if not isinstance(r,dict) or not r.get('message_id'):raise RuntimeError('E405-NOVO-TELEGRAM')
    return r['message_id']

def run(root):
    from scripts.operacao_integral_e405 import select
    report=json.loads((root/'revisao.json').read_text())
    op=json.loads((root/'operacao.json').read_text())
    deliveries=json.loads((root/'entregas_verificadas.json').read_text())
    case=report['case'];cid=case['id'];chosen=select(cid,mode='private_validation')
    if (report.get('publish') is not False or op.get('publish') is not False or
        op.get('case_id')!=cid or op.get('spec_sha256')!=chosen['spec_sha256'] or
        op.get('authorization',{}).get('mode')!='private_validation' or
        case!=next(c for c in json.loads(Path(chosen['spec']).read_text())['cases'] if c['id']==cid)):
        raise ValueError('E405-NOVO-OPERACAO')
    rows={r['necessidade_id']:r for r in report['cobertura']}
    covered={p['necessidade_id'] for p in deliveries.get('complementos_revisados',[])}
    needs={n['id']:n for n in report['triagem']}
    summary=[]
    for p in proposals():
        if p['case_id']!=cid:continue
        i=p['need_id'];n=needs[i]
        if rows[i]['estado']!='LACUNA_PENDENTE' or i in covered:
            summary.append({'id':i,'status':'PRESERVAR_EVIDENCIA_EXISTENTE'});continue
        dest=root/'complementos-laboratorio'/i;dest.mkdir(parents=True,exist_ok=True)
        proof={'id':i,'case':cid,'publish':False,'visual_approval':'PENDING','coverage_credit':False,'origin':p['origin'],'scope':p['scope'],'source':p['fonte'],'acao':p['acao'],'fatos':p['fatos']}
        try:
            props,alerts=compile_proposal(case,n,p)
            proof['geometry_alerts']=alerts
            target=dest/'candidato.mp4';pj=dest/'candidato.props.json'
            pj.write_text(json.dumps(props,ensure_ascii=False))
            if alerts:raise ValueError('E405-NOVO-GEOMETRIA')
            subprocess.run(['npx','--no-install','remotion','render','remotion/src/index.ts','FilmeEditorial',str(target.resolve()),'--props='+str(pj.resolve()),'--codec=h264','--crf=22','--concurrency=2','--public-dir=remotion/public','--log=error'],cwd='motor4',check=True,timeout=360)
            q=C.sondar(target);proof['probe']=q
            if (q['largura'],q['altura'])!=(1080,1920) or q['quadros']!=round(props['duracao']*30) or q['audio']:
                raise ValueError('E405-NOVO-FORMATO')
            motion,digest=C.movimento_no_foco(target,props['shots'])
            proof.update(motion=motion,decoded_sha256=digest)
            if not motion or any(m['pixels']<=0 for m in motion):raise ValueError('E405-NOVO-SEM-MOVIMENTO')
            C.folha(target,dest/'contato.jpg')
            proof['status']='CANDIDATO_PRIVADO_TECNICO'
        except (ValueError,RuntimeError,OSError,KeyError,TypeError,subprocess.SubprocessError) as ex:
            proof.update(status='CANDIDATO_BLOQUEADO',reason=type(ex).__name__+': '+str(ex)[:250])
            (dest/'candidato.mp4').unlink(missing_ok=True)
        if proof['status']=='CANDIDATO_PRIVADO_TECNICO':
            # Preserve verified bytes even if delivery is ambiguous.
            try:
                proof['message_id']=send_candidate(target,cid,i)
                proof['delivery_status']='CONFIRMED'
            except Exception as ex:
                proof.update(delivery_status='FAILED_OR_UNCONFIRMED',delivery_error=type(ex).__name__)
        (dest/'proof.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2))
        summary.append(proof)
    (root/'prova-complementos-novos.json').write_text(json.dumps({'publish':False,'coverage_credit':False,'cases':summary},ensure_ascii=False,indent=2))

if __name__=='__main__':run(Path(sys.argv[1]))
