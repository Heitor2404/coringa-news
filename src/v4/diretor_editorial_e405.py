"""Generic editorial director (P01, P03, P04/P05/P14/P15, R01/R02).

    research -> evidence inventory -> viability -> narrative -> multimodal plan

One director for every subject. It never receives the final media list: it
receives facts (claims with documentary evidence), the needs each claim
creates (with a generic *nature*: localizacao, mecanismo, acao_especifica,
registro, dado, contexto) and INTERFACES to the outside world:

  * providers   .nome .modalidades .especialidades .buscar(q) .adquirir(ref, dst)
  * reviewer    .revisar(need, file, window) -> observation (vision; external)
  * natives     .capacidade(need) / .produzir(need, cap) (ATLAS, existing
                explanatory animations, models/vectors, own grounded animation)
  * acervo      indexed local originals with SHA and previous observations

The visual inventory is the operational state (DESCOBERTA, ADQUIRIDA,
REVISADA_APROVADA, REJEITADA, FALHA_TECNICA, COMPLEMENTO_POTENCIAL,
COMPLEMENTO_EM_PRODUCAO, COMPLEMENTO_VALIDADO, LACUNA_SEM_SOLUCAO) and it
decides the next action of each need. Potential capacity steers the next
action but is never credited as evidence.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import shutil
import unicodedata
from pathlib import Path

from src.v4 import contratos_editoriais_e405 as CE, memoria_observacoes_e405 as MO

SCHEMA = 'coringa.editorial_director.v1'
FOTO_S = 3.8
JANELA_S = 3.0

# Resource hierarchy per generic NATURE of the need (not per subject). It
# orders decisions; it never imposes modality percentages.
POLITICA = {
    'localizacao': {'ordem': ('atlas_map', 'foto', 'video'), 'real_obrigatorio': False, 'complementos': ('atlas_map',)},
    'mecanismo': {'ordem': ('video', 'animacao_existente', 'modelo_vetor', 'animacao_propria'), 'real_obrigatorio': False,
                  'complementos': ('animacao_existente', 'modelo_vetor', 'animacao_propria'), 'buscas_reais_sem_ganho': 2},
    'acao_especifica': {'ordem': ('video',), 'real_obrigatorio': True, 'complementos': ()},
    'registro': {'ordem': ('foto', 'video'), 'real_obrigatorio': True, 'complementos': ()},
    'dado': {'ordem': ('grafico_dados', 'foto'), 'real_obrigatorio': False, 'complementos': ('grafico_dados',)},
    'contexto': {'ordem': ('foto', 'video', 'atlas_map'), 'real_obrigatorio': False, 'complementos': ('atlas_map',)},
}
def natureza_documental(n):
    """One policy for registered E247 obligations and the generic director."""
    if n.get('necessidade') == 'territorio':
        return 'localizacao'
    if n.get('necessidade') == 'lacuna_explicativa':
        return 'mecanismo'
    if n.get('evidencia_visual') == 'movimento':
        return 'acao_especifica'
    if n.get('natureza') in POLITICA:
        return n['natureza']
    return 'registro'


FALHAS = ('FONTE_SEM_RESULTADOS', 'REFERENCIA_SEM_ARQUIVO', 'FALHA_TEMPORARIA', 'LIMITE_PROVEDOR', 'METADADOS_INSUFICIENTES',
          'ARQUIVO_INVALIDO', 'MIDIA_IRRELEVANTE', 'DIREITOS_INSUFICIENTES', 'FALHA_INTERNA')


class FalhaProvedor(Exception):
    def __init__(self, categoria, detalhe=''):
        assert categoria in FALHAS, categoria
        super().__init__(categoria + ' ' + detalhe)
        self.categoria = categoria


def _tok(s):
    s = unicodedata.normalize('NFKD', str(s or '').casefold())
    s = ''.join(c for c in s if not unicodedata.combining(c))
    return {w for w in re.findall(r'[a-z0-9]{3,}', s) if w not in {'que', 'com', 'para', 'dos', 'das', 'uma', 'por', 'the', 'and', 'from', 'with'}}


def _sha(p):
    with open(p, 'rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


# ───────────────────────── yield history (P04/P14) ─────────────────────────
class Rendimento:
    """Per provider x nature history. No fixed ranking: unknown sources get an
    exploration bonus; a specialist matching the need's nature is preferred;
    low past yield lowers priority without banning the source."""
    CAMPOS = ('consultas', 'consultas_vazias', 'adquiriveis', 'adquiridos', 'aprovados', 'segundos_uteis', 'relevancia_soma',
              'com_direitos', 'tempo_s', 'falhas_tecnicas', 'reutilizacoes', 'bytes', 'inspecoes', 'valor_demonstrativo')
    # E407: demonstrative value of an approval: direct evidence of the claim 1.0,
    # true context of the real subject 0.6 (a source that only ever yields
    # context ranks below one that proves claims at the same cost).
    VALOR_GRAU = {'direta': 1.0, 'contexto': 0.6}
    # E407: effective yield = useful approvals per unit of real cost (queries,
    # inspections and downloaded megabytes), not leads per query.
    MB_POR_CUSTO = 50e6

    def __init__(self, dados=None):
        self.d = dados or {}

    def _m(self, fonte, natureza):
        return self.d.setdefault(fonte, {}).setdefault(natureza, {k: 0 for k in self.CAMPOS})

    def registrar(self, fonte, natureza, **inc):
        m = self._m(fonte, natureza)
        for k, v in inc.items():
            m[k] = round(m.get(k, 0) + v, 3)

    def prioridade(self, prov, natureza, total):
        m = self.d.get(prov.nome, {}).get(natureza)
        esp = 1.0 if natureza in getattr(prov, 'especialidades', ()) else 0.0
        if not m or not m['consultas']:
            return (esp, 1.0, 0.0)  # exploration: never treated as failure
        custo = m['consultas'] + 0.5 * m.get('inspecoes', 0) + m.get('bytes', 0) / self.MB_POR_CUSTO
        valor = m['valor_demonstrativo'] if m.get('valor_demonstrativo') else m['aprovados']
        util = (valor + 0.05 * m['segundos_uteis']) / max(1.0, custo)
        bonus = math.sqrt(2 * math.log(max(2, total)) / m['consultas'])
        return (esp, round(util + 0.25 * bonus, 4), -m['falhas_tecnicas'])

    def resumo(self):
        return json.loads(json.dumps(self.d))


def serializar_cache(cache):
    return {f'{p}|{q}': ({'falha': v.categoria} if isinstance(v, FalhaProvedor) else v) for (p, q), v in cache.items()}


# ───────────────────────── director ─────────────────────────
class Diretor:
    def __init__(self, raiz, *, provedores, revisor, nativos=None, acervo=None, memoria=None, rendimento=None, minimo_s=60.0, modelos=('visao-v1',), otimizar=True, cache_busca=None):
        self.otimizar = otimizar  # False = baseline without cache/memory/equivalence/early stop (comparisons only)
        self.raiz = Path(raiz)
        self.stage = self.raiz / 'originais'
        self.stage.mkdir(parents=True, exist_ok=True)
        self.provs, self.rev, self.nat = list(provedores), revisor, nativos
        self.acervo = list(acervo or [])
        self.memoria = memoria if memoria is not None else {}
        self.rend = rendimento or Rendimento()
        self.minimo_s, self.modelos = minimo_s, tuple(modelos)
        self.cache_busca = {}          # (provider, normalized query) -> refs | FalhaProvedor
        for k, v in (cache_busca or {}).items():  # persisted between stages / runs
            prov, _, q = k.partition('|')
            self.cache_busca[(prov, q)] = FalhaProvedor(v['falha']) if isinstance(v, dict) and 'falha' in v else v
        self.inventario = []           # operational states
        self.log = []                  # every decision with its reason
        self.cont = {'consultas': 0, 'consultas_evitadas_cache': 0, 'consultas_evitadas_cobertura': 0, 'consultas_evitadas_rendimento': 0,
                     'aquisicoes': 0, 'aquisicoes_evitadas': 0, 'revisoes': 0, 'revisoes_evitadas_memoria': 0, 'reutilizacoes_acervo': 0,
                     'retentativas': 0, 'revisoes_evitadas_equivalencia': 0, 'falhas': {}}
        self.equivalentes = {}
        self.esgotados = set()
        self.vistos_sha = {}

    # ── inventory ──
    def _inv(self, need, estado, **kw):
        self.inventario.append({'necessidade': need['id'], 'estado': estado, 'credito_cobertura': estado in ('REVISADA_APROVADA', 'COMPLEMENTO_VALIDADO'), **kw})

    def _falha(self, fonte, cat):
        self.cont['falhas'][cat] = self.cont['falhas'].get(cat, 0) + 1
        self.log.append({'acao': 'FALHA', 'fonte': fonte, 'categoria': cat})

    # ── search with cache and failure classes ──
    def _buscar(self, prov, need, consulta):
        k = (prov.nome, ' '.join(sorted(_tok(consulta))))
        if k in self.cache_busca and self.otimizar:
            self.cont['consultas_evitadas_cache'] += 1
            r = self.cache_busca[k]
            if isinstance(r, FalhaProvedor):
                raise r
            return r
        for tentativa in (0, 1):
            self.cont['consultas'] += 1
            try:
                refs = list(prov.buscar(consulta))
            except FalhaProvedor as e:
                self.rend.registrar(prov.nome, need['natureza'], consultas=1, falhas_tecnicas=int(e.categoria in ('FALHA_TEMPORARIA', 'FALHA_INTERNA')))
                self._falha(prov.nome, e.categoria)
                if e.categoria == 'FALHA_TEMPORARIA' and tentativa == 0:
                    self.cont['retentativas'] += 1; continue
                if e.categoria == 'LIMITE_PROVEDOR':
                    self.esgotados.add(prov.nome)
                if e.categoria != 'FALHA_TEMPORARIA':
                    self.cache_busca[k] = e
                raise
            vazio = not refs
            self.rend.registrar(prov.nome, need['natureza'], consultas=1, consultas_vazias=int(vazio), adquiriveis=sum(1 for r in refs if r.get('arquivo_disponivel')))
            if vazio:
                self._falha(prov.nome, 'FONTE_SEM_RESULTADOS')
            self.cache_busca[k] = refs
            return refs
        return []

    def _baixo_rendimento(self, prov, need, consulta):
        """Skip a NEW query only with concrete evidence: >= 3 queries of this
        nature, none approved, >= 2/3 empty, and the source is not a specialist
        of the nature. Cached equivalent queries are answered by the cache."""
        if (prov.nome, ' '.join(sorted(_tok(consulta)))) in self.cache_busca:
            return False
        m = self.rend.d.get(prov.nome, {}).get(need['natureza'])
        if not m or need['natureza'] in getattr(prov, 'especialidades', ()):
            return False
        return m['consultas'] >= 3 and m['aprovados'] == 0 and m['adquiriveis'] == 0

    # ── relevance / promise of a reference (metadata only, never approval) ──
    def _promessa(self, need, ref):
        if not ref.get('arquivo_disponivel'):
            return 0.0, 'REFERENCIA_SEM_ARQUIVO'
        if not ref.get('titulo') and not ref.get('descricao'):
            return 0.0, 'METADADOS_INSUFICIENTES'
        if not ref.get('licenca'):
            return 0.0, 'DIREITOS_INSUFICIENTES'
        if ref.get('tipo') not in POLITICA[need['natureza']]['ordem'] and not (ref.get('tipo') in ('foto', 'video') and 'foto' in POLITICA[need['natureza']]['ordem']):
            return 0.0, 'MODALIDADE_INADEQUADA'
        termos = _tok(' '.join(need.get('termos') or [need['mostrar']]))
        meta = _tok(' '.join(str(ref.get(k) or '') for k in ('titulo', 'descricao')))
        rel = len(termos & meta) / max(1, len(termos))
        if rel < 0.34:
            return rel, 'MIDIA_IRRELEVANTE'
        return rel, None

    # ── observation memory (P05/P15) ──
    def _observar(self, need, arquivo, sha, janela):
        starts = [janela[0]] if janela else [0.0]
        span = janela[1] - janela[0] if janela else 0.0
        prompt = json.dumps({'mostrar': need['mostrar'], 'natureza': need['natureza'], 'fatos': need['fatos']}, sort_keys=True, ensure_ascii=False)
        k = MO.chave(sha, starts, span, [0.5], prompt, self.modelos)
        dur = round(span, 3)
        rec = self.memoria.get(k)
        if self.otimizar and MO.reutilizavel(rec, sha, starts, dur):
            self.cont['revisoes_evitadas_memoria'] += 1
            return rec['response'], True
        self.cont['revisoes'] += 1
        obs = self.rev.revisar(need, arquivo, janela)
        self.memoria[k] = MO.registro(sha, starts, span, dur, prompt, self.modelos, obs)
        return obs, False

    # ── decision on one observation (the director's, not the reviewer's) ──
    @staticmethod
    def decidir(need, obs, tipo):
        if not obs.get('mostra_referente'):
            return False, 'NAO_MOSTRA_O_REFERENTE'
        if need['natureza'] == 'acao_especifica':
            if tipo != 'video':
                return False, 'FOTO_NAO_DEMONSTRA_ACAO'
            pedida = _tok(need.get('acao') or need['mostrar'])
            vistas = _tok(' '.join(obs.get('acoes_observadas') or []))
            if not pedida or len(pedida & vistas) / len(pedida) < 0.5:
                return False, 'ACAO_SOLICITADA_NAO_OBSERVADA'
            if obs.get('origem') in ('animacao', 'ilustracao'):
                return False, 'REPRESENTACAO_NAO_E_REGISTRO'
        if need['natureza'] == 'mecanismo' and obs.get('mostra_funcionamento_interno') is False:
            return False, 'NAO_EXPLICA_O_MECANISMO'
        if float(obs.get('qualidade', 0)) < 0.3:
            return False, 'QUALIDADE_INSUFICIENTE'
        return True, None

    @staticmethod
    def chave_uso(c):
        """Unit of use of an original: the file for photos, the window for videos."""
        w = c.get('selecao_janela')
        return f"{c['aquisicao']['sha256']}@{w['source_in_seconds']}" if c.get('tipo') == 'video' and w else c['aquisicao']['sha256']

    def _segundos(self, need):
        ex = need.get('_excluir_sha') or set()
        return sum(e['cap'] for e in need['_evidencias'] if self.chave_uso(e['candidato']) not in ex and e['candidato']['aquisicao']['sha256'] not in ex)

    def _coberta(self, need):
        return self._segundos(need) + 1e-6 >= need.get('segundos', JANELA_S)

    def _copiar(self, src, nome):
        dst = self.stage / (nome + src.suffix)
        if not dst.is_file() or _sha(dst) != _sha(src):
            shutil.copyfile(src, dst)
        return dst

    @staticmethod
    def _rel(p):
        try:
            return str(Path(p).resolve().relative_to(Path.cwd().resolve()))
        except ValueError:
            return str(p)

    def _registrar_evidencia(self, need, fonte, ref, arquivo, sha, obs, janela, w, h, dur):
        cap = FOTO_S if ref['tipo'] == 'foto' else round(janela[1] - janela[0], 3)
        rid = 'rev-' + hashlib.sha256(f"{need['id']}|{sha}|{janela}".encode()).hexdigest()[:16]
        direitos = CE.avaliar_direitos({'origem': fonte, 'autor': ref.get('autor'), 'licenca': ref.get('licenca'), 'proveniencia': ref.get('pagina'),
                                        'sha256': sha, 'atribuicao': ref.get('atribuicao')})
        cand = {'fonte': fonte, 'source_id': ref['id'], 'tipo': ref['tipo'], 'pagina': ref.get('pagina'), 'licenca': ref.get('licenca'),
                'credito': ref.get('atribuicao') or f"{ref.get('autor') or fonte} · {ref.get('licenca')}", 'local_source': self._rel(arquivo),
                'aquisicao': {'sha256': sha, 'width': w, 'height': h, 'duration_s': dur},
                'direitos': direitos,
                'decisao': {'estado': 'PERTINENTE_PRIVADO', 'necessidade_id': need['id'], 'revisao_id': rid, 'publicar': False, 'direitos_aprovados': False,
                            'referentes': obs.get('referentes') or [], 'acoes_observadas': obs.get('acoes_observadas') or [],
                            'qualidade_explicativa': float(obs.get('qualidade', .5)), 'modalidade': ref.get('modalidade') or ref['tipo'],
                            'origem': 'DIRETOR_E405'}}
        if ref['tipo'] == 'video':
            cand['selecao_janela'] = {'source_in_seconds': janela[0], 'duracao_s': cap}
        need['_evidencias'].append({'cap': cap, 'candidato': cand})
        self._inv(need, 'REVISADA_APROVADA' if not ref.get('nativo') else 'COMPLEMENTO_VALIDADO', fonte=fonte, ref=ref['id'], sha256=sha, segundos=cap)

    def _inspecionar(self, need, fonte, ref, arquivo):
        """Probe, observe the relevant windows, decide. Returns approved seconds."""
        from PIL import Image
        sha = _sha(arquivo)
        if sha in self.vistos_sha.get(need['id'], set()) or sha in (need.get('_excluir_sha') or ()):
            return 0.0
        self.vistos_sha.setdefault(need['id'], set()).add(sha)
        try:
            if ref['tipo'] == 'video':
                import subprocess
                q = json.loads(subprocess.check_output(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height:format=duration', '-of', 'json', str(arquivo)]))
                w, h, dur = q['streams'][0]['width'], q['streams'][0]['height'], float(q['format']['duration'])
                janelas = [(round(t, 3), round(t + JANELA_S, 3)) for t in ref.get('janelas_inicio') or [0.0] if t + JANELA_S <= dur + 1e-6]
            else:
                with Image.open(arquivo) as im:
                    im.verify()
                with Image.open(arquivo) as im:
                    w, h = im.size
                dur, janelas = None, [None]
        except Exception:
            self._falha(fonte, 'ARQUIVO_INVALIDO'); self._inv(need, 'FALHA_TECNICA', fonte=fonte, ref=ref['id'], categoria='ARQUIVO_INVALIDO')
            return 0.0
        ganho = 0.0
        from src.v4 import repeticao_semantica_e405 as RS
        for jan in janelas:
            if jan and f'{sha}@{jan[0]}' in (need.get('_excluir_sha') or ()):
                continue
            # P26 in acquisition: a window visually equivalent to one already
            # inspected for this need reuses that observation (no new vision call).
            sig = RS.assinatura({'tipo': ref['tipo'], 'local_source': str(arquivo), 'aquisicao': {'sha256': sha}},
                                {'source_in_seconds': jan[0], 'duracao_s': jan[1] - jan[0]} if jan else None)
            eq = next((o for s2, o in self.equivalentes.get(need['id'], []) if RS.comparar(sig, s2)['repeticao']), None) if sig and self.otimizar else None
            if eq is not None:
                self.cont['revisoes_evitadas_equivalencia'] += 1
                self.log.append({'acao': 'INSPECAO_EVITADA_EQUIVALENTE', 'necessidade': need['id'], 'ref': ref['id'], 'janela': jan})
                self._inv(need, 'REJEITADA', fonte=fonte, ref=ref['id'], motivo='REPETICAO_SEMANTICA_DE_INSPECIONADO', janela=jan)
                continue
            obs, memo = self._observar(need, arquivo, sha, jan)
            if sig:
                self.equivalentes.setdefault(need['id'], []).append((sig, obs))
            ok, motivo = self.decidir(need, obs, ref['tipo'])
            self.log.append({'acao': 'INSPECAO', 'necessidade': need['id'], 'fonte': fonte, 'ref': ref['id'], 'janela': jan, 'memoria': memo, 'aprovado': ok, 'motivo': motivo})
            if not ok:
                self._inv(need, 'REJEITADA', fonte=fonte, ref=ref['id'], motivo=motivo, janela=jan)
                continue
            self._registrar_evidencia(need, fonte, ref, arquivo, sha, obs, jan, w, h, dur)
            ganho += need['_evidencias'][-1]['cap']
            if self._coberta(need) and self.otimizar:
                break
        if ganho:
            self.rend.registrar(fonte, need['natureza'], aprovados=1, segundos_uteis=ganho, relevancia_soma=1)
        return ganho

    # ── one need: gap-driven cycle ──
    def _acervo(self, need):
        termos = _tok(' '.join(need.get('termos') or [need['mostrar']]))
        for e in self.acervo:
            if self._coberta(need):
                return
            if not Path(e['arquivo']).is_file() or _sha(e['arquivo']) != e['sha256'] or e['sha256'] in (need.get('_excluir_sha') or ()):
                continue
            if len(termos & _tok(e.get('titulo', '') + ' ' + e.get('descricao', ''))) / max(1, len(termos)) < 0.34:
                continue
            self.cont['reutilizacoes_acervo'] += 1
            self.rend.registrar('acervo', need['natureza'], reutilizacoes=1)
            self.log.append({'acao': 'REUTILIZAR_ACERVO', 'necessidade': need['id'], 'sha256': e['sha256']})
            ref = {**e, 'id': e.get('id') or e['sha256'][:12], 'arquivo_disponivel': True}
            self._inspecionar(need, e.get('fonte', 'acervo'), ref, self._copiar(Path(e['arquivo']), 'acervo-' + e['sha256'][:12]))

    def _complemento(self, need, motivo):
        if not self.nat:
            return False
        caps = [c for c in self.nat.capacidade(need) if c['modalidade'] in POLITICA[need['natureza']]['complementos']]
        # hierarchy: existing licensed explanation > models/vectors > own geometry
        caps.sort(key=lambda c: POLITICA[need['natureza']]['ordem'].index(c['modalidade']) if c['modalidade'] in POLITICA[need['natureza']]['ordem'] else 9)
        usados = {x.get('ref') for x in self.inventario if x['necessidade'] == need['id'] and x['estado'] in ('COMPLEMENTO_VALIDADO', 'REJEITADA')}
        for c in caps:
            if c['id'] in usados:
                continue
            self._inv(need, 'COMPLEMENTO_POTENCIAL', modalidade=c['modalidade'], ref=c['id'])
            self._inv(need, 'COMPLEMENTO_EM_PRODUCAO', modalidade=c['modalidade'], ref=c['id'])
            r = self.nat.produzir(need, c)
            self.log.append({'acao': 'PRODUZIR_COMPLEMENTO', 'necessidade': need['id'], 'modalidade': c['modalidade'], 'motivo': motivo, 'estado': r['estado']})
            if r['estado'] != 'VALIDADO':
                self._inv(need, 'REJEITADA', modalidade=c['modalidade'], ref=c['id'], motivo=r.get('motivo', 'COMPLEMENTO_REPROVADO'))
                continue
            arq = self._copiar(Path(r['arquivo']), 'nativo-' + c['id'])
            ref = {'id': c['id'], 'tipo': r['tipo'], 'titulo': c.get('titulo'), 'licenca': r['licenca'], 'autor': r.get('autor'), 'pagina': r['pagina'],
                   'atribuicao': r.get('atribuicao'), 'janelas_inicio': [0.0], 'nativo': True, 'modalidade': c['modalidade']}
            obs = {'mostra_referente': True, 'referentes': r.get('referentes') or [], 'acoes_observadas': [], 'qualidade': r.get('qualidade', .8)}
            sha = _sha(arq)
            if sha in (need.get('_excluir_sha') or ()):
                self._inv(need, 'REJEITADA', modalidade=c['modalidade'], ref=c['id'], motivo='ORIGINAL_JA_EM_USO')
                continue
            if r['tipo'] == 'foto':
                from PIL import Image
                with Image.open(arq) as im:
                    w, h = im.size
                self._registrar_evidencia(need, 'nativo:' + c['modalidade'], ref, arq, sha, obs, None, w, h, None)
            else:
                self._registrar_evidencia(need, 'nativo:' + c['modalidade'], ref, arq, sha, obs, (0.0, r['duracao_s']), r['largura'], r['altura'], r['duracao_s'])
            if self._coberta(need):
                return True
        return False

    def atender(self, need):
        need.setdefault('_evidencias', [])
        pol = POLITICA[need['natureza']]
        self._acervo(need)
        if self._coberta(need):
            self.cont['consultas_evitadas_cobertura'] += len(self.provs)
            return
        # Decision from the inventory: a cartographic/explanatory need with a
        # native capacity is produced first; insisting on footage searches for
        # an essentially cartographic need is wasteful.
        if pol['ordem'][0] in pol['complementos'] and self._complemento(need, 'HIERARQUIA_NATUREZA'):
            self.cont['consultas_evitadas_cobertura'] += len(self.provs)
            return
        sem_ganho = 0
        total = sum(1 for _ in self.provs)
        ordem = sorted(self.provs, key=lambda p: self.rend.prioridade(p, need['natureza'], total + self.cont['consultas']), reverse=True)
        for prov in ordem:
            if self._coberta(need) and self.otimizar:
                self.cont['consultas_evitadas_cobertura'] += 1; continue
            if prov.nome in self.esgotados:
                continue
            if not set(pol['ordem']) & set(prov.modalidades):
                continue
            if pol['real_obrigatorio'] and pol['ordem'] == ('video',) and 'video' not in prov.modalidades:
                continue
            for consulta in need.get('consultas') or [need['mostrar']]:
                if self._coberta(need) and self.otimizar:
                    break
                if self.otimizar and self._baixo_rendimento(prov, need, consulta):
                    self.cont['consultas_evitadas_rendimento'] += 1
                    self.log.append({'acao': 'CONSULTA_EVITADA_BAIXO_RENDIMENTO', 'necessidade': need['id'], 'fonte': prov.nome}); continue
                try:
                    refs = self._buscar(prov, need, consulta)
                except FalhaProvedor:
                    continue
                antes = self._segundos(need)
                aval = sorted(((self._promessa(need, r), r) for r in refs), key=lambda x: -x[0][0])
                for (rel, motivo), ref in aval:
                    if self._coberta(need) and self.otimizar:
                        self.cont['aquisicoes_evitadas'] += 1; continue
                    self._inv(need, 'DESCOBERTA', fonte=prov.nome, ref=ref['id'])
                    if motivo:
                        self._inv(need, 'REJEITADA', fonte=prov.nome, ref=ref['id'], motivo=motivo)
                        if motivo in FALHAS:
                            self._falha(prov.nome, motivo)
                        self.cont['aquisicoes_evitadas'] += 1
                        continue
                    dst = self.stage / f"{prov.nome}-{hashlib.sha256(ref['id'].encode()).hexdigest()[:12]}{ref.get('extensao', '.bin')}"
                    try:
                        arq = prov.adquirir(ref, dst) if not dst.is_file() else dst
                    except FalhaProvedor as e:
                        self._falha(prov.nome, e.categoria); self._inv(need, 'FALHA_TECNICA', fonte=prov.nome, ref=ref['id'], categoria=e.categoria); continue
                    self.cont['aquisicoes'] += 1
                    self.rend.registrar(prov.nome, need['natureza'], adquiridos=1, com_direitos=1)
                    self._inv(need, 'ADQUIRIDA', fonte=prov.nome, ref=ref['id'])
                    self._inspecionar(need, prov.nome, ref, Path(arq))
                if self._segundos(need) == antes:
                    sem_ganho += 1
                lim = pol.get('buscas_reais_sem_ganho')
                if lim and sem_ganho >= lim and not self._coberta(need) and self._complemento(need, 'BUSCAS_REAIS_SEM_GANHO'):
                    return
        if not self._coberta(need) and pol['complementos'] and not pol['real_obrigatorio']:
            self._complemento(need, 'LACUNA_APOS_BUSCA')
        if not self._coberta(need):
            self._inv(need, 'LACUNA_SEM_SOLUCAO', segundos=self._segundos(need), exigidos=need.get('segundos', FOTO_S))

    def alternativas(self, need, excluir_sha):
        """P11/B4 loop: the planner could not use the evidence of this need
        (conflict / repetition / temporal). Acquire or produce ONLY what is
        missing: evidence not sharing the excluded originals."""
        need['_excluir_sha'] = set(excluir_sha)
        self.log.append({'acao': 'BUSCAR_ALTERNATIVA', 'necessidade': need['id'], 'excluir': sorted(excluir_sha)})
        antes = len(need['_evidencias'])
        self.atender(need)
        need.pop('_excluir_sha', None)
        return need['_evidencias'][antes:]

    # ── pauta / narrative ──
    def verificar(self, pauta):
        """Documentary contract re-checked here (SHA, passage); a research result
        (verificacao_factual_e405: semantic check, contradiction, unavailable
        document) can only DOWNGRADE it, never upgrade an unverified claim."""
        out = []
        for a in pauta['afirmacoes']:
            v = CE.verificar_afirmacao({**a, 'id': a['id']}, raiz=a.get('_raiz_evidencia') or pauta.get('raiz_documentos', '.'))
            pesquisa = a.get('estado_verificacao')
            if pesquisa and pesquisa != CE.VERIFICADA and v['estado_verificacao'] == CE.VERIFICADA:
                v['estado_verificacao'] = pesquisa
            elif pesquisa and (a.get('verificacao_semantica') or {}).get('estado') not in (None, 'SUSTENTA'):
                v['estado_verificacao'] = pesquisa if pesquisa != CE.VERIFICADA else 'EVIDENCIA_INSUFICIENTE'
            for k in ('verificacao_semantica', 'verificacao_documental', 'contradicoes', 'validacao_externa'):
                if k in a:
                    v[k] = a[k]
            out.append(v)
        return out

    def sondar(self, pauta):
        """Viability WITHOUT acquisition: verified facts, acervo, metadata promise
        (deduplicated), native capacity. Searches are cached and reused later."""
        afs = self.verificar(pauta)
        por_af = {a['id']: a for a in afs}
        out = {'pauta': pauta['id'], 'afirmacoes': len(afs), 'verificadas': sum(CE.sustentavel(a) for a in afs), 'necessidades': []}
        brutos = 0
        seg = 0.0; qual = 0.0; centrais_ok = 0; centrais = 0
        for n in pauta['necessidades']:
            a = por_af[n['afirmacao']]
            central = a.get('central', True) and not n.get('opcional')
            centrais += int(central)
            if not CE.sustentavel(a):
                out['necessidades'].append({'id': n['id'], 'estado': 'AFIRMACAO_NAO_VERIFICADA'}); continue
            vistos, melhor = set(), 0.0
            for prov in self.provs:
                if not set(POLITICA[n['natureza']]['ordem']) & set(prov.modalidades):
                    continue
                try:
                    refs = self._buscar(prov, n, (n.get('consultas') or [n['mostrar']])[0])
                except FalhaProvedor:
                    continue
                brutos += len(refs)
                for r in refs:
                    rel, motivo = self._promessa(n, r)
                    ident = r.get('sha256') or r.get('pagina') or r['id']
                    if motivo or ident in vistos:
                        continue
                    vistos.add(ident); melhor = max(melhor, rel)
            nat = [c for c in (self.nat.capacidade(n) if self.nat else []) if c['modalidade'] in POLITICA[n['natureza']]['complementos']]
            real_ok = bool(vistos)
            sustent = real_ok or (bool(nat) and not POLITICA[n['natureza']]['real_obrigatorio'])
            centrais_ok += int(central and sustent)
            seg += min(len(vistos), 3) * FOTO_S + (max(c.get('cap_s', 0) for c in nat) if nat and not real_ok else 0)
            qual += melhor + (0.6 if nat and not POLITICA[n['natureza']]['real_obrigatorio'] else 0)
            out['necessidades'].append({'id': n['id'], 'candidatos_promissores_unicos': len(vistos), 'complementos_potenciais': len(nat), 'sustentavel': sustent})
        out.update(centrais=centrais, centrais_sustentaveis=centrais_ok, segundos_estimados=round(seg, 1), qualidade=round(qual, 3),
                   brutos=brutos)
        out['chave'] = (int(centrais_ok == centrais and out['verificadas'] == out['afirmacoes']), centrais_ok, int(seg >= self.minimo_s), round(qual, 3))
        return out

    def escolher_pauta(self, pautas):
        sond = [self.sondar(p) for p in pautas]
        ordem = sorted(range(len(pautas)), key=lambda k: sond[k]['chave'], reverse=True)
        return ordem, sond

    def produzir(self, pauta, *, modo):
        """Full gap-driven acquisition for one pauta; returns the director report."""
        afs = {a['id']: a for a in self.verificar(pauta)}
        needs = []
        for n in pauta['necessidades']:
            a = afs[n['afirmacao']]
            n = {**n, 'fatos': [a['id']], 'opcional': bool(n.get('opcional')) or not a.get('central', True)}
            if not CE.sustentavel(a):
                self.log.append({'acao': 'AFIRMACAO_SEM_VERIFICACAO', 'afirmacao': a['id'], 'estado': a['estado_verificacao']})
                n['_evidencias'] = []; n['_excluida'] = a['estado_verificacao']; needs.append(n); continue
            self.atender(n); needs.append(n)
        return self._narrativa(pauta, afs, needs, modo)

    def _narrativa(self, pauta, afs, needs, modo):
        """Build the narrative from what is supported. Requested subject is preserved:
        unsupported non-essential claims are dropped; unsupported essential claims
        are reported precisely (never replaced by another subject)."""
        by_af = {}
        for n in needs:
            by_af.setdefault(n['afirmacao'], []).append(n)
        mantidas, removidas, lacunas = [], [], []
        for a in pauta['afirmacoes']:
            v = afs[a['id']]
            ns = by_af.get(a['id'], [])
            cobertas = [n for n in ns if self._coberta(n)]
            obrig = [n for n in ns if not n.get('opcional')]
            ok = CE.sustentavel(v) and all(self._coberta(n) for n in obrig) and bool(obrig or cobertas)
            if ok:
                mantidas.append((a, cobertas))
            elif a.get('essencial'):
                lacunas.append({'afirmacao': a['id'], 'estado_verificacao': v['estado_verificacao'],
                                'necessidades_sem_cobertura': [n['id'] for n in obrig if not self._coberta(n)]})
                if modo == 'pauta_automatica':
                    pass
            else:
                removidas.append({'afirmacao': a['id'], 'motivo': v['estado_verificacao'] if not CE.sustentavel(v) else 'SEM_EVIDENCIA_VISUAL'})
        caps = {}
        for a, ns in mantidas:
            caps.setdefault(a.get('capitulo', 'Capítulo'), []).append((a, ns))
        triagem, cobertura, chapters = [], [], []
        for titulo, items in caps.items():
            claims = []
            for a, ns in items:
                for n in ns:
                    triagem.append({'id': n['id'], 'fatos': [a['id']], 'mostrar': n['mostrar'], 'sujeito': n['mostrar'][:60], 'evidencia_visual': 'estatica',
                                    'exigir_evidencia_direta': True, 'necessidade': n['natureza'], 'opcional': bool(n.get('opcional')),
                                    **({'depende_de': n['depende_de']} if n.get('depende_de') else {})})
                    cands = [e['candidato'] for e in n['_evidencias']]
                    if not cands:
                        continue
                    cobertura.append({'necessidade_id': n['id'], 'estado': 'CANDIDATO_PRIVADO_REVISADO', 'selecionado': [cands[0]['fonte'], cands[0]['source_id']],
                                      'rodadas': [{'pesquisa': {'candidatos': cands}}]})
                claims.append({'unit': a['id'], 'text': a['texto'], 'needs': [n['id'] for n in ns]})
            chapters.append({'title': titulo, 'speech': ' '.join(c['text'] for c in claims), 'needs': [i for c in claims for i in c['needs']], 'claims': claims})
        capacidade = sum(self._segundos(n) for _, ns in mantidas for n in ns)
        resumo_inv = {}
        for x in self.inventario:
            resumo_inv[x['estado']] = resumo_inv.get(x['estado'], 0) + 1
        return {'schema': SCHEMA, 'publish': False, 'pauta': pauta['id'], 'tema': pauta['tema'], 'modo': modo,
                'revisao': {'publish': False, 'triagem': triagem, 'cobertura': cobertura, 'revisao_visual': 'DIRETOR_E405'},
                'case': {'id': pauta['id'], 'tema': pauta['tema'], 'chapters': chapters, 'fatos': [{'id': a['id'], 'texto': a['texto'], 'fonte': a['fonte']} for a, _ in mantidas]},
                'afirmacoes_mantidas': [a['id'] for a, _ in mantidas], 'afirmacoes_removidas': removidas, 'lacunas_essenciais': lacunas,
                'verificacao': {k: v['estado_verificacao'] for k, v in afs.items()},
                'capacidade_revisada_s': round(capacidade, 3), 'viavel': not lacunas and capacidade + 1e-6 >= self.minimo_s and bool(mantidas),
                'inventario': {'itens': self.inventario, 'resumo': resumo_inv,
                               'evidencia_creditada': sum(1 for x in self.inventario if x['credito_cobertura']),
                               'potencial_nao_creditado': resumo_inv.get('COMPLEMENTO_POTENCIAL', 0)},
                'eficiencia': self.cont, 'rendimento': self.rend.resumo(), 'decisoes': self.log}


def dirigir(raiz, pautas, *, modo, **interfaces):
    """Mode 1 (pauta_automatica): rank by evidence quality, produce the best viable.
    Mode 2 (tema_solicitado): a single pauta; the subject is never swapped."""
    if modo == 'tema_solicitado' and len(pautas) != 1:
        raise ValueError('E405-TEMA-SOLICITADO-UMA-PAUTA')
    d = Diretor(raiz, **interfaces)
    if modo == 'tema_solicitado':
        r = d.produzir(pautas[0], modo=modo)
        r['sondagem'] = None
        return r, d
    ordem, sond = d.escolher_pauta(pautas)
    tentativas = []
    for k in ordem:
        r = d.produzir(pautas[k], modo=modo)
        tentativas.append({'pauta': pautas[k]['id'], 'viavel': r['viavel'], 'capacidade_s': r['capacidade_revisada_s']})
        if r['viavel']:
            r['sondagem'] = sond; r['tentativas_pauta'] = tentativas
            return r, d
    r['sondagem'] = sond; r['tentativas_pauta'] = tentativas
    return r, d
