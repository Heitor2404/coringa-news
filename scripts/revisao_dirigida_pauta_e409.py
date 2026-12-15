"""E409 (Claude) — revisão CANÔNICA dirigida de uma pauta nova, antes de qualquer voz.

Genérico para qualquer pauta com brief registrado e plano dirigido
(``benchmarks/e409/revisao_dirigida_comercial_*.json``): só referências exatas
pré-triadas (sem busca ampla), com as mesmas primitivas do fluxo canônico
(e247): ``acervo_v4.referencias_*_commons`` → ``qa_pesquisa_documental_e246.sample``
(recibo/licença/bytes no livro de aquisição) → ``direcao_eventos.pacote_observacao``
+ ``revisar_janelas_lote`` (até 3 janelas por chamada) / ``revisao_documental.revisar_foto``
→ ``revisao_documental.decidir`` → ``candidato_revisado``. Cada chamada de visão
passa por ``accounted_ask`` no livro da pauta (cota gratuita contabilizada, US$ 0).

Saída: ``revisao.json`` no MESMO formato que o planejador consome (case, triagem,
cobertura, asset_first) e a capacidade estrita medida pelo planejador real.
Nenhuma narração, render ou publicação. Cobertura só conta após o planejador.

python -m scripts.revisao_dirigida_pauta_e409 livros <plano>
python -m scripts.revisao_dirigida_pauta_e409 executar <plano> <caso> <saida>
python -m scripts.revisao_dirigida_pauta_e409 planejar <plano> <caso> <saida>
"""
import json
import os
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(p):
    return json.loads(Path(p).read_text(encoding='utf8'))


def write(p, x):
    Path(p).parent.mkdir(parents=True, exist_ok=True)
    Path(p).write_text(json.dumps(x, ensure_ascii=False, indent=1, default=str), encoding='utf8')


def plano(path):
    p = read(path)
    if p.get('publicar') is not False or p.get('cobertura_por_metadado') is not False or p['limites']['teto_usd'] != 0:
        raise ValueError('E409-DIRIGIDA-ESCOPO')
    return p


def livros(path):
    """Open (once) the owner-authorized books. Never widen/replace an existing one."""
    from src.v4 import orcamento_visao as O
    from scripts.reserva_cofre_e404 import Store
    p = plano(path)
    lim = p['limites']
    token = os.environ['CORINGA_ORCAMENTO_TOKEN']
    out = {}
    for caso, c in p['casos'].items():
        nome = c['livro']
        t0 = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())

        def fn(lv, nome=nome):
            alvo = (lim['chamadas_visao'], lim['operacoes_visao'], lim['max_operacoes_por_chamada'])
            if lv is None:
                return ({'autorizacao': nome, 'limite_logico': alvo[0], 'limite_operacoes': alvo[1], 'max_operacoes_por_chamada': alvo[2],
                         'teto_usd': 0, 'criado_em': t0, 'eventos': [], 'politica': 'CONTABILIZACAO_SEM_COTA',
                         'autorizacao_titular': p['autorizacao']}, 'CRIADO')
            if (lv['limite_logico'], lv['limite_operacoes'], lv['max_operacoes_por_chamada']) != alvo or lv.get('politica') != 'CONTABILIZACAO_SEM_COTA' or lv.get('teto_usd') not in (0, 0.0):
                raise RuntimeError('ORCAMENTO-LIMITES-DIVERGENTES: autorização não pode ser ampliada nem reiniciada')
            return None, 'EXISTENTE'
        estado_visao = O.armazem_padrao(nome).aplicar(fn)
        st = Store.connect(nome, token)
        try:
            st.read()
            criado = False
        except RuntimeError as e:
            if '404' not in str(e):
                raise
            st.create({'attempts': {}, 'baseline_bytes': 0, 'history_complete': True, 'limit_bytes': lim['bytes_aquisicao'],
                       'politica': 'CONTABILIZACAO_SEM_COTA', 'publish': False, 'schema': 'coringa.acquisition.reservation.v1', 'scope': nome})
            criado = True
        out[caso] = {'visao': O.saldo(nome), 'visao_estado': estado_visao, 'aquisicao_criada': criado}
        print('E409 LIVROS', caso, json.dumps({k: out[caso]['visao'].get(k) for k in ('autorizacao', 'limite_logico', 'saldo_logico', 'politica')}),
              'aquisicao_criada=', criado, flush=True)
    return out


def _base(path, caso):
    from src.v4.formatos import diretor_visual_e202 as D, ponte_cobertura_filme as PF
    p = plano(path)
    c = p['casos'][caso]
    brief = read(ROOT / c['brief'])
    if brief.get('publicar') is not False:
        raise ValueError('E409-BRIEF-ESCOPO')
    case = brief['caso']
    tri = D.triagem_documental(case['necessidades'], case['fatos'], progressivo=True)
    # Same scope binding as the canonical director (e247 --integral + E405):
    # every need demands direct evidence/legibility and is reviewed against
    # its exact sentence ('| Frase factual: ... | Exigir evidência direta.').
    for n in tri:
        n.update(exigir_evidencia_direta=True, exigir_legibilidade=True, preferir_imersao_vertical=True)
    from src.v4.formatos import asset_first_e405 as AF
    AF.bind_director_scope(case, tri)
    needs = PF.necessidades_com_referentes({'case': case, 'triagem': tri}, case)
    return p, c, case, tri, needs


def executar(path, caso, saida):
    from src.v4 import acervo_v4 as A, orcamento_visao as O
    from src.v4.aquisicao_documental import Transporte
    from scripts.reserva_cofre_e404 import Store, run_reserved
    from scripts import qa_pesquisa_documental_e246 as Q
    from scripts.qa_documentario_geografia_e219 import frame
    from scripts.qa_pixels_finais_e405 import accounted_ask
    from src.v4.formatos import revisao_documental as R, ponte_cobertura_filme as PF, direcao_eventos as DE, amostragem_documental as AD
    from src.v4 import evidencia_contexto_e407 as CTX
    from src import caixa
    from PIL import Image
    p, conf, case, tri, needs = _base(path, caso)
    out = Path(saida)
    out.mkdir(parents=True, exist_ok=True)
    livro = conf['livro']
    os.environ['CORINGA_AUTORIZACAO_VISAO'] = livro
    lim = p['limites']['chamadas_visao']
    saldo = O.saldo(livro)
    if caixa.faturamento('gemini') != 'cota' or saldo.get('politica') != 'CONTABILIZACAO_SEM_COTA' or saldo.get('reservas_nao_liquidadas'):
        raise ValueError('E409-DIRIGIDA-RECURSO')
    estado = {'calls': 0, 'stopped': False}
    eventos, cands = [], {}
    # E409: reuse a previous checkpoint of the SAME case (exact bytes by SHA,
    # earlier reviews kept). No re-download, no repeated vision call.
    previo = {}
    ant = os.getenv('CORINGA_E409_CHECKPOINT_ANTERIOR')
    if ant and (Path(ant) / 'revisao-dirigida.json').is_file():
        import hashlib, shutil
        d0 = read(Path(ant) / 'revisao-dirigida.json')
        if d0.get('caso') != caso or d0.get('publicar') is not False:
            raise ValueError('E409-CHECKPOINT-ESCOPO')
        (out / 'originais').mkdir(parents=True, exist_ok=True)
        for nid, cs in d0['candidatos'].items():
            for c in cs:
                a = c.get('aquisicao') or {}
                src = Path(ant) / 'originais' / Path(c.get('local_source', '')).name
                if not src.is_file() or hashlib.sha256(src.read_bytes()).hexdigest() != a.get('sha256'):
                    continue
                dst = out / 'originais' / src.name
                if not dst.exists():
                    shutil.copyfile(src, dst)
                c['local_source'] = str(dst)
                previo[c.get('pagina')] = {'aquisicao': a, 'local_source': str(dst)}
                cands.setdefault(nid, []).append(c)
        print('E409 CHECKPOINT REUTILIZADO', caso, sum(len(v) for v in cands.values()), 'candidatos', len(previo), 'originais', flush=True)

    def ask(prompt, images):
        if estado['stopped'] or estado['calls'] >= lim:
            raise ValueError('E409-DIRIGIDA-LIMITE-VISAO')
        estado['calls'] += 1
        try:
            return accounted_ask(prompt, images)
        except Exception:
            estado['stopped'] = True
            raise

    def persist():
        write(out / 'revisao-dirigida.json', {'publicar': False, 'caso': caso, 'chamadas_visao': estado['calls'], 'interrompido': estado['stopped'],
                                              'eventos': eventos, 'candidatos': cands})

    pedidos = dict(conf['necessidades'])
    # E409: bounded metadata discovery for proven gaps (exact titles, then the
    # same exact-reference route). Never a broad search, never coverage by itself.
    if conf.get('descoberta'):
        pedidos.update(descobrir_titulos(conf['descoberta'], needs))

    def work(t):
        t.max_bytes = min(t.max_bytes, p['limites']['bytes_aquisicao'])
        for nid, ped in pedidos.items():
            n = needs[nid]
            # E411: candidates already acquired by the autonomous engine (any canonical
            # source, not only Commons titles) enter the SAME acquisition/review path.
            rotas = [('video', ped.get('videos') or {}, None), ('foto', {f: None for f in ped.get('fotos') or []}, None)]
            rotas += [('video' if x['candidato']['tipo'] == 'video' else 'foto', {str(x['candidato'].get('titulo') or x['candidato']['pagina']): x.get('inicios')},
                       [{k: v for k, v in x['candidato'].items() if k not in ('aquisicao', 'local_source', 'revisao', 'decisao')}]) for x in ped.get('candidatos') or []]
            for kind, refs, prontos in rotas:
                if not refs:
                    continue
                n2 = {**n, ('referencias_video_commons' if kind == 'video' else 'referencias_fotos_commons'): list(refs)}
                try:
                    found = prontos or (A.referencias_video_commons(n2) if kind == 'video' else A.referencias_fotos_commons(n2))
                except Exception as exc:
                    eventos.append({'need': nid, 'status': 'METADADOS_FALHARAM', 'motivo': type(exc).__name__ + ':' + str(exc)[:120]})
                    persist()
                    continue
                for c in found:
                    from urllib.parse import unquote
                    pag = unquote(c.get('pagina') or '')
                    titulo = next((r for r in refs if pag.endswith(r.replace(' ', '_'))), None) or next(iter(refs))
                    ev = {'need': nid, 'titulo': titulo, 'status': 'PENDENTE'}
                    eventos.append(ev)
                    try:
                        if c.get('pagina') in previo:
                            meta, f = previo[c['pagina']]['aquisicao'], Path(previo[c['pagina']]['local_source'])
                            ev['reuso_checkpoint'] = True
                        else:
                            meta, im, f = Q.sample(c, out / 'originais', t, progressivo=True, necessidade=n)
                        c.update(aquisicao=meta, local_source=str(f))
                        if PF.licenca_documental(c, meta) is None:
                            raise ValueError('E409-DIRIGIDA-LICENCA')
                        ev['status'] = 'BYTES_VERIFICADOS'
                        ev['sha256'] = meta['sha256']
                    except Exception as exc:
                        ev.update(status='AQUISICAO_FALHOU', motivo=type(exc).__name__ + ':' + str(exc)[:160])
                        persist()
                        continue
                    if estado['stopped'] or estado['calls'] >= lim:
                        ev['status'] = 'SEM_COTA_RESTANTE'
                        persist()
                        continue
                    try:
                        if kind == 'foto':
                            with Image.open(f) as raw:
                                img = raw.convert('RGB')
                                img.thumbnail((1280, 1280))
                            m = {'id': c.get('source_id'), 'expected_sha256': meta['sha256'], 'width': meta['width'], 'height': meta['height'],
                                 'duration_s': None, 'local_source': str(f)}
                            q = R.revisar_foto(m, img, n, ask)
                            d = R.decidir(n, c, q, tipo='foto')
                            c.update(revisao=q, decisao=d)
                            ev['status'] = d['estado']
                            ev['motivo'] = d.get('motivo')
                            ev['ocupacao'] = PF.ocupacao_cinematografica({'kind': 'photo', 'candidate': c, 'need': n, 'framing': None})
                        else:
                            revisar_video(c, n, meta, f, refs.get(titulo) or [0.0], ask, ev, frame, DE, AD, R, CTX)
                    except Exception as exc:
                        ev.update(status='REVISAO_FALHOU', motivo=type(exc).__name__ + ':' + str(exc)[:160])
                    finally:
                        cands.setdefault(nid, []).append(c)
                        persist()
        return t.resumo()

    store = Store.connect(livro, os.environ['GH_TOKEN'])
    try:
        consumo = run_reserved(store, 'e409-dirigida-' + caso.replace('_', '-') + '-' + os.environ.get('GITHUB_RUN_ID', 'local') + '-' + os.environ.get('GITHUB_RUN_ATTEMPT', '1'),
                               None, work, transport_factory=lambda max_bytes: Transporte(max_bytes=max_bytes, max_http=160, max_wait=25, max_elapsed=1500))
        write(out / 'consumo-aquisicao.json', consumo)
    finally:
        persist()
        relatorio(case, tri, cands, out)
        print('E409 REVISAO DIRIGIDA', caso, json.dumps({'chamadas': estado['calls'], 'interrompido': estado['stopped'],
              'aprovados': sum(e['status'] == 'PERTINENTE_PRIVADO' for e in eventos), 'eventos': len(eventos)}), flush=True)
        for e in eventos:
            print('   ', e['need'], e['status'], str(e.get('motivo') or '')[:90], str(e.get('titulo'))[:70], e.get('janelas', ''), flush=True)


def revisar_video(c, n, meta, f, inicios, ask, ev, frame, DE, AD, R, CTX):
    m = {'id': c.get('source_id'), 'expected_sha256': meta['sha256'], 'width': meta['width'], 'height': meta['height'],
         'duration_s': meta['duration_s'], 'local_source': str(f)}
    scan = AD.varrer(f, meta['duration_s'], largura_origem=meta['width'], altura_origem=meta['height']) if n['evidencia_visual'] == 'movimento' else None
    if scan:
        c['exploracao_temporal'] = {'varredura_local': {k: v for k, v in scan.items() if k != 'pares'}}
        c['exploracao_temporal']['varredura_local']['tempos_cortes'] = [q['t'] for q in scan['pares'] if q.get('corte') or q.get('corte_inferido')]
    janelas = []
    for a in inicios[:3]:
        span = min(3.8, meta['duration_s'] - a - .05)
        if span < 1.4:
            continue
        if n['evidencia_visual'] == 'movimento' and not AD.janela_acao_admissivel(c.get('exploracao_temporal'), a, span):
            ev.setdefault('janelas_vetadas', []).append(a)
            continue
        frames = [frame(f, a + span * x, width=min(960, max(240, meta['width']))) for x in (0, .5, .9)]
        pk = DE.pacote_observacao(m, a, span, frames, fato_id=n['fatos'][0], necessidade=n['mostrar'], fracoes=(0, .5, .9),
                                  aceita_contexto=CTX.aceita_contexto(n), plataforma=(n.get('ponto_de_vista') or {}).get('plataforma'))
        pk['diagnostico_tecnico'] = DE.diagnosticar_janela(frames)
        janelas.append((pk, frames))
    c['janelas'] = []
    if not janelas:
        ev['status'] = 'SEM_JANELA_ADMISSIVEL'
        return
    lote = DE.revisar_janelas_lote(janelas, ask, evidencia_visual=n['evidencia_visual'], exigir_evidencia_direta=n.get('exigir_evidencia_direta', False))
    c['visao_lote'] = {'chamadas_logicas': lote['chamadas_logicas'], 'imagens_enviadas': lote['imagens_enviadas']}
    eleitos, res = [], []
    for (pk, _), row in zip(janelas, lote['janelas']):
        if 'falha' in row:
            c['janelas'].append({'pacote': pk, 'falha': row['falha']})
            res.append([pk['inicio_s'], 'FALHA_FORMATO'])
            continue
        q = {**row['revisao'], 'sha256_origem': meta['sha256'], 'necessidade_id': n['id']}
        d = R.decidir(n, c, q, tipo='video')
        pk['revisao_assistida'] = q
        c['janelas'].append({'pacote': pk, 'decisao': d})
        res.append([pk['inicio_s'], d['estado'], d.get('motivo')])
        if d['estado'] == 'PERTINENTE_PRIVADO':
            sel = DE.candidato_revisado(pk, m, fato_id=n['fatos'][0])
            if sel['estado'] == 'CANDIDATO_PERTINENTE':
                eleitos.append((pk, sel, d))
    ev['janelas'] = res
    if eleitos:
        pk, sel, d = eleitos[0]
        c['selecao_janela'] = sel
        c['decisao'] = d
        ev['status'] = 'PERTINENTE_PRIVADO'
    else:
        last = next((x['decisao'] for x in reversed(c['janelas']) if 'decisao' in x), None)
        c['decisao'] = last or {'estado': 'INSUFICIENTE', 'motivo': 'SEM_JANELA_PERTINENTE'}
        ev['status'] = c['decisao']['estado']
        ev['motivo'] = c['decisao'].get('motivo')


GENERICOS = {'aerial', 'image', 'photo', 'view', 'from', 'with', 'river', 'field', 'harvest', 'satellite', 'landsat', 'modis'}


def descobrir_titulos(desc, needs):
    """Exact Commons titles for proven gaps from catalogue metadata, best vertical first."""
    from src.v4.aquisicao_documental import Transporte
    from src.v4 import descoberta_universal_rotas_e407 as DU
    t = Transporte(max_http=60, max_bytes=20_000_000, max_wait=15, max_elapsed=240)
    out = {}
    for nid, qs in desc.items():
        tit = []
        portfolio=[]
        for q in qs:
            try:
                leads, _ = DU.descobrir(q, t, Path('/tmp/e409-desc') / f'{nid}-{abs(hash(q))}.json')
                portfolio.extend(leads)
            except Exception:
                continue
            # E409: a lead is a candidate only if its TITLE carries a specific
            # term of the query (run 49446445020 spent 2 calls on Moynaq photos
            # returned for 'cotton Karakalpakstan' by description match).
            termos = [w for w in re.findall(r'[a-z0-9]+', q.lower()) if len(w) > 3 and w not in GENERICOS]
            for x in leads:
                wh = DU.DIMENSOES.get(x['id'])
                titulo = str(x['title']).lower()
                if not termos or not all(w in titulo for w in termos[:1]) or not any(w in titulo for w in termos):
                    continue
                if x.get('provider')=='commons' and x['kind'] == 'image' and wh and DU.capacidade_vertical('image', *wh) == 'capaz' and titulo.endswith(('.jpg', '.jpeg', '.png')):
                    tit.append('File:' + x['title'])
        out[nid] = {'fotos': list(dict.fromkeys(tit))[:2]}
        # Explicitly retain independent-domain leads for acquisition/rights
        # routing instead of silently discarding all but Commons.
        from src.v4 import descoberta_universal_e407 as U
        write(Path(os.getenv('CORINGA_E410_DISCOVERY_OUTPUT','stage_documental/e410-directed')) / (nid+'-web-leads.json'), {'publish':False,'coverage_credit':False,'needs':nid,'leads':U.dedupe(portfolio)})
        print('E409 DESCOBERTA', nid, out[nid], flush=True)
    return out


def relatorio(case, tri, cands, out):
    """Report in the planner's format: reviewed rows, ATLAS delegations, gaps."""
    rows = []
    for n in tri:
        i = n['id']
        cs = cands.get(i, [])
        row = {'necessidade_id': i, 'fatos': n['fatos'], 'publicar': False, 'pronto_para_render': False, 'tentativas': len(cs)}
        if n['necessidade'] == 'territorio':
            row['estado'] = 'DELEGAR_ATLAS'
        elif cs:
            row['estado'] = 'CANDIDATO_PRIVADO_REVISADO'
            row['rodadas'] = [{'rodada': 1, 'pesquisa': {'id': i, 'buscas': [], 'candidatos': cs}, 'cobertura': {'tentativas': len(cs), 'trilha': []}}]
            ok = [c for c in cs if (c.get('decisao') or {}).get('estado') == 'PERTINENTE_PRIVADO']
            if ok:
                row['selecionado'] = [ok[0]['fonte'], ok[0].get('source_id') or ok[0]['url']]
            else:
                row['estado'] = 'LACUNA_PENDENTE'
        else:
            row['estado'] = 'LACUNA_PENDENTE'
        rows.append(row)
    from src.v4.formatos import asset_first_e405 as AF
    rep = {'case': case, 'triagem': tri, 'cobertura': rows, 'publish': False, 'asset_first': AF.director_portfolio(case, tri, rows)}
    write(out / 'revisao.json', rep)
    return rep


def planejar(path, caso, saida):
    """Strict capacity from the real planner over the reviewed report (no voice)."""
    from src.v4.formatos import ponte_cobertura_filme as P
    from src.v4.formatos.plano_adaptativo_e405 import choose
    out = Path(saida)
    rep = read(out / 'revisao.json')
    case = rep['case']

    def bridge(r, c, **kw):
        return P.preparar_cobertura(r, c, **kw)
    r2, c2, chosen, gate, editorial = choose(rep, case, bridge)
    res = {'publicar': False, 'caso': caso, 'motivo': gate.get('motivo'), 'capacidade_s': gate.get('capacidade_s'),
           'capacidade_viavel_s': editorial.get('feasible_capacity_s'), 'nucleo_ausente': editorial.get('missing_core_units'),
           'unidades_selecionadas': editorial.get('selected_units'), 'unidades_puladas': editorial.get('skipped_units'),
           'palavras': editorial.get('speech_words'), 'cobertos': gate.get('cobertos'), 'total': gate.get('total'),
           'narracao_liberavel': bool(gate.get('pronto_para_tts')), 'nota': 'sem voz: tempos de fala ESTIMADOS'}
    write(out / 'planejamento.json', res)
    print('E409 PLANEJAMENTO', caso, json.dumps(res, ensure_ascii=False)[:1500], flush=True)
    return res


if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'livros':
        livros(sys.argv[2])
    elif cmd == 'executar':
        executar(sys.argv[2], sys.argv[3], sys.argv[4])
    elif cmd == 'planejar':
        planejar(sys.argv[2], sys.argv[3], sys.argv[4])
    else:
        raise SystemExit(2)
