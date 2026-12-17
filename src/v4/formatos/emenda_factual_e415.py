"""E415 — emenda factual e territorial sobre uma revisão já guardada (dados, não código).

Recupera lacunas sem refazer a pauta inteira e sem gastar revisão visual:
* ``fatos``: troca a frase que fontes melhores contradizem ou completam. A frase nova só vale
  depois da MESMA porta factual do motor (âncoras literais em documento de rede). Toda prova
  revisada contra a frase antiga é descartada; a das outras frases fica intacta;
* ``mapas``: liga uma frase territorial sem prova a um mapa ATLAS verificável (coordenada com
  fonte). O mapa prova o LUGAR; ele não é apresentado como filmagem da ação.
Nada aqui aprova mídia, direitos ou publicação.
"""
import json
from copy import deepcopy
from pathlib import Path
SCHEMA='coringa.e415.emendas.v1'
REGISTRO=Path(__file__).resolve().parents[3]/'benchmarks/e415/emendas_factuais.json'

def ler(case_id,registro=None):
    p=Path(registro or REGISTRO)
    if not p.is_file():return None
    d=json.loads(p.read_text(encoding='utf8'))
    if d.get('schema')!=SCHEMA or d.get('publicar') is not False:raise ValueError('E415-EMENDA-REGISTRO')
    return deepcopy((d.get('casos') or {}).get(case_id))

def _textos(case):
    from . import asset_first_e405 as AF
    return {k:v['text'] for k,v in AF.units(case).items()}

def aplicar(report,emenda,derivados=None):
    """(relatório, derivados, recibo). Idempotente; não altera os argumentos."""
    from . import asset_first_e405 as AF
    r=deepcopy(report);d=deepcopy(derivados);c=r['case'];rec={'schema':SCHEMA,'publicar':False,'frases_trocadas':[],'provas_descartadas':[],'mapas':[]}
    if not emenda:return r,d,rec
    antes=_textos(c)
    for e in emenda.get('fatos') or []:
        f=next((x for x in c['fatos'] if x['id']==e['id']),None)
        if f is None:raise ValueError('E415-EMENDA-FATO '+e['id'])
        if f['descricao']==e['descricao']:continue
        cur=e['curadoria_documental']
        if cur.get('texto_revisado')!=e['descricao'] or cur.get('estado')!='REVISADA' or not cur.get('fontes'):raise ValueError('E415-EMENDA-CURADORIA '+e['id'])
        velho=f['descricao'];f.update(descricao=e['descricao'],curadoria_documental=cur)
        if e.get('fonte'):f['fonte']=e['fonte']
        n=[h for h in c['chapters'] if velho in (h.get('speech') or '')]
        if len(n)!=1:raise ValueError('E415-EMENDA-CAPITULO '+e['id'])
        n[0]['speech']=n[0]['speech'].replace(velho,e['descricao'])
    depois=_textos(c);mudou={k for k in antes if antes[k]!=depois.get(k)}
    rec['frases_trocadas']=[{'unidade':k,'antes':antes[k],'depois':depois.get(k)} for k in sorted(mudou)]
    p=c['editorial_asset_first']
    def fora(n):return any(antes[k] in str(n.get('mostrar') or '') for k in mudou)
    cai={n['id'] for n in r['triagem'] if fora(n)}
    if cai:
        rec['provas_descartadas']=sorted(cai)
        r['triagem']=[n for n in r['triagem'] if n['id'] not in cai];r['cobertura']=[x for x in r['cobertura'] if x['necessidade_id'] not in cai]
        c['necessidades']=[n for n in c['necessidades'] if n['id'] not in cai]
        for h in c['chapters']:h['needs']=[i for i in h['needs'] if i not in cai]
        for t in ('review_units','complement_units'):p[t]={i:k for i,k in (p.get(t) or {}).items() if i not in cai}
        if r.get('asset_first'):r['asset_first']['options']=[o for o in r['asset_first']['options'] if o['id'] not in cai]
    if d and d.get('necessidades'):d['necessidades']=[x for x in d['necessidades'] if not fora(x['necessidade'])]
    for m in emenda.get('mapas') or []:
        n,k,a=m['necessidade'],m['unidade'],m['atlas_review'];i=n['id']
        if k not in depois or n.get('necessidade')!='territorio' or n['fatos']!=[k.split(':')[0]] or a['need_id']!=i or a['mostrar']!=n['mostrar'] or a['fatos']!=n['fatos'] or not a.get('fonte_localizacao') or a.get('publish') is not False:raise ValueError('E415-EMENDA-MAPA '+i)
        if i in {x['id'] for x in r['triagem']}:continue
        c['necessidades'].append({x:y for x,y in n.items()});c.setdefault('atlas_reviews',[]).append({**a,'case_id':c['id']})
        r['triagem'].append({**n,'modalidade_proposta':'mapa_atlas','estado':'SOLICITAR_ATLAS','candidatos':[],'lacuna':None,'exigir_evidencia_direta':True,
            'solicitacao_atlas':{'objetivo':'localizacao','recursos_candidatos':['contexto','regiao'],'pesquisar_localizacao':True,'verificar_epoca':True,'revisar_fontes_e_geometria':True,'pronto_para_render':False},
            'pesquisa':{'consultas':[],'consultas_en':[],'consultas_precisas':[]}})
        r['cobertura'].append({'necessidade_id':i,'fatos':n['fatos'],'publicar':False,'pronto_para_render':False,'tentativas':0,'rodadas':[],'estado':'DELEGAR_ATLAS'})
        p.setdefault('complement_units',{})[i]=k
        if r.get('asset_first'):r['asset_first']['options'].append({'id':i,'unit':k,'page':None})
        h=next(x for x in c['chapters'] if depois[k] in (x.get('speech') or '') or any(j in x['needs'] for j in [y['id'] for y in r['triagem'] if y['fatos']==n['fatos'] and y['id']!=i]))
        h['needs'].append(i);rec['mapas'].append({'necessidade':i,'unidade':k})
    AF.units(c);return r,d,rec

def verificar(root,report,recibo,*,obter=None):
    """Reabre a porta factual SÓ para os fatos trocados; o resto do laudo é preservado.
    Sem documento de rede confirmado a frase não é falada (falha fechada)."""
    from src.v4 import verificacao_factual_e405 as VF
    root=Path(root);ids={x['unidade'].split(':')[0] for x in recibo['frases_trocadas']};out=[]
    for nome in ('verificacao-factual.json','verificacao-factual-brief.json'):
        p=root/nome
        if not ids or not p.is_file():continue
        v=json.loads(p.read_text());ac=VF.AcervoDocumental(root,obter=obter or VF.obtentor_http());f={x['id']:x for x in report['case']['fatos']}
        rows=[]
        for a in v['afirmacoes']:
            if a['id'] in ids:
                x=f[a['id']];a=VF.verificar_curadoria_rede({**x,'texto':x['descricao']},ac);out.append({'arquivo':nome,'id':a['id'],'estado':a['estado_verificacao'],'motivos':a['verificacao_documental']['motivos'][:6]})
            rows.append(a)
        v['afirmacoes']=rows;est={}
        for a in rows:est[a['estado_verificacao']]=est.get(a['estado_verificacao'],0)+1
        v['estados']=est;v['todas_verificadas']=set(est)=={'VERIFICADA_DOCUMENTALMENTE'}
        p.write_text(json.dumps(v,ensure_ascii=False,indent=2))
    return out
