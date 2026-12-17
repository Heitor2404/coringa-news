"""E426 — prova reprovada não volta: nem por cache, nem por memória, nem por redecisão de política.

Dois vetos, ambos ligados ao SHA do original:
- registro permanente (benchmarks/e426/vetos_semanticos.json): erro confirmado olhando os quadros;
- juízo local gravado no próprio candidato, quando recusou ESTE pedido.
"sujeito": a fonte é outra coisa (rodas de oração numa pauta de usina) e não serve a pedido nenhum dela.
"pedido": o arquivo é do assunto, mas não mostra aquilo; continua livre para outro pedido.
"""
import functools,json,re,unicodedata
from pathlib import Path
ARQ=Path(__file__).resolve().parents[2]/'benchmarks/e426/vetos_semanticos.json'
def _n(s):return re.sub(r'[^a-z0-9]+',' ',unicodedata.normalize('NFKD',str(s or '').split('| Frase factual')[0]).encode('ascii','ignore').decode().lower()).strip()
@functools.lru_cache(1)
def registro():
    d=json.loads(ARQ.read_text(encoding='utf8'));r={}
    for v in d['vetos']:r.setdefault(v['sha256'],[]).append(v)
    return r
def _sha(c):return (c.get('aquisicao') or {}).get('sha256') or c.get('sha_catalogo')
def motivo(need,c):
    sha=_sha(c)
    for v in registro().get(sha,()):
        if _n(v['sujeito'])==_n(need.get('sujeito')) and (v['alcance']=='sujeito' or _n(v['pedido'])==_n(need.get('mostrar'))):return v['motivo']
    for j in c.get('juizos_locais') or ():
        if j.get('sha256')==sha and j.get('classe')=='recusa' and j.get('homologado') is True and _n(j.get('pedido'))==_n(need.get('mostrar')):return 'juízo local: '+str(j.get('motivo'))
    return None
def tem_veto(report):
    tri={n['id']:n for n in report.get('triagem') or []}
    return any((c.get('decisao') or {}).get('estado')=='PERTINENTE_PRIVADO' and motivo(tri[r['necessidade_id']],c) for r in report.get('cobertura') or [] if r['necessidade_id'] in tri for q in r.get('rodadas') or [] for c in q['pesquisa']['candidatos'])
def limpar(report):
    """Retira do relatório toda aprovação hoje vetada e refaz a seleção. Devolve o que caiu."""
    tri={n['id']:n for n in report['triagem']};caiu=[]
    for r in report['cobertura']:
        n=tri.get(r['necessidade_id'])
        if n is None:continue
        vivos=[]
        for q in r.get('rodadas') or []:
            for c in q['pesquisa']['candidatos']:
                d=c.get('decisao') or {}
                if d.get('estado')!='PERTINENTE_PRIVADO':continue
                m=motivo(n,c)
                if m:
                    c['decisao']={**{k:v for k,v in d.items() if k in('necessidade_id','publicar','pronto_para_render','direitos_aprovados','autenticidade_comprovada','prova_de_acao_continua','revisao_humana')},'estado':'INSUFICIENTE','motivo':'E426-PROVA-SEMANTICA-REPROVADA','detalhe':m}
                    c.pop('selecao_janela',None);caiu.append({'necessidade':n['id'],'sha256':_sha(c),'titulo':c.get('titulo'),'motivo':m})
                    for j in c.get('janelas') or []:
                        if (j.get('decisao') or {}).get('estado')=='PERTINENTE_PRIVADO':j['decisao']={**j['decisao'],'estado':'INSUFICIENTE','motivo':'E426-PROVA-SEMANTICA-REPROVADA'}
                else:vivos.append(c)
        sel=r.get('selecionado')
        if sel and not any([c.get('fonte'),c.get('source_id') or c.get('url')]==list(sel) for c in vivos):
            r.pop('selecionado');r['estado']='LACUNA_PENDENTE'
            if vivos:r.update(selecionado=[vivos[0]['fonte'],vivos[0].get('source_id') or vivos[0]['url']],estado='CANDIDATO_PRIVADO_REVISADO')
    if caiu:opcoes(report)
    return caiu
def opcoes(report):
    """Opções do planejador refeitas pelo próprio diretor canônico, a partir do que continua aprovado."""
    if (report.get('asset_first') or {}).get('authority')=='DIRETOR_E405':
        from src.v4.formatos import asset_first_e405 as AF
        report['asset_first']=AF.director_portfolio(report['case'],report['triagem'],report['cobertura'])


def para_planejamento(report):
    """Never rewrite a checkpoint shared by the allocator and its retries."""
    from copy import deepcopy
    local = {**report, 'cobertura': deepcopy(report['cobertura'])}
    limpar(local)
    return local
