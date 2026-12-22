"""UM comando -> documentário factual planejado a partir do acervo verificado (E444, frente Claude).

python -m scripts.e444_documentario "Quero um vídeo sobre X" <saida> [minutos] [--cache DIR] [--escritor local|gratuito]

Wikipedia (pt+en, passagens numeradas) -> acervo do tema (Commons, licença comercial comprovada antes do download)
-> inventário baixado e descrito às cegas (revisor local homologado) -> roteiro em que cada frase escolhe um arquivo
-> juízo local de cada par + replanejamento -> caso canônico -> revisão canônica + anexação -> recuperação E426 das
lacunas que sobrarem -> planejador/compositor canônico (prévia muda) -> estado. R$ 0: CPU, sem GPU, sem voz, sem
publicação; o texto usa o modelo LOCAL por padrão (`--escritor gratuito` tenta a cota gratuita e cai no local).
Cache persistente: `--cache DIR` guarda juízos, inventário e originais por SHA; uma segunda execução não baixa nem
julga de novo o que já foi feito.
"""
import json
import os
import shutil
import sys
import time
from pathlib import Path

from scripts.e426_recuperar import gravar, ler

MIN_S = 60.0


def passagens_curtas(ps, inv, assunto_en, limite=9000):
    """O modelo local tem contexto curto: passagens que mais falam do assunto e do acervo, na ordem original."""
    from src.v4.autonomia_e411.pesquisa import termos
    from src.v4.acervo_primeiro_e444 import mostrar_en
    alvo = {t[:5] for t in termos(assunto_en)}
    viz = {t[:5] for x in inv for t in termos(x['titulo'] + ' ' + x['descricao'] + ' ' + mostrar_en(x))}
    nota = lambda p: 3 * len(alvo & {t[:5] for t in termos(p['texto'])}) + len(viz & {t[:5] for t in termos(p['texto'])}) + (1 if p['lang'] == 'pt' else 0)
    esc, total = set(), 0
    for p in sorted(ps, key=lambda p: -nota(p)):
        if total + len(p['texto']) > limite:
            continue
        esc.add(p['id'])
        total += len(p['texto'])
    return [p for p in ps if p['id'] in esc]


def nomes_proprios(assunto):
    import re
    w = re.findall(r"[^\W\d_][\w'’-]+", assunto)
    return [x for x in w[1:] if x[0].isupper() and len(x) > 3]


def garantir_ingles(res, assunto, wiki):
    """Acervo e consultas são em inglês: sem artigo em inglês, busca pelo nome próprio do pedido (Fagradalsfjall,
    run 50349820343: o título português virou consulta no Commons e o acervo saiu com 0 vídeos)."""
    from src.v4.autonomia_e411.pesquisa import termos
    if any(a['lang'] == 'en' for a in res['principais']):
        return res
    alvo = {t[:5] for t in termos(assunto)}
    for q in [' '.join(nomes_proprios(assunto)), *nomes_proprios(assunto)]:
        if not q:
            continue
        try:
            ts = wiki.buscar('en', q)
        except Exception:
            continue
        for t in ts:
            if alvo & {x[:5] for x in termos(t)}:
                a = wiki.artigo('en', t)
                if a and not a['desambiguacao']:
                    import re
                    return {**res, 'principais': res['principais'] + [a], 'assunto_en': re.sub(r'\s*\(.*?\)', '', a['titulo'])}
    return res


def janelas_admissiveis(c, maximo=3, dur=3.8):
    """Janelas que a revisão canônica vai aceitar: dentro de um plano da MESMA varredura de cortes que ela usa
    (`amostragem_documental.varrer`). Run 50398314944: todas as janelas de vídeo do inventário caíram na revisão
    canônica por SEM_JANELA_ADMISSIVEL, porque eram escolhidas por outro detector. Entre os planos longos, mais mudança primeiro."""
    from src.v4.formatos import amostragem_documental as AD, fila_evidencia_e415 as FE
    a = c['aquisicao']
    try:
        scan = AD.varrer(c['local_source'], a['duration_s'], largura_origem=a.get('width'), altura_origem=a.get('height'))
    except Exception:
        scan = None
    if not scan:
        return []
    ex = {'varredura_local': {k: v for k, v in scan.items() if k != 'pares'}}
    ex['varredura_local']['tempos_cortes'] = [q['t'] for q in scan['pares'] if q.get('corte') or q.get('corte_inferido')]
    pref = FE.janelas(c, maximo=6) or []
    cands = [t for t in pref] + [round(x + .3, 2) for x, y in sorted(scan.get('planos') or [], key=lambda p: p[0] - p[1])]
    out = []
    for t in cands:
        span = min(dur, a['duration_s'] - t - .05)
        if span >= 1.4 and AD.janela_acao_admissivel(ex, t, span) and all(abs(t - o) >= 6 for o in out):
            out.append(t)
        if len(out) >= maximo:
            break
    return out


def pedir_local(l):
    def pedir(prompt, schema):
        for tokens in (4200, 7000):
            try:
                return l([], prompt, schema, max_tokens=tokens)
            except ValueError as e:
                if 'TRUNCADO' not in str(e):
                    raise
        raise RuntimeError('E444-TEXTO-TRUNCADO')
    return pedir


def pedir_gratuito_ou_local(l):
    """Cota gratuita quando houver; qualquer falha cai no modelo local (nenhuma dependência obrigatória)."""
    loc = pedir_local(l)

    def pedir(prompt, schema):
        try:
            from src.v4.autonomia_e411.motor import texto_gratuito
            return texto_gratuito(prompt + '\nResponda só JSON no formato: ' + json.dumps(schema)[:3000], False)
        except Exception as e:
            print('E444-ESCRITOR', 'gratuito indisponível, local:', type(e).__name__, str(e)[:80], flush=True)
            return loc(prompt, schema)
    return pedir


def restaurar_cache(cache, est):
    """Originais por SHA voltam ao estágio; inventário e juízos voltam ao processo."""
    if not cache or not Path(cache).is_dir():
        return [], {}
    c = Path(cache)
    inv = ler(c / 'inventario.json') if (c / 'inventario.json').is_file() else []
    juizos = ler(c / 'juizos.json') if (c / 'juizos.json').is_file() else {}
    vivos = []
    for it in inv:
        f = c / 'originais' / Path(it['local_source']).name
        if f.is_file():
            d = est / 'originais' / f.name
            d.parent.mkdir(parents=True, exist_ok=True)
            if not d.exists():
                shutil.copyfile(f, d)
            vivos.append({**it, 'local_source': str(d)})
    return vivos, juizos


def guardar_cache(cache, inv, juizos):
    if not cache:
        return
    c = Path(cache)
    (c / 'originais').mkdir(parents=True, exist_ok=True)
    for it in inv:
        f = Path(it['local_source'])
        if f.is_file() and not (c / 'originais' / f.name).exists():
            shutil.copyfile(f, c / 'originais' / f.name)
    gravar(c / 'inventario.json', inv)
    gravar(c / 'juizos.json', juizos)


def executar(comando, saida, minutos=320, cache=None, escritor='gratuito'):
    from scripts.e413_consolidar import executar as consolidar
    from scripts.e426_documentario import estado_final, relatorio_inicial
    from scripts.e426_homologar import quadros_de
    from scripts.e426_modelo_local import Local, identidade
    from scripts.e426_sonda import do_tema
    from src.v4 import acervo_primeiro_e444 as A, recuperador_e426 as R
    from src.v4.aquisicao_documental import Transporte
    from src.v4.autonomia_e411 import editorial as ED, pesquisa as PQ
    from src.v4.autonomia_e411.aquisicao import Aquisidor
    from src.v4.formatos import fila_evidencia_e415 as FE
    from src.v4.revisor_local_e426 import Revisor, mudanca

    t0 = time.monotonic()
    prazo = lambda: minutos * 60 - (time.monotonic() - t0)
    saida = Path(saida)
    est = saida / 'estagio'
    (est / 'originais').mkdir(parents=True, exist_ok=True)
    diario = []
    nota = lambda etapa, **k: (diario.append({'t': round(time.monotonic() - t0), 'etapa': etapa, **k}), print('E444', etapa, json.dumps(k, ensure_ascii=False, default=str)[:700], flush=True))

    def fim(estado, faltas, **k):
        r = {'estado': estado, 'faltas': faltas, 'comando': comando, 'publicar': False, 'custo_usd': 0, 'tempo_s': round(time.monotonic() - t0), 'versao': A.VERSAO, **k}
        gravar(saida / 'estado.json', r)
        gravar(saida / 'diario-e444.json', diario)
        print('E444-ESTADO', json.dumps(r, ensure_ascii=False, default=str)[:1500], flush=True)
        return r

    # 1. documentos
    assunto = PQ.interpretar(comando)
    wiki = PQ.Wikipedia(Transporte(max_http=60, max_bytes=40_000_000, max_wait=30, max_elapsed=400).get)
    try:
        res = PQ.resolver(assunto, wiki)
    except ValueError as e:
        return fim('BLOQUEADO', ['SEM_DOCUMENTO:' + str(e)])
    res = garantir_ingles(res, assunto, wiki)
    ps = PQ.passagens(res)
    caso_id = PQ.slug(res['assunto_en'])
    nota('DOCUMENTOS', assunto=assunto, assunto_en=res['assunto_en'], artigos=res['artigos_interesse'], passagens=len(ps))

    # 2. acervo do tema (metadados, licença antes do download)
    al = A.alvo(res['assunto_en'], [assunto])
    tema = do_tema(list(dict.fromkeys([res['assunto_en'], ' '.join(nomes_proprios(assunto)) or assunto, *[a['titulo'] for a in res['relacionados']]])), max_arquivos=500)
    gravar(est / 'acervo-tema.json', tema)
    # rotas universais (NASA, Internet Archive, bancos com licença, páginas públicas): mesmo aquisidor, mesmo portão de licença
    aq = Aquisidor(est, res['assunto_en'], teto_bytes=3_500_000_000)
    try:
        aq.buscar(list(dict.fromkeys([res['assunto_en'], ' '.join(nomes_proprios(assunto)) or res['assunto_en']])), ('video', 'foto'))
    except Exception as e:
        nota('ROTAS_FALHA', motivo=type(e).__name__ + ':' + str(e)[:120])
    outras = [p['c'] for p in aq.pool.values() if not str(p['c'].get('fonte') or '').startswith('commons') and R.comercial(p['c']) and A.relevancia(A.de_rota(p['c']), al) > 0]
    via = A.viabilidade(tema['arquivos'], al, R.utilizavel, outras)
    nota('ACERVO_TEMA', **via, outras_rotas={f: sum(c.get('fonte') == f for c in outras) for f in {c.get('fonte') for c in outras}}, buscas=aq.resumo().get('erros_busca'))
    if not via['viavel']:
        return fim('BLOQUEADO', ['ACERVO_INSUFICIENTE'], viabilidade=via)
    escolhidos = A.escolher(tema['arquivos'], al, R.utilizavel)

    anteriores, cache_j = restaurar_cache(cache, est)
    # janelas de vídeo escolhidas antes do detector canônico (E444 v1) são refeitas
    anteriores = [it for it in anteriores if it['tipo'] == 'foto' or it.get('janelas_v') == 2]
    anteriores = [it for it in anteriores if A.relevancia({'t': it.get('arquivo') or it['titulo'], 'desc': it.get('descricao')}, al) > 0]      # regra nova vale para o cache
    vlm = os.environ['VLM']
    cert = Path('benchmarks/e426/homologacao.json')
    homol = cert.is_file() and ler(cert).get('modelo') == identidade(vlm) and ler(cert).get('aprovado') is True
    with Local(vlm, Path('out') / 'servidor.log', ctx=16384, timeout=1500) as l:
        rev = Revisor(lambda im, t, s: l(im, t, s), modelo=identidade(vlm), cache=cache_j)
        try:
            # 3. inventário verificado
            inv_ = A.Inventario(aq, rev, resolver=R.resolver_commons, quadros=quadros_de, janelas=janelas_admissiveis, comercial=R.comercial, mudanca=mudanca,
                                log=lambda *a: print(*a, flush=True))
            # já baixado e descrito numa execução anterior: entra sem rede (semear exige o SHA e a licença do recibo)
            R.semear(aq, [{**it['candidato'], 'local_source': it['local_source']} for it in anteriores if it.get('candidato')])
            novos = [x for x in escolhidos if x['t'] not in {it.get('arquivo') for it in anteriores}]
            inv = inv_.montar(novos, max(600, min(prazo() * .35, 5400)), diretos=outras, anteriores=[{**it, 'candidato': {**it['candidato'], 'local_source': it['local_source']}} for it in anteriores if any(a['chave'] == it['chave'] for a in aq.ativos)])
            guardar_cache(cache, inv, cache_j)
            nota('INVENTARIO', itens=len(inv), videos=sum(x['tipo'] != 'foto' for x in inv), com_acao=sum(A.em_movimento(x) for x in inv),
                 recusas=len(inv_.recusas), motivos=sorted({r['motivo'][:40] for r in inv_.recusas})[:10], aquisicao=aq.resumo())
            if len(inv) < 18 or not any(A.em_movimento(x) for x in inv):
                return fim('BLOQUEADO', ['INVENTARIO_INSUFICIENTE'], inventario=len(inv))
            cand = {a['chave']: a['candidato'] for a in aq.ativos}
            en = next((a for a in res['principais'] if a['lang'] == 'en'), res['principais'][0])
            inv, homonimos = A.mesma_entidade(lambda im, t, s: l(im, t, s, max_tokens=120), inv, res['assunto_en'], en['texto'][:600], cache_j)
            nota('ENTIDADE', ficaram=len(inv), homonimos=[(x['titulo'][:60], x['entidade']['file_is_about'][:60]) for x in homonimos][:12])

            # 4. roteiro ancorado + 5. juízo de cada par com replanejamento
            pc = passagens_curtas(ps, inv, res['assunto_en'])
            red = A.Redator(pedir_local(l) if escritor == 'local' else pedir_gratuito_ou_local(l), max_chamadas=2 * len(inv) + 8)
            roteiro = A.escrever_por_item(red, res, ps, inv, log=lambda *a: print(*a, flush=True))
            nota('ROTEIRO', titulo=roteiro['titulo'], frases=len(roteiro['frases']), palavras=ED.palavras(roteiro['frases']), chamadas=red.n,
                 avisos=[x for x in red.log if x.get('acao') != 'VALIDACAO'][:4], recusadas=[r for x in red.log for r in x.get('recusadas', [])][:8])
            juizos = A.provar_roteiro(red, rev, quadros_de, res, pc, roteiro, inv, cand, rodadas=0, log=lambda *a: print(*a, flush=True))
            guardar_cache(cache, inv, cache_j)
            seq = A.sequencia(roteiro, juizos)
            nota('PARES', diretas=len(seq), total=len(roteiro['frases']), fala_s=round(A.fala_s(roteiro, seq), 1),
                 motivos={m: sum(1 for j in juizos.values() if j['motivo'] == m) for m in {j['motivo'] for j in juizos.values()}})
            gravar(saida / 'roteiro-e444.json', {'roteiro': roteiro, 'juizos': {str(i): {k: j.get(k) for k in ('classe', 'motivo', 'juizo', 'cego')} for i, j in juizos.items()},
                                                 'sequencia': seq, 'inventario': inv, 'redator': red.log, 'passagens': [p for p in ps if any(p['id'] in f['passagens'] for f in roteiro['frases'])], 'res': {k: res[k] for k in ('assunto', 'assunto_en', 'artigos_interesse')}})
            if len(seq) < 4:
                return fim('BLOQUEADO', ['PARES_INSUFICIENTES'], diretas=len(seq))

            # 6. caso canônico com as frases provadas, na ordem (duas passagens: a revisão canônica decide quem fica)
            for i in seq:
                if juizos[i]['classe'] != 'direta':
                    roteiro['frases'][i]['central'] = False          # contexto nunca sustenta a promessa
            por = {x['id']: x for x in inv}

            def montar_caso(sq):
                c_ = ED.compilar(caso_id, res, ps, roteiro, sequencia=sq)
                c_['planning_status'] = 'E444_ACERVO_VERIFICADO_SEM_VOZ'
                ED.validar_caso(c_)
                return c_, relatorio_inicial(c_, est)

            caso, rep = montar_caso(seq)
            rc = R.Recuperador(rep, est, local=l, revisor=rev, aquisidor=aq, homologado=homol, prazo_s=max(300, prazo() - 2400), diario=[], acervo=tema['arquivos'])
            lac = {x['unidade']: x for x in R.lacunas(rep)}
            provados = {}
            for i in seq:
                f = roteiro['frases'][i]
                u = f'f{i + 1}:1'
                if u not in lac:
                    continue
                it = por[f['acervo']]
                c = cand[it['chave']]
                try:
                    e, m, cc, need = rc.provar(lac[u], A.tiro(it), c, c['aquisicao'], c['local_source'], it['inicio_s'], 0, aceitar_contexto=True)
                except Exception as x:          # revisão canônica sem janela admissível etc.: a frase fica sem prova, o resto segue
                    e, m, cc, need = 'FALHA_REVISAO', type(x).__name__ + ':' + str(x)[:160], None, None
                rc.nota(etapa='REVISAO', unidade=u, titulo=it['titulo'][:80], sha256=it['sha256'], inicio=it['inicio_s'], estado=e, motivo=m, origem='E444_PAR')
                if e == 'PROVADO':
                    provados[i] = (need, cc, (cc.get('decisao') or {}).get('grau_evidencia'))
            # segunda passagem: só as frases que a revisão canônica aprovou; abertura e promessa escolhidas ENTRE elas
            seq = [i for i in seq if i in provados]
            fs = roteiro['frases']
            for i in seq:
                fs[i]['central'] = False
            diretas = [i for i in seq if provados[i][2] == 'direta' and juizos[i]['classe'] == 'direta']
            abre = next((i for i in diretas if A.em_movimento(por[fs[i]['acervo']])), diretas[0] if diretas else None)
            if abre is not None:
                seq.remove(abre)
                seq.insert(0, abre)
                for i in [abre] + [i for i in diretas if i != abre][:3]:
                    fs[i]['central'] = True
            nota('CANONICA_1', provadas=len(seq), diretas=len(diretas), abertura=abre)
            anexadas = 0
            if seq:
                caso, rep = montar_caso(seq)
                rc = R.Recuperador(rep, est, local=l, revisor=rev, aquisidor=aq, homologado=homol, prazo_s=max(300, prazo() - 2400), diario=rc.log, acervo=tema['arquivos'])
                for i in seq:
                    need, cc, _ = provados[i]
                    rc.anexar(need, f'f{i + 1}:1', cc)
                    rc.usos.add((cc.get('aquisicao') or {}).get('sha256'))
                    anexadas += 1
            gravar(saida / 'caso.json', caso)
            nota('CANONICA', anexadas=anexadas, de=len(seq), lacunas=[x['unidade'] for x in R.lacunas(rep)])
            # 7. o que ainda faltar passa pela recuperação universal E426 (mesmo motor, mesmo revisor)
            if R.lacunas(rep) and prazo() > 2700:
                rc.rodar(rodadas=2, por_frase=3)
        finally:
            guardar_cache(cache, locals().get('inv') or anteriores, cache_j)
        gravar(est / 'revisao.json', rep)
        gravar(est / 'juizos-e426.json', cache_j)
        gravar(est / 'diario-e426.json', rc.log)
        nota('MODELO', chamadas=len(l.tempos), segundos=round(sum(l.tempos)), revisor_chamadas=rev.chamadas, revisor_reusos=rev.reusos)

    # 8. planejador e compositor canônicos (prévia muda)
    usados = {(c.get('aquisicao') or {}).get('sha256') for q in rep['cobertura'] for z in q.get('rodadas') or [] for c in z['pesquisa']['candidatos']}
    for f in (est / 'originais').iterdir():
        if f.name.split('.')[0] not in usados:
            f.unlink()
    con = consolidar(est, saida / 'previa', rede=True)
    ed = ler(saida / 'previa/editorial.json') if (saida / 'previa/editorial.json').is_file() else {}
    gate = ler(saida / 'previa/strict-gate.json') if (saida / 'previa/strict-gate.json').is_file() else {}
    st = estado_final(ed, gate)
    return fim(st['estado'], st['faltas'], fala_s=st['fala_s'], caso=caso_id, titulo=roteiro['titulo'], previa_s=con.get('duration_s'), video_sha256=con.get('video_sha256'),
               lacunas=[x['unidade'] for x in R.lacunas(rep)], inventario=len(inv), pares_diretos=len(seq), anexadas=anexadas, homologado=homol, viabilidade=via)


if __name__ == '__main__':
    a = sys.argv[1:]
    kw = {}
    if '--cache' in a:
        i = a.index('--cache'); kw['cache'] = a[i + 1]; del a[i:i + 2]
    if '--escritor' in a:
        i = a.index('--escritor'); kw['escritor'] = a[i + 1]; del a[i:i + 2]
    executar(a[0], a[1], float(a[2]) if len(a) > 2 else 320, **kw)
