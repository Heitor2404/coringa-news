"""UM comando -> documentário factual com planejamento pronto para o compositor canônico (E451, frente Claude).

python -m scripts.e451_documentario "Quero um vídeo sobre X" <saida> [minutos] [--cache DIR]

documentos -> consultas concretas -> acervo do tema (licença antes do download) -> inventário descrito às cegas -> CICLO:
  redator local (aberturas para os vídeos com ação + frases) -> juízo do par + revisão canônica -> planejador canônico;
  o que cair em qualquer ponto volta ao redator com o motivo, e o arquivo livre concorre de novo
-> montagem do arco -> planejador e compositor canônicos (prévia muda) -> estado.
R$ 0: dois modelos locais em CPU, nunca juntos. Sem GPU, voz, API ou publicação. `--cache DIR` guarda originais, descrições,
textos e revisões pelo conteúdo: outra execução não baixa, não escreve e não julga de novo o que já foi feito.
"""
import copy
import json
import math
import os
import sys
import time
from pathlib import Path

from scripts.e426_recuperar import gravar, ler
from scripts.e444_documentario import garantir_ingles, guardar_cache, janelas_admissiveis, nomes_proprios, passagens_curtas, restaurar_cache

VERSAO = 'e451-v1'
TAXA, PLANO_S = 2.6, 3.8
MIN_S, ALVO_S, TETO_S = 60.0, 76.0, 79.0


class Modelos:
    """Um servidor por vez: a memória do runner não comporta os dois. Troca só quando a pergunta muda de tipo e não está no cache."""

    def __init__(self, vlm, texto, pasta):
        self.vlm, self.texto_dir, self.pasta, self.atual, self.nome, self.trocas, self.tempos = vlm, texto, Path(pasta), None, None, 0, {'visao': [], 'texto': []}

    def _abrir(self, nome):
        if self.nome == nome:
            return self.atual
        self.fechar()
        from scripts.e426_modelo_local import Local, Texto
        l = Local(self.vlm, self.pasta / 'visao.log', ctx=16384, timeout=1500) if nome == 'visao' else Texto(self.texto_dir, self.pasta / 'texto.log', ctx=40960, timeout=3600)
        self.atual, self.nome, self.trocas = l.__enter__(), nome, self.trocas + 1
        return self.atual

    def fechar(self):
        if self.atual is not None:
            self.atual.__exit__()
        self.atual = self.nome = None

    def visao(self, imagens, texto, schema, *, max_tokens=420):
        t = time.monotonic()
        r = self._abrir('visao')(imagens, texto, schema, max_tokens=max_tokens)
        self.tempos['visao'].append(round(time.monotonic() - t, 1))
        return r

    def texto(self, prompt, schema, max_tokens):
        t = time.monotonic()
        l = self._abrir('texto')
        try:
            r = l([], prompt, schema, max_tokens=max_tokens)
        except ValueError as e:
            if 'TRUNCADO' not in str(e):
                raise
            r = l([], prompt, schema, max_tokens=2 * max_tokens)
        self.tempos['texto'].append(round(time.monotonic() - t, 1))
        return r


def fala_s(t):
    return len(t.split()) / TAXA


def completar(f, por):
    """Frase conferida -> frase no contrato do compilador canônico; a direção visual vem do ARQUIVO."""
    from src.v4.acervo_primeiro_e444 import mostrar_en
    it = por[f['acervo'][0]]
    return {**f, 'central': False, 'reserva': False, 'mostrar_en': mostrar_en(it), 'consultas_en': [it['titulo'][:78] or 'file'], 'alternativas_en': [],
            'evidencia': 'movimento' if it['tipo'] != 'foto' else 'estatica', 'rota_nativa': 'nenhuma', 'lugar_en': None}


def aparar(ordem, frases, provas, centrais, teto=TETO_S):
    """Fala acima do teto: sai primeiro o contexto, do fim para o começo; abertura e núcleo nunca saem aqui."""
    ordem = list(ordem)
    while sum(fala_s(frases[i]['texto']) for i in ordem) > teto:
        soltas = [i for i in ordem[1:-1] if i not in centrais]
        if not soltas:
            break
        ordem.remove(max(soltas, key=lambda i: (-frases[i].get('interesse', 3), all(p['grau'] == 'contexto' for p in provas[i]), ordem.index(i))))
    return ordem


def compositor_recebe(c):
    """O arquivo passaria na preparação do compositor? Mesma regra dele (`filme_editorial`: hospedeiro conhecido ou recibo próprio).
    Golden Gate (run 51186932528): foto do Flickr via Openverse provada e só recusada no fim, F-FIXTURE-NAO-AUTORIZADA."""
    from urllib.parse import urlsplit
    from src.v4.formatos import filme_editorial as F, ponte_cobertura_filme as P
    if urlsplit(str(c.get('pagina') or '')).hostname == 'commons.wikimedia.org':
        return True
    try:
        a = P.licenca_documental(c, c.get('aquisicao') or {})
        return bool(a and (F.recibo_documental_valido({**a, 'media_type': 'photo' if c.get('tipo') == 'foto' else 'video'})
                           or urlsplit(str(c.get('pagina') or '')).hostname in ('www.nist.gov', 'svs.gsfc.nasa.gov', 'science.nasa.gov', 'www.usgs.gov')))
    except Exception:
        return False


SEM_RECIBO = ('openverse', 'inaturalist', 'web_licenciada', 'smithsonian')


def retomar(pasta, fm):
    """Banco de provas: frases já provadas de um pacote anterior voltam com a MESMA necessidade, os mesmos bytes e a mesma
    revisão. Muda a passagem, muda o arquivo ou falta o original: a prova não volta."""
    import hashlib
    import shutil
    from src.v4 import redacao_e451 as RD
    p = Path(pasta)
    rot, rev = ler(p / 'roteiro-e451.json'), ler(p / 'estagio/revisao.json')
    tri = {n['id']: n for n in rev['triagem']}
    un = rev['case']['editorial_asset_first']['review_units']
    cc = {q['necessidade_id']: q['rodadas'][0]['pesquisa']['candidatos'][0] for q in rev['cobertura'] if q['necessidade_id'].startswith('e426-') and q.get('rodadas')}
    textos = {x['texto']: x['id'] for x in fm.ps}
    d = p / 'diario-e451.json'
    houve = next((x.get('aberturas') for x in reversed(ler(d)) if x['etapa'] == 'PROVAS'), 0) if d.is_file() else 0
    voltou = 0
    for k, f in enumerate(rot['frases']):
        i = int(f['unidade'][1:].split(':')[0]) - 1
        ids = [textos.get(x['texto']) for x in f['passagens']]
        provas = []
        for nid, u in un.items():
            c = cc.get(nid)
            if u != f['unidade'] or c is None or not compositor_recebe(c):
                continue
            o = p / 'estagio/originais' / Path(c['local_source']).name
            sha = c['aquisicao']['sha256']
            if not o.is_file() or hashlib.file_digest(o.open('rb'), 'sha256').hexdigest() != sha:
                continue
            d = fm.est / 'originais' / o.name
            if not d.exists():
                shutil.copyfile(o, d)
            c['local_source'] = str(d)
            ini = (c['juizos_locais'][-1].get('inicio_s') if c.get('juizos_locais') else None)
            it = next((x for x in fm.inv if x['sha256'] == sha and x.get('inicio_s') == ini), None)
            if it is None:
                it = {'id': f'r{len(fm.inv) + 1}', 'chave': c.get('pagina') or c['url'], 'pagina': c.get('pagina'), 'tipo': c['tipo'], 'titulo': str(c.get('titulo')), 'descricao': str(c.get('descricao') or '')[:220],
                      'duracao_s': float(c['aquisicao'].get('duration_s') or 0), 'inicio_s': ini, 'mudanca': 0., 'cego': c['juizos_locais'][-1]['cego'], 'sha256': sha, 'local_source': str(d), 'candidato': c}
                fm.inv.append(it)
                fm.por[it['id']] = it
                fm.cand.setdefault(it['chave'], c)
            provas.append({'item': it['id'], 'need': tri[nid], 'cc': c, 'grau': (c.get('decisao') or {}).get('grau_evidencia')})
        ja = [x for x in fm.cobertas() if set(fm.frases[x]['passagens']) & set(ids) or RD.parecidas(fm.frases[x]['texto'], f['texto'])]
        if not provas or not all(ids) or RD.defeitos_de_texto(f['texto']) or ja:
            continue
        while len(fm.frases) <= i:
            fm.frases.append({'texto': '', 'papel': 'contexto', 'central': False, 'reserva': False, 'passagens': [], 'sujeito': 'vazio', 'mostrar_en': '', 'consultas_en': [], 'alternativas_en': [],
                              'evidencia': 'estatica', 'rota_nativa': 'nenhuma', 'lugar_en': None, 'acervo': []})
        fm.frases[i] = {**completar({'texto': f['texto'], 'papel': 'contexto', 'passagens': ids, 'sujeito': tri[next(n for n, u in un.items() if u == f['unidade'])].get('sujeito') or fm.res['assunto'],
                                     'acervo': [x['item'] for x in provas], 'conferencia': 'SUSTENTA', 'visivel': f.get('visivel'), 'interesse': f.get('interesse', 3)}, fm.por),
                        **({'gancho': True, 'evidencia': 'movimento'} if f.get('gancho', k == 0 and bool(houve)) and provas[0]['grau'] == 'direta' and provas[0]['need']['evidencia_visual'] == 'movimento' else {})}
        fm.provas[i] = provas
        voltou += 1
    return voltou


def espalhar(itens):
    """Alterna séries (mesmo começo de título) para o lote não ser dez vezes a mesma vista."""
    import re
    filas = {}
    for x in itens:
        filas.setdefault(re.sub(r'[\d\W_]+', ' ', x['titulo'].lower()).strip()[:16], []).append(x)
    out = []
    while filas:
        for k in list(filas):
            out.append(filas[k].pop(0))
            if not filas[k]:
                del filas[k]
    return out


class Filme:
    """Estado do ciclo: frases (índice estável), provas por frase e arquivos em uso."""

    def __init__(self, res, ps, inv, caso_id, est, cand):
        self.res, self.ps, self.inv, self.caso_id, self.est, self.cand = res, ps, inv, caso_id, est, cand
        self.por = {x['id']: x for x in inv}
        self.frases, self.provas, self.recusas, self.sem_quadro = [], {}, [], set()
        self.titulo = res['assunto'][:60]

    def usados(self):
        return {p['item'] for ps in self.provas.values() for p in ps}

    def cobertas(self):
        return [i for i, f in enumerate(self.frases) if self.provas.get(i) and PLANO_S * len(self.provas[i]) >= fala_s(f['texto']) - .25]

    def segundos(self):
        return sum(fala_s(self.frases[i]['texto']) for i in self.cobertas())

    def aberturas(self):
        return [i for i in self.cobertas() if self.frases[i].get('gancho') and self.provas[i][0]['grau'] == 'direta']

    def textos_provados(self):
        return [self.frases[i]['texto'] for i in self.cobertas()]

    def relatorio(self, seq, centrais=()):
        from scripts.e426_documentario import relatorio_inicial
        from src.v4.autonomia_e411 import editorial as ED
        for i, f in enumerate(self.frases):
            f['central'] = i in centrais
        caso = ED.compilar(self.caso_id, self.res, self.ps, {'titulo': self.titulo, 'pergunta': '', 'frases': self.frases}, sequencia=seq)
        caso['planning_status'] = 'E451_ACERVO_VERIFICADO_SEM_VOZ'
        return caso, relatorio_inicial(caso, self.est)

    def montar(self, seq, centrais, fabrica):
        """Caso canônico só com o que foi provado; a mesma prova é anexada, nunca refeita."""
        from src.v4.autonomia_e411 import editorial as ED
        caso, rep = self.relatorio(seq, centrais)
        ED.validar_caso(caso)
        rc = fabrica(rep)
        for i in seq:
            for p in self.provas[i]:
                rc.anexar(copy.deepcopy(p['need']), f'f{i + 1}:1', copy.deepcopy(p['cc']))
        return rep

    def centrais(self, abre):
        """Núcleo: a abertura e até 3 frases cuja AFIRMAÇÃO se vê e com prova direta nas duas revisões."""
        ds = [i for i in self.cobertas() if i != abre and self.frases[i].get('visivel') == 'afirmacao' and all(p['grau'] == 'direta' for p in self.provas[i])]
        return [abre] + ds[:3]


def planejar(rep):
    """Planejador canônico, sem render: (editorial, gate, necessidades recusadas por motivo)."""
    from src.v4.formatos import ponte_cobertura_filme as P
    from src.v4.formatos.plano_adaptativo_e405 import choose
    _, _, _, gate, ed = choose(rep, rep['case'], lambda r, c, **k: P.preparar_cobertura(r, c, **k))
    fora = {x['id']: x['motivo'] for x in gate.get('lacunas') or [] if x['id'] != 'filme'}
    return ed, gate, fora


def blocos_da_preparacao(msg):
    try:
        return {b['cena']: b['codigo'] for b in json.loads(msg[msg.index('['):]) if b.get('cena') and b.get('codigo')}
    except (ValueError, KeyError, TypeError):
        return {}


def conferir_tela(rep, est, saida):
    """Pré-voo do compositor sem render: os mesmos props e o mesmo inspetor de tela que o handoff do compositor exige.
    Devolve {necessidade: erros}. Reprovou na tela = prova que não serve para este quadro; o redator recebe de volta."""
    import shutil
    from scripts.e413_consolidar import executar as consolidar
    gravar(est / 'revisao.json', rep)
    out = Path(saida) / 'prevoo'
    shutil.rmtree(out, ignore_errors=True)
    try:
        con = consolidar(est, out, rede=True, render=False)
    except ValueError as e:                              # a preparação do compositor recusa a cena: é prova a trocar, não fim do processo
        ruins = blocos_da_preparacao(str(e))
        if not ruins:
            raise
        return {'full': False, 'tela': 'PREPARACAO'}, ruins
    f = out / 'inspecao-tela.json'
    if not f.is_file():
        return con, {}
    return con, {c['id']: ','.join(c['erros']) for c in ler(f)['cenas'] if c['erros']}


def executar(comando, saida, minutos=300, cache=None, anterior=None):
    from scripts.e413_consolidar import executar as consolidar
    from scripts.e426_documentario import estado_final
    from scripts.e426_homologar import quadros_de
    from scripts.e426_modelo_local import identidade
    from scripts.e426_sonda import do_tema
    from src.v4 import acervo_primeiro_e444 as A, recuperador_e426 as R, redacao_e451 as RD
    from src.v4.aquisicao_documental import Transporte
    from src.v4.autonomia_e411 import pesquisa as PQ
    from src.v4.autonomia_e411.aquisicao import Aquisidor
    from src.v4.revisor_local_e426 import Revisor, mudanca

    t0 = time.monotonic()
    prazo = lambda: minutos * 60 - (time.monotonic() - t0)
    saida = Path(saida)
    est = saida / 'estagio'
    (est / 'originais').mkdir(parents=True, exist_ok=True)
    diario = []
    nota = lambda etapa, **k: (diario.append({'t': round(time.monotonic() - t0), 'etapa': etapa, **k}), gravar(saida / 'diario-e451.json', diario),
                               print('E451', etapa, json.dumps(k, ensure_ascii=False, default=str)[:1500], flush=True))

    def fim(estado, faltas, **k):
        r = {'schema': 'coringa.e451.estado.v1', 'estado': estado, 'faltas': faltas, 'comando': comando, 'publicar': False, 'custo_usd': 0, 'tempo_s': round(time.monotonic() - t0), 'versao': VERSAO, **k}
        gravar(saida / 'estado.json', r)
        print('E451-ESTADO', json.dumps(r, ensure_ascii=False, default=str)[:2500], flush=True)
        return r

    # 1. documentos
    assunto = PQ.interpretar(comando)
    res = None
    for volta in range(5):                               # Wikipédia ocupada não é assunto sem documento (run 51134715456, Golden Gate: desistiu em 0 s)
        wiki = PQ.Wikipedia(Transporte(max_http=60, max_bytes=40_000_000, max_wait=30, max_elapsed=400).get)
        try:
            res = garantir_ingles(PQ.resolver(assunto, wiki), assunto, wiki)
            if any(a['lang'] == 'en' for a in res['principais']) or volta == 4:
                break
        except Exception as e:
            erro = type(e).__name__ + ':' + str(e)[:160]
        time.sleep(15 * (volta + 1))
    if res is None:
        return fim('BLOQUEADO', ['SEM_DOCUMENTO:' + erro])
    ps = PQ.passagens(res)
    caso_id = PQ.slug(res['assunto_en'])
    nota('DOCUMENTOS', assunto=assunto, assunto_en=res['assunto_en'], artigos=res['artigos_interesse'], passagens=len(ps))

    anteriores, cj = restaurar_cache(cache, est)
    ids = identidade(os.environ['VLM'])
    cert = Path('benchmarks/e426/homologacao.json')
    homol = cert.is_file() and ler(cert).get('modelo') == ids and ler(cert).get('aprovado') is True
    m = Modelos(os.environ['VLM'], os.environ['TEXTO'], 'out')
    peso = next(iter(ler('benchmarks/e451/pesos.json').values()), 'sem-sha')[:16]
    red = RD.Redator(m.texto, peso, cj)
    rev = Revisor(lambda im, t, s: m.visao(im, t, s), modelo=ids, cache=cj)
    inv = []
    try:
        # 2. acervo do tema com as coisas concretas que os documentos citam
        try:
            extras = red.consultas(res, passagens_curtas(ps, [], res['assunto_en'], 14000))
        except Exception as e:
            extras = []
            nota('CONSULTAS_FALHA', motivo=type(e).__name__ + ':' + str(e)[:160])
        al = A.alvo(res['assunto_en'], [assunto])
        al['frases'] = [{t[:5] for t in PQ.termos(q)} for q in extras if len(PQ.termos(q)) >= 2]
        base = list(dict.fromkeys([res['assunto_en'], ' '.join(nomes_proprios(assunto)) or assunto, *extras, *[a['titulo'] for a in res['relacionados']]]))
        f_tema = Path(cache) / 'acervo-tema-e451.json' if cache else None
        tema = ler(f_tema) if f_tema and f_tema.is_file() else do_tema(base, max_categorias=8, max_arquivos=700)
        gravar(est / 'acervo-tema.json', tema)
        if f_tema:
            gravar(f_tema, tema)
        aq = Aquisidor(est, res['assunto_en'], teto_bytes=6_000_000_000)
        try:
            aq.buscar(list(dict.fromkeys([res['assunto_en'], *extras]))[:7], ('video', 'foto'))
        except Exception as e:
            nota('ROTAS_FALHA', motivo=type(e).__name__ + ':' + str(e)[:120])
        outras = [p['c'] for p in aq.pool.values() if not str(p['c'].get('fonte') or '').startswith('commons') and p['c'].get('fonte') not in SEM_RECIBO and p['c'].get('grau_maximo') != 'contexto'
                  and R.comercial(p['c']) and A.relevancia(A.de_rota(p['c']), al) > 0]
        via = A.viabilidade(tema['arquivos'], al, R.utilizavel, outras)
        nota('ACERVO_TEMA', consultas=extras, **via, outras_rotas={f: sum(c.get('fonte') == f for c in outras) for f in {c.get('fonte') for c in outras}})
        if not via['viavel']:
            return fim('BLOQUEADO', ['ACERVO_INSUFICIENTE'], viabilidade=via)

        # 3. inventário verificado (o que já foi baixado e descrito entra sem rede)
        anteriores = [it for it in anteriores if (it['tipo'] == 'foto' or it.get('janelas_v') == 2) and A.relevancia({'t': it.get('arquivo') or it['titulo'], 'desc': it.get('descricao')}, al) > 0]
        R.semear(aq, [{**it['candidato'], 'local_source': it['local_source']} for it in anteriores if it.get('candidato')])
        ativos = {a['chave'] for a in aq.ativos}
        anteriores = [{**it, 'candidato': {**it['candidato'], 'local_source': it['local_source']}} for it in anteriores if it['chave'] in ativos]
        en = next((a for a in res['principais'] if a['lang'] == 'en'), res['principais'][0])
        ja = {it.get('arquivo') for it in anteriores}
        fila = [x for x in A.escolher(tema['arquivos'], al, R.utilizavel, n=260) if x['t'] not in ja]
        diretos = [c for c in outras if (c.get('pagina') or c.get('url')) not in ativos][:60]
        notas = red.triar(res, en['texto'], extras, [(A.nome(x), str(x.get('desc') or '')) for x in fila] + [(str(c.get('titulo') or ''), str(c.get('descricao') or '')) for c in diretos])
        nf, nd = notas[:len(fila)], notas[len(fila):]
        ordenar = lambda xs, ns, vid: [x for _, _, x in sorted(((-n, k, x) for k, (x, n) in enumerate(zip(xs, ns)) if n and vid(x)), key=lambda z: z[:2])]
        ev = lambda c: c.get('tipo') == 'video'
        videos, fotos = ordenar(fila, nf, A.video), ordenar(fila, nf, lambda x: not A.video(x))
        dv, df = ordenar(diretos, nd, ev), ordenar(diretos, nd, lambda c: not ev(c))
        nota('TRIAGEM', candidatos=len(notas), homonimos_ou_inuteis=notas.count(0), videos=len(videos) + len(dv), fotos=len(fotos) + len(df))
        inventario = A.Inventario(aq, rev, resolver=R.resolver_commons, quadros=quadros_de, janelas=janelas_admissiveis, comercial=R.comercial, mudanca=mudanca,
                                  log=lambda *a: print(*a, flush=True))
        # vídeo primeiro: sem vídeo com ação não há abertura, e a pauta para aqui em vez de descrever cem fotos
        inv = inventario.montar(videos[:45], max(600, min(prazo() * .25, 4200)), diretos=dv[:25], anteriores=anteriores)
        guardar_cache(cache, inv, cj)
        acao = sum(A.em_movimento(x) for x in inv)
        nota('VIDEOS', itens=sum(x['tipo'] != 'foto' for x in inv), com_acao=acao, motivos=aq.resumo().get('motivos'))
        if not acao:
            return fim('BLOQUEADO', ['SEM_VIDEO_COM_ACAO_PARA_ABRIR'], inventario=len(inv), viabilidade=via)
        faltam = max(0, 78 - sum(x['tipo'] == 'foto' for x in inv))
        if faltam:
            inv = inventario.montar(fotos[:faltam], max(600, min(prazo() * .25, 4200)), diretos=df[:15], anteriores=inv)
        guardar_cache(cache, inv, cj)
        cand = {a['chave']: a['candidato'] for a in aq.ativos}
        inv = [x for x in inv if x['chave'] in cand and compositor_recebe(cand[x['chave']])]
        inv, homonimos = A.mesma_entidade(lambda im, t, s: m.visao(im, t, s, max_tokens=120), inv,
                                          res['assunto_en'] + (' (its named parts and events count as the subject: ' + ', '.join(extras) + ')' if extras else ''), en['texto'][:600], cj)
        acao = sum(A.em_movimento(x) for x in inv)
        nota('INVENTARIO', itens=len(inv), videos=sum(x['tipo'] != 'foto' for x in inv), com_acao=acao, homonimos=len(homonimos), reaproveitados=len(anteriores), recusas=len(inventario.recusas),
             aquisicao=aq.resumo())
        if len(inv) < 18 or not acao:
            return fim('BLOQUEADO', ['INVENTARIO_INSUFICIENTE'], inventario=len(inv), viabilidade=via)

        # 4. ciclo: escrever -> provar -> planejar -> devolver o que caiu
        pc = passagens_curtas(ps, inv, res['assunto_en'], 15000)
        fm = Filme(res, ps, inv, caso_id, est, cand)
        if anterior and (Path(anterior) / 'roteiro-e451.json').is_file():
            nota('BANCO_DE_PROVAS', voltaram=retomar(anterior, fm), fala_s=round(fm.segundos(), 1), aberturas=len(fm.aberturas()))
        fabrica = lambda rep, diario_rc=None: R.Recuperador(rep, est, local=m.visao, revisor=rev, aquisidor=aq, homologado=homol, prazo_s=10 ** 6, diario=diario_rc if diario_rc is not None else [],
                                                            janelas=janelas_admissiveis)
        conta, gastos, tent = {}, {}, {}
        log_rc, st, ordem, centrais, rodada = [], None, [], [], 0
        reserva = 1500                                   # prévia, arquivo e entrega

        def provar(novas):
            """Juízo + revisão canônica de cada frase, na ordem de preferência dos arquivos dela."""
            if not novas:
                return
            _, rep = fm.relatorio(novas)
            rc = fabrica(rep, log_rc)
            rc.conta = conta
            for i in novas:
                f = fm.frases[i]
                if prazo() < reserva or (not f.get('gancho') and fm.segundos() >= ALVO_S + 8) or (f.get('gancho') and len(fm.aberturas()) >= 2):
                    f['pulada'] = True
                    continue
                for n, a in enumerate(f['acervo']):
                    if PLANO_S * len(fm.provas.get(i, [])) >= fala_s(f['texto']) - .25:
                        break
                    if a in fm.usados() or a in fm.sem_quadro:
                        continue
                    it, c = fm.por[a], cand[fm.por[a]['chave']]
                    l = {'unidade': f'f{i + 1}:1', 'fala': f['texto'], 'falta_s': PLANO_S, 'sem_prova': True, 'nucleo': bool(f.get('gancho')), 'movimento': bool(f.get('gancho'))}
                    try:
                        e, mo, cc, need = rc.provar(l, A.tiro(it), c, c['aquisicao'], c['local_source'], it['inicio_s'], n, aceitar_contexto=not f.get('gancho'))
                    except Exception as x:
                        e, mo, cc, need = 'FALHA_REVISAO', type(x).__name__ + ':' + str(x)[:160], None, None
                    rc.nota(etapa='REVISAO', gancho=bool(f.get('gancho')), unidade=l['unidade'], rodada=rodada, estado=e, motivo=mo, fala=f['texto'], titulo=it['titulo'][:70], sha256=it['sha256'], inicio=it['inicio_s'])
                    if e == 'PROVADO':
                        fm.provas.setdefault(i, []).append({'item': a, 'need': need, 'cc': cc, 'grau': (cc.get('decisao') or {}).get('grau_evidencia')})
                    else:
                        fm.recusas.append({'texto': f['texto'], 'arquivo': it['titulo'][:60], 'motivo': f'{e}:{mo}'[:140]})
                if i not in fm.cobertas():
                    fm.provas.pop(i, None)               # meia prova não cobre a frase: os arquivos voltam a ficar livres
            guardar_cache(cache, inv, cj)

        from src.v4.desempenho_e452 import Progresso
        progresso = Progresso()
        while rodada < 9 and prazo() > reserva:
            rodada += 1
            livres = [x for x in inv if x['id'] not in fm.usados() and x['id'] not in fm.sem_quadro]
            novas = []
            if not fm.aberturas():
                g_livres = sorted((x for x in livres if tent.get(x['id'], 0) < 3), key=lambda x: tent.get(x['id'], 0))
                for x in [x for x in g_livres if A.em_movimento(x)][:10]:
                    tent[x['id']] = tent.get(x['id'], 0) + 1
                g = red.ganchos(res, pc, g_livres, n=10, ja=[f['texto'] for f in fm.frases if f.get('gancho')])
                for f in g:
                    fm.frases.append({**completar(f, fm.por), 'gancho': True, 'evidencia': 'movimento'})
                    novas.append(len(fm.frases) - 1)
                nota('GANCHOS', rodada=rodada, opcoes=[(f['texto'], fm.por[f['acervo'][0]]['titulo'][:40], f['visivel']) for f in g])
            falta = ALVO_S + 6 - fm.segundos()
            if falta > 3:
                # arquivo -> frase: quem ainda não foi tentado primeiro; duas recusas aposentam o arquivo para o corpo do filme
                n = min(36, max(8, math.ceil(falta / 3.4 / .5)))
                corpo = sorted((x for x in livres if gastos.get(x['id'], 0) < 2), key=lambda x: (gastos.get(x['id'], 0), x['tipo'] == 'foto' and rodada > 1, inv.index(x)))
                corpo = espalhar(corpo)[:n]
                fs = red.por_arquivo(res, ps, corpo, ja=fm.textos_provados() + [fm.frases[i]['texto'] for i in novas],
                                     usadas={p for i in fm.cobertas() for p in fm.frases[i]['passagens']})
                for x in corpo:
                    gastos[x['id']] = gastos.get(x['id'], 0) + 1
                for f in fs:
                    fm.frases.append(completar(f, fm.por))
                    novas.append(len(fm.frases) - 1)
                nota('FRASES', rodada=rodada, arquivos=len(corpo), aceitas=[(f['texto'], fm.por[f['acervo'][0]]['titulo'][:40], f['visivel']) for f in fs], conferencia=[x for x in red.log if x['acao'] == 'CONFERENCIA'][-3:])
            if not novas:
                nota('SEM_FRASES_NOVAS', rodada=rodada)
                if progresso.observar(fm.segundos(), len(fm.aberturas())):
                    nota('E452_ESTAGNACAO', rodada=rodada, motivo='SEM_PROGRESSO_EM_DUAS_RODADAS')
                    break
                if not [x for x in livres if gastos.get(x['id'], 0) < 2]:
                    break
                continue
            provar(novas)
            ab = fm.aberturas()
            nota('PROVAS', rodada=rodada, aberturas=len(ab), frases=len(fm.cobertas()), fala_s=round(fm.segundos(), 1), graus=[p['grau'] for x in fm.provas.values() for p in x].count('direta'), revisao=dict(conta),
                 recusas=[x for x in fm.recusas[-6:]])
            if not ab:
                if progresso.observar(fm.segundos(), len(ab)):
                    nota('E452_ESTAGNACAO', rodada=rodada, motivo='SEM_PROGRESSO_EM_DUAS_RODADAS')
                    break
                continue
            # o planejador canônico olha tudo que foi provado; o que ele recusar libera a frase e fica registrado
            for _ in range(4):
                ab = fm.aberturas()
                if not ab:
                    break
                abre = ab[0]
                centrais = fm.centrais(abre)
                seq = [abre] + [i for i in fm.cobertas() if i != abre]
                ed, gate, fora = planejar(fm.montar(seq, centrais, fabrica))
                ruins = [(i, p) for i in seq for p in fm.provas[i] if p['need']['id'] in fora]
                nota('PLANO', rodada=rodada, frases=len(seq), capacidade_s=ed.get('verified_capacity_s'), fala_palavras=ed.get('speech_words'), pronto=gate.get('pronto_para_tts'), motivo=gate.get('motivo') or ed.get('reason'),
                     recusadas={k: v for k, v in list(fora.items())[:12]})
                if not ruins:
                    break
                for i, p in ruins:
                    if p in fm.provas.get(i, []):
                        fm.provas[i].remove(p)
                    fm.sem_quadro.add(p['item'])
                    fm.recusas.append({'texto': fm.frases[i]['texto'], 'arquivo': fm.por[p['item']]['titulo'][:60], 'motivo': 'PLANEJADOR:' + fora[p['need']['id']]})
                for i in {i for i, _ in ruins}:
                    if i not in fm.cobertas():
                        fm.provas.pop(i, None)
            guardar_cache(cache, inv, cj)
            if progresso.observar(fm.segundos(), len(fm.aberturas())):
                nota('E452_ESTAGNACAO', rodada=rodada, motivo='SEM_PROGRESSO_EM_DUAS_RODADAS')
                break
            if fm.aberturas() and fm.segundos() >= MIN_S + 4:
                # 5. arco: ordem e cortes do redator; texto aprovado não muda; a mesma origem nunca volta no tempo
                abre = fm.aberturas()[0]
                centrais = fm.centrais(abre)
                ordem, fora_m, titulo = red.montar(res, {i: fm.frases[i]['texto'] for i in [abre] + [j for j in fm.cobertas() if j != abre]}, abre)
                if sum(fala_s(fm.frases[i]['texto']) for i in ordem) < MIN_S + 3:
                    ordem = ordem + [i for i in fora_m]
                centrais = [i for i in centrais if i in ordem]
                ordem = aparar(ordem, fm.frases, fm.provas, centrais)
                ordem = [x['i'] for x in A.em_ordem_da_origem([{'i': i, 'acervo': fm.provas[i][0]['item']} for i in ordem[1:]], fm.por)]
                ordem = [abre] + ordem
                fm.titulo = titulo or fm.titulo
                rep = fm.montar(ordem, centrais, fabrica)
                ed, gate, fora = planejar(rep)
                st = estado_final(ed, gate)
                nota('MONTAGEM', rodada=rodada, titulo=fm.titulo, estado=st, frases=len(ordem), fora=[fm.frases[i]['texto'] for i in fora_m], recusadas=fora)
                if st['estado'] == 'PRONTO_PARA_VOZ_APROVADA':
                    con, tela = conferir_tela(rep, est, saida)
                    nota('PREVOO', rodada=rodada, completo=con.get('full'), duracao_s=con.get('duration_s'), planos=con.get('shots'), tela=con.get('tela'), erros=tela)
                    if not tela and con.get('full'):
                        break
                    if not tela:
                        break                            # nada a trocar: o motivo fica no diário e no estado final
                    for i in list(ordem):
                        for p in [p for p in fm.provas.get(i, []) if any(k == p['need']['id'] or k.startswith(p['need']['id'] + '#') or k.startswith(p['need']['id'] + '__') for k in tela)]:
                            fm.provas[i].remove(p)
                            fm.sem_quadro.add(p['item'])
                            fm.recusas.append({'texto': fm.frases[i]['texto'], 'arquivo': fm.por[p['item']]['titulo'][:60], 'motivo': 'TELA'})
                        if i not in fm.cobertas():
                            fm.provas.pop(i, None)
                    st, ordem = None, []
        if not ordem and fm.cobertas():
            ab = fm.aberturas()
            ordem = ([ab[0]] if ab else []) + [i for i in fm.cobertas() if not ab or i != ab[0]]
            centrais = fm.centrais(ab[0]) if ab else [ordem[0]]
        if not ordem:
            return fim('BLOQUEADO', ['SEM_FRASE_PROVADA'], inventario=len(inv), recusas=fm.recusas[-30:])
        rep = fm.montar(ordem, centrais, fabrica)
    finally:
        m.fechar()
        guardar_cache(cache, inv or anteriores, cj)

    # 6. pacote no contrato do compositor canônico
    gravar(saida / 'caso.json', rep['case'])
    gravar(est / 'revisao.json', rep)
    gravar(est / 'diario-e426.json', log_rc)
    gravar(saida / 'roteiro-e451.json', {
        'titulo': fm.titulo, 'publicar': False, 'narracao': [fm.frases[i]['texto'] for i in ordem], 'fala_s': round(sum(fala_s(fm.frases[i]['texto']) for i in ordem), 1),
        'frases': [{'unidade': f'f{i + 1}:1', 'texto': fm.frases[i]['texto'], 'central': i in centrais, 'gancho': bool(fm.frases[i].get('gancho')), 'visivel': fm.frases[i].get('visivel'), 'interesse': fm.frases[i].get('interesse'), 'passagens': [p for p in ps if p['id'] in fm.frases[i]['passagens']],
                    'provas': [{'grau': p['grau'], 'tipo': fm.por[p['item']]['tipo'], 'titulo': fm.por[p['item']]['titulo'], 'pagina': fm.por[p['item']]['pagina'], 'sha256': fm.por[p['item']]['sha256'],
                                'licenca': cand[fm.por[p['item']]['chave']].get('licenca'), 'credito': cand[fm.por[p['item']]['chave']].get('credito'),
                                'inicio_s': (p['cc'].get('selecao_janela') or {}).get('source_in_seconds')} for p in fm.provas[i]]} for i in ordem],
        'recusas': fm.recusas, 'conferencia': red.log, 'inventario': inv})
    usados = {fm.por[p['item']]['sha256'] for i in ordem for p in fm.provas[i]}
    for f in (est / 'originais').iterdir():
        if f.name.split('.')[0] not in usados:
            f.unlink()
    nota('MODELOS', trocas=m.trocas, visao=[len(m.tempos['visao']), round(sum(m.tempos['visao']))], texto=[len(m.tempos['texto']), round(sum(m.tempos['texto']))], revisor={'chamadas': rev.chamadas, 'reusos': rev.reusos},
         redator={'chamadas': red.chamadas, 'reusos': red.reusos}, canonico=conta)
    try:
        con = consolidar(est, saida / 'previa', rede=True, render=False) if not st or st.get('estado') != 'PRONTO_PARA_VOZ_APROVADA' else consolidar(est, saida / 'previa', rede=True)
    except Exception as e:                               # o pacote e o banco de provas valem mesmo sem prévia
        con = {'falha': type(e).__name__ + ':' + str(e)[:300]}
        nota('PREVIA_FALHOU', motivo=con['falha'])
    ed, gate = (ler(saida / 'previa' / n) if (saida / 'previa' / n).is_file() else {} for n in ('editorial.json', 'strict-gate.json'))
    st = estado_final(ed, gate)
    if con.get('falha'):
        st = {**st, 'estado': 'BLOQUEADO', 'faltas': st.get('faltas', []) + ['PREVIA:' + con['falha']]}
    gravar(saida / 'estado.json', {'estado': st['estado'], 'publicar': False, 'custo_usd': 0, 'caso': caso_id})
    try:                                                 # a palavra final é do portão que o compositor usa para receber o pacote
        from scripts import e445_handoff as H
        ho = H.preflight(saida, Path('out') / 'handoff')
    except Exception as e:
        ho = {'status': 'HANDOFF_FALHOU', 'reason': type(e).__name__ + ':' + str(e)[:200]}
    nota('HANDOFF', **{k: ho.get(k) for k in ('status', 'capacity_s', 'prepared_duration_s', 'screen_pass', 'missing_core_units', 'reason')})
    if st['estado'] == 'PRONTO_PARA_VOZ_APROVADA' and ho['status'] != 'READY_FOR_CANONICAL_VOICE_HANDOFF':
        st = {**st, 'estado': 'BLOQUEADO', 'faltas': st['faltas'] + ['HANDOFF:' + ho['status'] + ':' + str(ho.get('reason'))]}
    return fim(st['estado'], st['faltas'], handoff=ho['status'], fala_s=st['fala_s'], caso=caso_id, titulo=fm.titulo, previa_s=con.get('duration_s'), video_sha256=con.get('video_sha256'), planos=con.get('shots'),
               capacidade_s=ed.get('verified_capacity_s'), frases=len(ordem), rodadas=rodada, inventario=len(inv), provas={'direta': sum(p['grau'] == 'direta' for i in ordem for p in fm.provas[i]),
                                                                                                                      'contexto': sum(p['grau'] == 'contexto' for i in ordem for p in fm.provas[i])},
               homologado=homol, viabilidade=via)


if __name__ == '__main__':
    a = sys.argv[1:]
    kw = {}
    if '--retomar' in a:
        i = a.index('--retomar'); kw['anterior'] = a[i + 1]; del a[i:i + 2]
    if '--cache' in a:
        i = a.index('--cache'); kw['cache'] = a[i + 1]; del a[i:i + 2]
    executar(a[0], a[1], float(a[2]) if len(a) > 2 else 300, **kw)
