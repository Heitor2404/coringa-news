"""E405 4ª rodada — o diretor editorial COMANDA a aquisição real do E247.

Antes: no modo canônico o E247 decidia sozinho (asset-first ``AF.run`` ou o
agendador ``cobertura_progressiva``); o diretor E405 só ordenava fontes e lia um
relatório depois. Duas lógicas editoriais conviviam sobre a mesma produção.

Agora, no modo canônico integral, :class:`DiretorAquisicao` é a ÚNICA autoridade
do laço: escolhe a próxima necessidade (lacunas reais apontadas pelo planejador
global + déficit temporal estimado por capítulo), a próxima ação (inspecionar o
melhor candidato da fila, executar a próxima rota de busca, encaminhar
complemento nativo, encerrar) e reage ao resultado de cada revisão. As
operações continuam sendo as do E247 — busca, transporte/aquisição, procedência,
licença, revisão Gemini vinculada a SHA/necessidade/janela, memória de
observações, varredura temporal, reutilização da biblioteca — recebidas como
interfaces (:class:`Ambiente`). Nada aqui chama visão, rede ou decide
pertinência: a decisão de pertinência continua sendo a do revisor existente.

:class:`PersistenciaAquisicao` grava no cofre (append-only, por conteúdo) os
originais adquiridos e as revisões CONCLUÍDAS durante a aquisição, em lotes, com
um diário de progresso; uma revisão interrompida nunca vira evidência aprovada
(o diário só recebe decisões concluídas e a aprovação, na retomada, é refeita
pelo revisor a partir da análise armazenada — sem nova chamada de visão).
"""
from __future__ import annotations

import copy
import json
import os
import re
import shutil
import time
from pathlib import Path

from src.v4.diretor_editorial_e405 import POLITICA, Rendimento, natureza_documental

SCHEMA = 'coringa.e405.aquisicao_dirigida.v1'
FOTO_S = 3.8
PALAVRAS_POR_S = 2.6            # mesma convenção de diretor_visual_e202 (estimativa, nunca medida)
from src.v4.formatos.asset_first_e405 import MAX_RETENTATIVAS_TRANSITORIAS as MAX_TRANSITORIAS  # same bound as before
BUSCAS_SEM_GANHO_COMPLEMENTO = POLITICA['mecanismo']['buscas_reais_sem_ganho']
LOTES_SEM_PROGRESSO = 3         # same stopping rule as the existing scheduler (parar_sem_progresso): no fixed search quota



def _procedencia_pov(n, c):
    # E407: a need declared as filmed FROM a platform admits only leads whose
    # own source text states it (no download or vision spent on the rest).
    from src.v4.evidencia_contexto_e407 import procedencia_ponto_de_vista
    return procedencia_ponto_de_vista(n, c)

def identidade(c):
    return (c.get('fonte'), c.get('source_id') or c.get('pagina') or c.get('url'))


def aprovada(d, need_id):
    """Same binding the existing inspector/asset-first use: bound to the need,
    a review id, private and without rights approval."""
    return (isinstance(d, dict) and d.get('estado') == 'PERTINENTE_PRIVADO' and d.get('necessidade_id') == need_id
            and bool(d.get('revisao_id')) and d.get('publicar') is False and d.get('direitos_aprovados') is False)


def concluida(d):
    """A finished review decision. Failures/budget stops are NOT conclusions."""
    return isinstance(d, dict) and d.get('estado') in ('PERTINENTE_PRIVADO', 'INSUFICIENTE') and not d.get('falha_tecnica')


# A2: one explicit class per inspection result. Only REJEICAO_EDITORIAL is a
# negative visual review; every other class keeps the candidate/bytes usable.
CLASSES = ('APROVADA', 'REJEICAO_EDITORIAL', 'METADADO_INSUFICIENTE', 'CONFLITO_DE_USO', 'PENDENTE_ANALISE',
           'FALHA_TRANSITORIA', 'FALHA_AQUISICAO', 'FALHA_TECNICA', 'ENCERRAMENTO_TEMPO_PROVEDOR')
MOTIVOS_PARADA = {'CACHE_ONLY_SEM_REDE', 'REPLAY_SEM_REDE', 'VISAO_ESGOTADA'}
MOTIVOS_METADADO = {'PROCEDENCIA_OU_VARIANTE_PENDENTE', 'PROCEDENCIA_PENDENTE_COMPATIBILIDADE_FILME'}
MOTIVOS_CONFLITO = {'FONTE_JA_SELECIONADA_NO_FILME', 'BYTES_JA_SELECIONADOS_NO_FILME', 'BYTES_JA_INSPECIONADOS'}


def classificar(d, need_id=None):
    """Separate editorial rejection from acquisition/metadata/analysis/time
    outcomes. ``ORCAMENTO``/``ANALISE_COMPATIVEL_NAO_DISPONIVEL`` are never a
    permanent visual rejection."""
    if not isinstance(d, dict):
        return 'FALHA_TECNICA'
    est, mot = d.get('estado'), str(d.get('motivo') or '')
    if est == 'PERTINENTE_PRIVADO':
        return 'APROVADA' if need_id is None or aprovada(d, need_id) else 'FALHA_TECNICA'
    if est == 'ORCAMENTO':
        return 'ENCERRAMENTO_TEMPO_PROVEDOR' if mot in MOTIVOS_PARADA else 'PENDENTE_ANALISE'
    if est in ('FALHA', 'FALHA_VISAO', 'FALHA_AQUISICAO') or d.get('falha_tecnica'):
        from src.v4 import provedores_e405 as PV
        if (d.get('categoria_falha') or PV.classificar({'motivo': mot})) in PV.TRANSITORIAS:
            return 'FALHA_TRANSITORIA'
        return 'FALHA_AQUISICAO' if est == 'FALHA_AQUISICAO' or 'AQUISICAO' in mot or 'DOWNLOAD' in mot else 'FALHA_TECNICA'
    if est == 'INSUFICIENTE':
        if mot in MOTIVOS_METADADO:
            return 'METADADO_INSUFICIENTE'
        if mot in MOTIVOS_CONFLITO:
            return 'CONFLITO_DE_USO'
        return 'REJEICAO_EDITORIAL'
    return 'FALHA_TECNICA'


def revisao_reabrivel(e):
    """Legacy sampled-window negatives are not proof the whole clip failed.
    New entries explicitly record whether another batch remains promising.
    Metadata and edit conflicts are not semantic negatives in any journal.
    """
    if e.get('estado') != 'INSUFICIENTE':return False
    if classificar(e) in ('METADADO_INSUFICIENTE','CONFLITO_DE_USO'):return True
    if 'revisao_adicional_possivel' in e:return e['revisao_adicional_possivel'] is True
    return e.get('motivo') == 'SEM_JANELA_PERTINENTE_NAS_AMOSTRAS'


def _palavras(t):
    return len(re.findall(r'\w+', str(t or '')))


class Ambiente:
    """Interfaces supplied by the E247 executor (real) or by tests at the
    EXTERNAL boundary only. Every callable may be ``None`` when unavailable."""

    def __init__(self, *, local, inspecionar, planejar, pode_continuar, buscar=None, referencias=None, pool=None,
                 catalogos=None, assunto=None, local_por_sha=None, rendimento=None, relogio=None, medidor=None,
                 narrativa=None, observar=None, complemento=None, cache_disponivel=None, pretriar=None, planejador_puro=False):
        # E407: the executor declares its planner a pure function of the snapshot
        self.planejador_puro = planejador_puro is True
        self.local, self.inspecionar, self.planejar, self.pode_continuar = local, inspecionar, planejar, pode_continuar
        self.buscar, self.referencias, self.pool, self.catalogos, self.assunto = buscar, referencias, pool, catalogos, assunto
        self.local_por_sha = local_por_sha
        self.rendimento = rendimento
        # Telemetry only (never a decision input): monotonic clock and a meter
        # returning cumulative {'http','bytes','visao'} of the executor.
        self.relogio = relogio or time.monotonic
        self.medidor = medidor
        # §737 A1/B1: narrative selector dry-run on the current snapshot
        # (-> units/needs still blocking the edit) and observation hook
        # (reviewed media -> new needs bound to sentence + bytes). Both feed
        # THIS director; neither approves media nor searches by itself.
        self.narrativa = narrativa
        self.observar = observar
        # §737 C1: exhausted dynamic need -> (new lacuna_explicativa | None, reason)
        self.complemento = complemento
        self.cache_disponivel = cache_disponivel  # hint only, never evidence
        # E407: (need, [candidates]) -> ({page: 'sim'|'nao'|'incerto'}, previews)
        # cheap preview review BEFORE downloading originals; defers, never rejects.
        self.pretriar = pretriar


class DiretorAquisicao:
    """Gap-driven acquisition loop under the editorial director."""

    def __init__(self, case, tri, amb: Ambiente, *, persistencia=None, progresso=None, minimo_s=60.0):
        self.case, self.tri, self.amb, self.persist = case, tri, amb, persistencia
        self.minimo_s = minimo_s
        self.rend = amb.rendimento if amb.rendimento is not None else Rendimento()
        self.log, self.inventario = [], []
        self.cont = {'acoes': 0, 'inspecoes': 0, 'aprovacoes': 0, 'rejeicoes': 0, 'buscas_rotas': 0, 'candidatos_descartados_metadados': 0,
                     'pretriagem_chamadas': 0, 'pretriagem_previas': 0, 'pretriagem_adiadas': 0, 'pretriagem_bytes_evitados_declarados': 0,
                     'pretriagem_falhas': 0,
                     'candidatos_substituidos_por_original_local': 0, 'replanejamentos': 0, 'avaliacoes_planejador': 0,
                     'retomada_ignorados': 0, 'complementos_encaminhados': 0, 'adiadas_sem_revisao': 0, 'rotas_intercaladas': 0,
                     'pendentes_sem_revisao': 0, 'descoberta_antes_de_inspecao': 0, 'duplicatas_fila': 0, 'pendentes_sem_decodificar': 0}
        self.classes = {k: 0 for k in CLASSES}
        self.tel = {}          # (fonte, necessidade) -> métricas
        self.fases = {'descoberta_s': 0.0, 'inspecao_local_s': 0.0, 'inspecao_externa_s': 0.0, 'planejamento_s': 0.0}
        self.t_inicio = self.amb.relogio()
        policy=case.get('editorial_asset_first') or {}
        priority=set(policy.get('core_units',[]))|{u for a in policy.get('authorized_angles',[]) for u in a.get('core_units',[])}
        mapping={**policy.get('review_units',{}),**policy.get('complement_units',{})}
        self.prioridade_editorial={i for i,u in mapping.items() if u in priority}
        self.parada = None
        self.chosen, self.gate = {}, {}
        self.narr, self.prior_narr, self.sementes = {}, set(), set()
        self.mapa_unidades = mapping
        self.prioridade_unidades = priority
        self.unidades_centrais = set(policy.get('core_units', []))
        # E406: reserve facts (elastic script) are searched on the network only
        # after base needs; already acquired originals are reviewed first.
        self.fatos_reserva = set((policy.get('fatos_reserva') or {}))
        self._indices()
        prog = (progresso or {}).get('concluidas') or {}
        self.prog = prog
        self.S = {}
        for n in tri:
            self._estado(n)
        self.prog_identidades = {tuple(e['identidade']): e.get('sha256') for e in prog.values() if e.get('sha256')}
        # originals already APPROVED for a need in an earlier (interrupted) run:
        # their restored local copy is reviewed first (stored analysis, no vision)
        self.prog_aprovados = {}
        for e in prog.values():
            if e.get('estado') == 'PERTINENTE_PRIVADO' and e.get('sha256'):
                self.prog_aprovados.setdefault(e['necessidade_id'], set()).add(e['sha256'])

    def _indices(self):
        chs = self.case.get('chapters') or []
        self.ordem = {nid: k for k, nid in enumerate(i for ch in chs for i in ch['needs'])}
        self.cap_de = {i: k for k, ch in enumerate(chs) for i in ch['needs']}
        self.est_cap = {k: _palavras(ch.get('speech')) / PALAVRAS_POR_S for k, ch in enumerate(chs)}

    def _estado(self, n, candidatos=()):
        nat = natureza_documental(n)
        restrito = bool(n.get('candidato_restrito'))
        s = {'n': n, 'nat': nat, 'aprovados': [], 'inspecionados': [], 'trilha': [], 'buscas': [], 'fila': [], 'vistos': set(),
             'shas_rejeitados': set(), 'reaberturas': {}, 'transitorias': {}, 'rotas': [] if restrito else self._rotas(n, nat),
             'buscas_rede_sem_ganho': 0, 'acoes': 0, 'complemento': False, 'esgotada': False, 'excluir_uso': set(), 'alternar_rede': False}
        # Resume: completed reviews are never repeated (rejections skipped;
        # approvals come back through the restored local original + stored analysis).
        for e in self.prog.values():
            if e.get('necessidade_id') != n['id']:
                continue
            # §737: only CONCLUDED NEGATIVES are skipped. An approval must come
            # back (from the stored analysis, without vision); marking its
            # identity as seen lost approvals made on a local copy.
            if e.get('estado') != 'PERTINENTE_PRIVADO' and not revisao_reabrivel(e):
                s['vistos'].add(tuple(e['identidade']))
                if e.get('sha256'):
                    s['shas_rejeitados'].add(e['sha256'])
        self.S[n['id']] = s
        for c in candidatos:
            self._admitir(s, copy.deepcopy({k: v for k, v in c.items() if k not in ('decisao', 'classe_resultado')}))
        return s

    def semear_lacunas(self, rec):
        """§737 C2: the gap the narrative planner returned at the end of the
        previous attempt (needs, missing time, decided action) becomes the
        initial priority of this session. Completed reviews stay journaled."""
        if not isinstance(rec, dict) or rec.get('publicar') is not False or rec.get('credito_cobertura') is not False:
            raise ValueError('E405-RECUPERACAO-LACUNAS-INVALIDA')
        self.sementes |= {i for i in rec.get('necessidades_prioritarias') or [] if i in self.S}
        self.prior_narr |= self.sementes
        for it in rec.get('itens') or []:
            if it.get('acao') == 'REPLANEJAR_SEM_ORIGINAIS_EM_USO':
                for i in it.get('necessidades') or []:
                    if i in self.S:
                        self.S[i]['replanejada'] = False
        self.log.append({'acao': 'LACUNAS_DO_PLANEJAMENTO_ANTERIOR', 'tempo_faltante_s': rec.get('tempo_faltante_s'),
                         'prioritarias': sorted(self.prior_narr)})
        return sorted(self.prior_narr)

    def adicionar(self, n, candidatos=()):
        """A need created during the session (dynamic proposal). It enters the
        same loop, planner and inspector; nothing is credited before review."""
        if n['id'] in self.S:
            return False
        if n not in self.tri:
            self.tri.append(n)
        self._indices()
        policy = self.case.get('editorial_asset_first') or {}
        u = {**policy.get('review_units', {}), **policy.get('complement_units', {})}.get(n['id'])
        if u in self.prioridade_unidades:
            self.prioridade_editorial.add(n['id'])
        st = self._estado(n, candidatos)
        if n.get('necessidade') == 'lacuna_explicativa' and (n.get('proposta_dinamica') or {}).get('origem') == 'ENCAMINHAMENTO_EXPLICATIVO_DO_DIRETOR':
            st['complemento'], st['rotas'] = True, []      # goes to the existing native compiler, no footage search
            self._inv(n['id'], 'COMPLEMENTO_POTENCIAL', motivo='ENCAMINHAMENTO_DINAMICO', tipo=n.get('tipo_lacuna'))
        self.cont['necessidades_dinamicas'] = self.cont.get('necessidades_dinamicas', 0) + 1
        self._inv(n['id'], 'NECESSIDADE_DINAMICA', origem=(n.get('proposta_dinamica') or {}).get('origem'),
                  unidade=(n.get('proposta_dinamica') or {}).get('unidade'), candidatos=len(candidatos))
        self.log.append({'acao': 'NECESSIDADE_DINAMICA', 'necessidade': n['id'], 'proposta': n.get('proposta_dinamica')})
        return True

    # ───────── routes (ordered by cost; within a route the source order is the director's yield) ─────────
    def _rotas(self, n, nat):
        if n.get('necessidade') == 'territorio':
            return []
        r = ['local']
        if n.get('referencias_video_commons') or n.get('referencias_commons') or n.get('referencias_fotos_commons'):
            r.append('referencias')
        # 'necessidade' re-enters the queue while the provider schedule still has
        # untried pairs AND searches keep producing candidates (no fixed quota)
        r += ['pool', 'catalogos', 'pool', 'assunto', 'pool', 'necessidade']
        return r

    def _inv(self, nid, estado, **kw):
        self.inventario.append({'necessidade': nid, 'estado': estado, 'credito_cobertura': estado == 'REVISADA_APROVADA', **kw})

    def _t(self, fonte, nid):
        return self.tel.setdefault((str(fonte or '?'), nid), {'consultas': 0, 'pistas_unicas': 0, 'descartes_metadados': 0, 'inspecoes': 0,
                                                              'aprovacoes': 0, 'rejeicoes_editoriais': 0, 'pendentes': 0, 'falhas': 0,
                                                              'http': 0, 'bytes': 0, 'visao': 0, 'segundos_uteis_brutos': 0.0, 'tempo_s': 0.0})

    def _medir(self):
        try:
            m = self.amb.medidor() if self.amb.medidor else None
        except Exception:
            m = None
        return m if isinstance(m, dict) else {}

    # ───────── global planner = selection authority ─────────
    def snapshot(self):
        rows = []
        for n in self.tri:
            s = self.S[n['id']]
            if s.get('bloqueio_factual'):
                rows.append({'necessidade_id':n['id'],'fatos':n['fatos'],'estado':'LACUNA_PENDENTE','rodadas':[],'tentativas':0,'publicar':False,'bloqueio_factual':True})
                continue
            if n.get('necessidade') == 'territorio':
                rows.append({'necessidade_id': n['id'], 'fatos': n['fatos'], 'estado': 'DELEGAR_ATLAS', 'rodadas': [], 'tentativas': 0, 'publicar': False})
                continue
            ok = [c for c in s['aprovados'] if identidade(c)]
            rodada = {'rodada': 1, 'pesquisa': {'id': n['id'], 'buscas': copy.deepcopy(s['buscas']), 'candidatos': s['inspecionados']},
                      'cobertura': {'tentativas': len(s['trilha']), 'trilha': s['trilha']}}
            row = {'necessidade_id': n['id'], 'fatos': n['fatos'], 'estado': 'CANDIDATO_PRIVADO_REVISADO' if ok else 'LACUNA_PENDENTE',
                   'rodadas': [rodada], 'tentativas': len(s['trilha']), 'publicar': False, 'pronto_para_render': False,
                   'diretor_e405': {'natureza': s['nat'], 'aprovados': len(ok), 'esgotada': s['esgotada'],
                                    'proxima_acao': 'PRODUZIR_COMPLEMENTO_NATIVO' if s['complemento'] else ('USAR_EVIDENCIA_REVISADA' if ok else 'LACUNA')}}
            if ok:
                pref = self.chosen.get(n['id'])
                sel = next((c for c in ok if pref and (pref.get('candidate') or {}).get('aquisicao', {}).get('sha256') == c['aquisicao']['sha256']), ok[0])
                row['selecionado'] = list(identidade(sel))
            rows.append(row)
        return {'publish': False, 'triagem': self.tri, 'cobertura': rows}

    def avaliar(self):
        """Ask the global planner which needs are still real gaps. Its choice
        (and conflicts: same page/bytes/window, semantic repetition) drives
        the next acquisitions; nothing is chosen greedily here."""
        # E407 efficiency: the global planner and the narrative feedback are
        # pure functions of the approved evidence; when no approval changed
        # since the last evaluation their answer cannot change (run 48466845657:
        # 23 evaluations = 423 s). Re-evaluate only on a real change.
        snap = self.snapshot()
        marca = json.dumps([(r['necessidade_id'], r['estado'], r.get('selecionado'),
                             sorted(str(identidade(c)) for c in self.S.get(r['necessidade_id'], {}).get('aprovados', [])))
                            for r in snap['cobertura']], sort_keys=True, default=str)
        if self.amb.planejador_puro and marca == getattr(self, '_marca_avaliada', None):
            self.cont['avaliacoes_reutilizadas'] = self.cont.get('avaliacoes_reutilizadas', 0) + 1
            return
        self._marca_avaliada = marca
        self.cont['avaliacoes_planejador'] += 1
        t0 = self.amb.relogio()
        try:
            self.chosen, self.gate = self.amb.planejar(snap)
        except Exception as e:  # the planner rejected the snapshot: record, never bypass
            self.chosen, self.gate = {}, {'erro_planejador': type(e).__name__ + ':' + str(e)[:200], 'lacunas': []}
            self.log.append({'acao': 'PLANEJADOR_FALHOU', 'erro': self.gate['erro_planejador']})
        self.fases['planejamento_s'] += self.amb.relogio() - t0
        if self.amb.narrativa is not None:
            t0 = self.amb.relogio()
            antes = (self.narr or {}).get('capacidade_viavel_s') or 0
            try:
                self.narr = self.amb.narrativa(snap) or {}
            except Exception as e:  # never bypass: record and keep the planner's gaps
                self.narr = {'erro': type(e).__name__ + ':' + str(e)[:160]}
            self.prior_narr = {i for i in self.narr.get('necessidades_prioritarias') or [] if i in self.S}
            # E407: when the edit first became viable (time-to-viable plan).
            if self.narr.get('aplicado') and 'viavel_em_s' not in self.cont:
                self.cont['viavel_em_s'] = round(self.amb.relogio() - self.t_inicio, 1)
            self.fases['planejamento_s'] += self.amb.relogio() - t0
            self.log.append({'acao': 'REALIMENTACAO_NARRATIVA', 'motivo': self.narr.get('motivo') or self.narr.get('erro'),
                             'capacidade_viavel_s': self.narr.get('capacidade_viavel_s'),
                             'ganho_s': round((self.narr.get('capacidade_viavel_s') or 0) - antes, 3),
                             'unidades_faltantes': self.narr.get('unidades_faltantes'), 'prioritarias': sorted(self.prior_narr)})
        # A private individual approval does not resolve a global edit conflict.
        self.prior_narr |= {i for i in self.sementes if i in self.S and i not in self.chosen}
        usados = set()
        for i, ch in self.chosen.items():
            c = ch.get('candidate') or {}
            h = (c.get('aquisicao') or {}).get('sha256')
            if h:
                usados.add(h)
        for nid, s in self.S.items():
            if nid in self.chosen or not s['aprovados']:
                s['excluir_uso'] = set()
                continue
            # A still image is indivisible, but a video can contain different
            # independently reviewed actions. Do not blacklist the whole video.
            s['excluir_uso'] = usados
            for c in s['aprovados']:
                if c.get('tipo')=='video' and c.get('revisao_adicional_possivel') is True:
                    self._reabrir_video(s,c)
            if not s.get('replanejada'):
                s['replanejada'] = True
                self.cont['replanejamentos'] += 1
                self.log.append({'acao': 'REPLANEJAR_ALTERNATIVA', 'necessidade': nid, 'motivo': 'APROVADA_NAO_SELECIONADA_PELO_PLANO_GLOBAL',
                                 'originais_em_uso': sorted(usados)[:12]})
        # E406/E407: a sentence the narrative selector still cannot voice
        # (missing or too short for its words) first gets more reviewed
        # windows (contiguous ones first) of the videos ALREADY approved for it (existing
        # bytes, no new search). Only clips whose exploration still shows
        # promising unseen windows are reopened; the planner rejects overlap.
        faltam = {str(k).split(':')[0] for k in (self.narr or {}).get('unidades_faltantes') or []}
        for nid, s in self.S.items():
            if nid not in self.chosen or not (set(s['n'].get('fatos') or ()) & faltam):
                continue
            for c in s['aprovados']:
                if c.get('tipo') == 'video' and c.get('revisao_adicional_possivel') is True and self._reabrir_video(s, c):
                    self.cont['replanejamentos'] += 1
                    self.log.append({'acao': 'REABRIR_ACAO_CURTA', 'necessidade': nid, 'motivo': 'UNIDADE_DE_ACAO_SEM_CAPACIDADE'})

    def deficit_capitulo(self, k):
        cap = sum(ch.get('cap', 0) for i, ch in self.chosen.items() if self.cap_de.get(i) == k)
        return round(self.est_cap.get(k, 0) - cap, 3)

    def metas_temporais(self):
        # Native deliveries have not been rendered/reviewed yet. Do not
        # spend searches trying to compensate for their unknown duration.
        return {k: target for k, target in self.est_cap.items()
                if not any(self.cap_de.get(i) == k and
                           (s['n'].get('necessidade') == 'territorio' or s['complemento'])
                           for i, s in self.S.items())}

    def lacunas(self):
        out = []
        metas = self.metas_temporais()
        for n in self.tri:
            s = self.S[n['id']]
            if n.get('necessidade') == 'territorio' or s['complemento'] or s.get('bloqueio_factual'):
                continue
            nid = n['id']
            if nid in self.prior_narr:
                out.append(nid)          # the narrative still lacks this sentence (e.g. a filmed hook)
                continue
            if nid in self.chosen:
                k = self.cap_de.get(nid)
                if k not in metas or self.deficit_capitulo(k) <= .5:
                    continue
                # First cover missing needs; only then seek more usable time.
                if any(self.cap_de.get(i) == k and i not in self.chosen and
                       not other['n'].get('opcional') for i, other in self.S.items()):
                    continue
            out.append(nid)
        return out

    # ───────── candidates ─────────
    @staticmethod
    def _excluido_uso(s,c):
        return c.get('tipo')!='video' and c.get('sha_catalogo') in s['excluir_uso']

    def _reabrir_video(self,s,c):
        """Only another batch with evidence of temporal progress. Preserve all
        earlier approved records; the global planner still rejects overlap."""
        k=identidade(c)
        if any(identidade(x)==k for x in s['fila']):return False
        vistas=sum(1 for j in c.get('janelas') or [] if 'decisao' in j)
        if not vistas or vistas<=s['reaberturas'].get(k,-1):return False
        s['reaberturas'][k]=vistas
        s['vistos'].discard(k)
        s['shas_rejeitados'].discard((c.get('aquisicao') or {}).get('sha256'))
        nova=copy.deepcopy(c)
        nova.pop('decisao',None);nova.pop('selecao_janela',None)
        nova['explorar_intervalos_distintos']=True
        s['fila'].insert(0,nova);s['esgotada']=False
        self.log.append({'acao':'REABRIR_JANELAS_PROMISSORAS','necessidade':s['n']['id'],'janelas_revisadas':vistas})
        return True

    def _admitir(self, s, c):
        n = s['n']
        from src.v4.formatos.revisao_documental import incompatibilidade_metadados
        k = identidade(c)
        if not k[1] or k in s['vistos']:
            return False
        sha_local = c.get('sha_catalogo')
        if sha_local and sha_local in s['shas_rejeitados']:
            s['vistos'].add(k); return False
        if self._excluido_uso(s,c):return False
        motivo = None
        if (s['nat'] == 'acao_especifica' or n.get('evidencia_visual') == 'movimento') and c.get('tipo') != 'video':
            motivo = 'FOTO_NAO_DEMONSTRA_ACAO'
        elif s['nat'] == 'acao_especifica' and c.get('natureza_preliminar') == 'REPRESENTACAO_DECLARADA':
            motivo = 'REPRESENTACAO_NAO_E_REGISTRO'
        elif not _procedencia_pov(n, c):
            motivo = 'PONTO_DE_VISTA_SEM_PROCEDENCIA'
        elif incompatibilidade_metadados(n, c) and not n.get('candidato_restrito') and not (c.get('fonte') == 'biblioteca_v3' and (c.get('pista_revisao_mesmo_escopo') or sha_local in self.prog_aprovados.get(n['id'], ()))):
            motivo = 'METADADOS_INCOMPATIVEIS'
        if motivo:
            s['vistos'].add(k)
            self.cont['candidatos_descartados_metadados'] += 1
            self._t(c.get('fonte'), n['id'])['descartes_metadados'] += 1
            self._inv(n['id'], 'REJEITADA', fonte=c.get('fonte'), ref=str(k[1])[:120], motivo=motivo, sem_aquisicao=True)
            return False
        # A remote lead whose original is already in the restored library is
        # reviewed from the local bytes: no second download.
        h = self.prog_identidades.get(k)
        if h and c.get('fonte') != 'biblioteca_v3' and self.amb.local_por_sha:
            loc = self.amb.local_por_sha(h, c)
            if loc:
                self.cont['candidatos_substituidos_por_original_local'] += 1
                s['vistos'].add(k)
                c = loc
                if identidade(c) in s['vistos'] or h in s['shas_rejeitados'] or self._excluido_uso(s,c):
                    return False
        # Several routes may offer the same candidate before inspection.
        if any(identidade(x) == identidade(c) or (c.get('sha_catalogo') and x.get('sha_catalogo') == c['sha_catalogo']) for x in s['fila']):
            self.cont['duplicatas_fila'] += 1
            return False
        s['fila'].append(c)
        self._t(c.get('fonte'), n['id'])['pistas_unicas'] += 1
        self._inv(n['id'], 'DESCOBERTA', fonte=c.get('fonte'), ref=str(identidade(c)[1])[:120])
        return True

    def _ordenar_fila(self, s):
        from src.v4.formatos.revisao_documental import ordenar_candidatos
        base = ordenar_candidatos(s['n'], s['fila'])
        prov = lambda nome: type('P', (), {'nome': nome, 'especialidades': ()})()
        total = sum(m.get('consultas', 0) for f in self.rend.d.values() for m in f.values()) + 2
        aprovados_antes = self.prog_aprovados.get(s['n']['id'], set())
        def chave(ic):
            i, c = ic
            local = c.get('fonte') == 'biblioteca_v3'
            mesmo_escopo = local and (c.get('sha_catalogo') in aprovados_antes or c.get('pista_revisao_mesmo_escopo'))
            pr = self.rend.prioridade(prov(c.get('fonte')), s['nat'], total)
            return (c.get('pretriagem_e407') == 'nao', 0 if mesmo_escopo else 1, -pr[1], -pr[2], i)
        s['fila'] = [c for _, c in sorted(enumerate(base), key=chave)]

    # ───────── actions ─────────
    def _pretriar(self, s, c):
        """E407: True when ``c`` was deferred (subject absent from its preview).
        One batched preview review per need; the deferred candidate stays in
        the queue (last) and is still inspected if nothing better remains."""
        known = self.prog_aprovados.get(s['n']['id'], set())
        def isento(x):
            # an exact-scope earlier approval is reused for free: never pre-triaged
            return x.get('fonte') == 'biblioteca_v3' and (x.get('sha_catalogo') in known or x.get('pista_revisao_mesmo_escopo'))
        if self.amb.pretriar is None or isento(c) or 'pretriagem_e407' in c:
            return False
        lote = [c] + [x for x in s['fila'] if not isento(x) and 'pretriagem_e407' not in x][:5]
        try:
            ver, n_prev = self.amb.pretriar(s['n'], lote)
        except Exception as e:
            self.cont['pretriagem_falhas'] += 1
            self.log.append({'acao': 'PRETRIAGEM_FALHOU', 'necessidade': s['n']['id'], 'erro': type(e).__name__})
            for x in lote:
                x['pretriagem_e407'] = 'sem_previa'
            return False
        if n_prev:
            self.cont['pretriagem_chamadas'] += 1
            self.cont['pretriagem_previas'] += n_prev
        for x in lote:
            x['pretriagem_e407'] = ver.get(str(x.get('pagina') or x.get('url') or x.get('sha_catalogo') or '')) or 'sem_previa'
        if c['pretriagem_e407'] != 'nao':
            return False
        s['fila'].append(c)
        self.cont['pretriagem_adiadas'] += 1
        tam = c.get('tamanho_declarado')
        if type(tam) is int and tam > 0:
            self.cont['pretriagem_bytes_evitados_declarados'] += tam
        self._inv(s['n']['id'], 'ADIADA_PRETRIAGEM', fonte=c.get('fonte'), ref=str(identidade(c)[1])[:120])
        return True

    def _inspecionar(self, s, c):
        n = s['n']
        k = identidade(c)
        s['vistos'].add(k)
        self.cont['inspecoes'] += 1
        t0, m0 = self.amb.relogio(), self._medir()
        try:
            d = self.amb.inspecionar(c, n)
        except Exception as e:  # technical, never an editorial rejection
            d = {'estado': 'FALHA', 'motivo': type(e).__name__, 'falha_tecnica': True}
        dt, m1 = self.amb.relogio() - t0, self._medir()
        local = c.get('fonte') == 'biblioteca_v3'
        self.fases['inspecao_local_s' if local else 'inspecao_externa_s'] += dt
        tel = self._t(c.get('fonte'), n['id'])
        tel['inspecoes'] += 1; tel['tempo_s'] += dt
        for key in ('http', 'bytes', 'visao'):
            tel[key] += max(0, (m1.get(key) or 0) - (m0.get(key) or 0))
        classe = classificar(d, n['id'])
        self.classes[classe] += 1
        c['decisao'] = d
        # Remember the actual acquired bytes for subsequent routes in this session.
        # No editorial approval transfers between needs or source aliases.
        h = (c.get('aquisicao') or {}).get('sha256')
        if h:
            self.prog_identidades[k] = h
        c['classe_resultado'] = classe
        s['inspecionados'].append(c)
        s['trilha'].append({'key': list(k), 'decisao': d})
        if aprovada(d, n['id']):
            s['aprovados'].append(c)
            self.cont['aprovacoes'] += 1
            w = c.get('selecao_janela') or {}
            tel['aprovacoes'] += 1
            tel['segundos_uteis_brutos'] += float((w.get('duracao_s') or 0) if c.get('tipo') == 'video' else FOTO_S)
            self._inv(n['id'], 'REVISADA_APROVADA', fonte=c.get('fonte'), sha256=(c.get('aquisicao') or {}).get('sha256'),
                      revisao_id=d.get('revisao_id'), segundos=w.get('duracao_s') if c.get('tipo') == 'video' else FOTO_S)
            self.log.append({'acao': 'APROVADA', 'necessidade': n['id'], 'fonte': c.get('fonte'), 'revisao_id': d.get('revisao_id')})
            return 'APROVADA'
        if d.get('estado') == 'ORCAMENTO' and (local or (classe == 'PENDENTE_ANALISE' and self.amb.pode_continuar())):
            # A cache miss / expired session / deferred angle is not negative
            # visual evidence, and a pending external item does not end the
            # session. Keep it pending, never blacklist its bytes.
            self.cont['adiadas_sem_revisao'] += 1
            self.cont['pendentes_sem_revisao'] += 1
            tel['pendentes'] += 1
            self._inv(n['id'], 'ADIADA_SEM_REVISAO', fonte=c.get('fonte'), motivo=d.get('motivo'), classe=classe)
            s.setdefault('pendentes', []).append({'ref': list(k), 'motivo': d.get('motivo')})
            if not self.amb.pode_continuar():
                self.parada = self.parada or 'PROVEDOR_OU_TEMPO'
            return 'ADIADA'
        if d.get('estado') == 'ORCAMENTO':
            # provider/time/accounting stop: no further fresh inspections this session
            s['vistos'].discard(k); s['inspecionados'].pop(); s['trilha'].pop()
            self.parada = 'ORCAMENTO_OU_PROVEDOR:' + str(d.get('motivo'))
            self.log.append({'acao': 'PARADA', 'motivo': self.parada, 'classe': classe})
            return 'PARADA'
        if d.get('falha_tecnica') or d.get('estado') in ('FALHA', 'FALHA_VISAO'):
            t = s['transitorias'][k] = s['transitorias'].get(k, 0) + 1
            from src.v4 import provedores_e405 as PV
            if t <= MAX_TRANSITORIAS and d.get('categoria_falha') in PV.TRANSITORIAS:
                s['vistos'].discard(k); s['fila'].append(c)
                self.log.append({'acao': 'FALHA_TRANSITORIA_REENFILEIRADA', 'necessidade': n['id'], 'tentativa': t})
            tel['falhas'] += 1
            self._inv(n['id'], 'FALHA_TECNICA', fonte=c.get('fonte'), categoria=d.get('categoria_falha') or d.get('motivo'), classe=classe)
            return 'FALHA'
        if classe in ('METADADO_INSUFICIENTE', 'CONFLITO_DE_USO'):
            # not a visual negative: the bytes stay usable for other needs/sessions
            tel['pendentes'] += 1
            self._inv(n['id'], 'NAO_REVISADA', fonte=c.get('fonte'), motivo=d.get('motivo'), classe=classe)
            return 'NAO_REVISADA'
        self.cont['rejeicoes'] += 1
        tel['rejeicoes_editoriais'] += 1
        self._inv(n['id'], 'REJEITADA', fonte=c.get('fonte'), motivo=d.get('motivo'), sha256=(c.get('aquisicao') or {}).get('sha256'))
        h = (c.get('aquisicao') or {}).get('sha256')
        prior_positive=any((x.get('aquisicao') or {}).get('sha256')==h for x in s['aprovados']) if h else False
        if h and not prior_positive:
            s['shas_rejeitados'].add(h)
        if c.get('revisao_adicional_possivel') is True:
            if c.get('tipo')=='video':
                self._reabrir_video(s,c)
            elif k not in s['reaberturas']:
                # Preserve the existing one-time still-image format/refinement retry.
                s['reaberturas'][k]=0
                s['vistos'].discard(k);s['shas_rejeitados'].discard(h);s['fila'].append(copy.deepcopy(c))
        return 'REJEITADA'

    def _rota(self, s, rota):
        n = s['n']
        self.cont['buscas_rotas'] += 1
        rede = rota in ('referencias', 'catalogos', 'assunto', 'necessidade')
        # E407: targeted review of ALREADY STORED originals (no search, no
        # download): only the local library route is opened.
        if os.getenv('CORINGA_E407_SOMENTE_ACERVO') == '1' and rota != 'local':
            self.log.append({'acao': 'ROTA_FORA_DO_ACERVO_IGNORADA', 'necessidade': n['id'], 'rota': rota})
            s['rotas'] = [r for r in s['rotas'] if r == 'local']
            return 0
        if rede and not self.amb.pode_continuar():
            self.parada = self.parada or 'PROVEDOR_OU_TEMPO'
            s['rotas'] = [r for r in s['rotas'] if r in ('local', 'pool')]
            return 0
        antes = len(s['fila'])
        cands, buscas = [], []
        t0 = self.amb.relogio()
        try:
            if rota == 'local':
                cands = self.amb.local(n) or []
            elif rota == 'referencias' and self.amb.referencias:
                cands = self.amb.referencias(n) or []
            elif rota == 'pool' and self.amb.pool:
                cands = self.amb.pool(n) or []
            elif rota == 'catalogos' and self.amb.catalogos:
                self.amb.catalogos()
            elif rota == 'assunto' and self.amb.assunto:
                cands, buscas = self.amb.assunto(n) or ([], [])
            elif rota == 'necessidade' and self.amb.buscar:
                cands, buscas = self.amb.buscar(n, somente_video=s['nat'] == 'acao_especifica' or n.get('evidencia_visual') == 'movimento')
        except (ValueError, RuntimeError, OSError) as e:
            self.log.append({'acao': 'ROTA_FALHOU', 'necessidade': n['id'], 'rota': rota, 'erro': type(e).__name__})
        self.fases['descoberta_s'] += self.amb.relogio() - t0
        s['buscas'].extend(buscas or [])
        for b in buscas or []:
            self._t(b.get('fonte') if isinstance(b, dict) else rota, n['id'])['consultas'] += 1
        for c in cands:
            self._admitir(s, c)
        novos = len(s['fila']) - antes
        self.log.append({'acao': 'ROTA', 'necessidade': n['id'], 'rota': rota, 'novos_na_fila': novos, 'buscas': len(buscas or [])})
        if rede and rota != 'catalogos':
            if novos == 0:
                s['buscas_rede_sem_ganho'] += 1
        if rota == 'necessidade':
            s['necessidade_sem_ganho'] = 0 if novos else s.get('necessidade_sem_ganho', 0) + 1
            if buscas and s['necessidade_sem_ganho'] < LOTES_SEM_PROGRESSO:
                s['rotas'].append('necessidade')
            else:
                self.log.append({'acao': 'ROTA_ENCERRADA', 'necessidade': n['id'], 'rota': rota,
                                 'motivo': 'AGENDA_DE_FONTES_ESGOTADA' if not buscas else 'SEM_PROGRESSO_EM_LOTES_CONSECUTIVOS'})
        return novos

    def _encaminhar_complemento(self, s, motivo):
        s['complemento'] = True
        self.cont['complementos_encaminhados'] += 1
        self._inv(s['n']['id'], 'COMPLEMENTO_POTENCIAL', motivo=motivo)
        self.log.append({'acao': 'ENCAMINHAR_COMPLEMENTO_NATIVO', 'necessidade': s['n']['id'], 'motivo': motivo})

    ROTAS_REDE = ('referencias', 'catalogos', 'assunto', 'necessidade')

    def _armazenado(self, c):
        if c.get('fonte') == 'biblioteca_v3':
            return True
        h = self.prog_identidades.get(identidade(c))
        return bool(h and self.amb.local_por_sha and self.amb.local_por_sha(h, c))

    def _escolher(self, s):
        """Fair share between unreviewed local originals and external leads.
        An exact-scope earlier approval is always reused first; otherwise the
        class with fewer inspections for this need goes next (tie: local, no
        download), each class ordered by the director's yield."""
        self._ordenar_fila(s)
        known = self.prog_aprovados.get(s['n']['id'], set())
        for i, c in enumerate(s['fila']):
            if c.get('fonte') == 'biblioteca_v3' and (c.get('sha_catalogo') in known or c.get('pista_revisao_mesmo_escopo')):
                return s['fila'].pop(i)
        locais = [i for i, c in enumerate(s['fila']) if c.get('fonte') == 'biblioteca_v3']
        externos = [i for i, c in enumerate(s['fila']) if c.get('fonte') != 'biblioteca_v3']
        if externos and self.amb.pode_continuar():
            feitas = s.setdefault('feitas', {'local': 0, 'externo': 0})
            if not locais or feitas['externo'] < feitas['local']:
                return s['fila'].pop(externos[0])
        return s['fila'].pop(locais[0] if locais else 0)

    def passo(self, nid):
        s = self.S[nid]
        if self.amb.cache_disponivel is not None and not self.amb.pode_continuar():
            self.parada = self.parada or 'PROVEDOR_OU_TEMPO'
            return 'PARADA'
        s['acoes'] += 1
        self.cont['acoes'] += 1
        s['fila'] = [c for c in s['fila'] if identidade(c) not in s['vistos'] and not self._excluido_uso(s,c)]
        if os.getenv('CORINGA_E407_SOMENTE_ACERVO') == '1':
            # E407: only originals already stored are reviewed: library items and
            # remote leads whose original bytes were restored with the journal
            # (run 48622138653 dropped the latter and lost an approved need).
            s['fila'] = [c for c in s['fila'] if self._armazenado(c)]
            s['rotas'] = [r for r in s['rotas'] if r == 'local']
            if not s['fila'] and not s['rotas']:
                s['esgotada'] = True
                return 'ESGOTADA'
        known = self.prog_aprovados.get(nid, set())
        exato = any(c.get('fonte') == 'biblioteca_v3' and (c.get('sha_catalogo') in known or c.get('pista_revisao_mesmo_escopo')) for c in s['fila'])
        externos = any(c.get('fonte') != 'biblioteca_v3' for c in s['fila'])
        # A2: discovery precedes inspection while the queue has no external
        # lead. Metadata routes are cheap; a long unreviewed local queue must
        # not consume the session before any other source is explored. An
        # empty/failed route only consumes its own turn.
        if s['rotas'] and not exato and not externos and (s['rotas'][0] in ('local', 'pool') or self.amb.pode_continuar()):
            if s['fila']:
                self.cont['rotas_intercaladas'] += 1
                self.cont['descoberta_antes_de_inspecao'] += 1
            self._rota(s, s['rotas'].pop(0))
            return 'ROTA'
        if s['fila']:
            c = self._escolher(s)
            if c.get('fonte') != 'biblioteca_v3' and not self.amb.pode_continuar():
                s['fila'].insert(0, c)
                self.parada = self.parada or 'PROVEDOR_OU_TEMPO'
                return 'PARADA'
            if self._pretriar(s, c):
                return 'ADIADA_PRETRIAGEM'
            r = self._inspecionar(s, c)
            self._propor(s, c, r)
            feitas = s.setdefault('feitas', {'local': 0, 'externo': 0})
            feitas['local' if c.get('fonte') == 'biblioteca_v3' else 'externo'] += 1
            if self.persist is not None:
                self.persist.concluir_inspecao(s['n'], c, c.get('decisao'), urgente=self._custosa(r, c))
            return r
        # mechanism: literal searches without gain -> existing native complement chain
        if s['nat'] == 'mecanismo' and s['buscas_rede_sem_ganho'] >= BUSCAS_SEM_GANHO_COMPLEMENTO and not s['aprovados']:
            self._encaminhar_complemento(s, 'BUSCAS_REAIS_SEM_GANHO')
            return 'COMPLEMENTO'
        if s['rotas']:
            self._rota(s, s['rotas'].pop(0))
            return 'ROTA'
        s['esgotada'] = True
        if s['nat'] == 'mecanismo' and not s['aprovados']:
            self._encaminhar_complemento(s, 'LACUNA_APOS_BUSCA')
            return 'COMPLEMENTO'
        if not s['aprovados'] and self.amb.complemento is not None and s['n'].get('proposta_dinamica'):
            try:
                novo, motivo = self.amb.complemento(s['n'])
            except (ValueError, KeyError, TypeError) as e:
                novo, motivo = None, 'FALHA:' + type(e).__name__
            self.log.append({'acao': 'AVALIAR_COMPLEMENTO_DINAMICO', 'necessidade': nid, 'resultado': motivo, 'nova': novo and novo['id']})
            if novo is not None:
                self.mapa_unidades.update((self.case.get('editorial_asset_first') or {}).get('complement_units', {}))
                self.adicionar(novo)
                self.cont['complementos_encaminhados'] += 1
                return 'COMPLEMENTO'
        self._inv(nid, 'LACUNA_SEM_SOLUCAO', aprovados=len(s['aprovados']), motivo='CAPACIDADE_TEMPORAL_INSUFICIENTE' if nid in self.chosen else 'COBERTURA_INSUFICIENTE')
        return 'ESGOTADA'

    def _propor(self, s, c, r):
        """Observation of a REVIEWED media item may suggest another sentence it
        shows. Only after a concluded review (not failures/pending), and the
        new need is restricted to the exact bytes; the inspector decides."""
        if self.amb.observar is None or r not in ('APROVADA', 'REJEITADA'):
            return
        cobertas = {self.mapa_unidades.get(i) for i, x in self.S.items() if x['aprovados']}
        try:
            novas = self.amb.observar(s['n'], c, cobertas) or []
        except (ValueError, KeyError, TypeError) as e:
            self.log.append({'acao': 'OBSERVACAO_FALHOU', 'necessidade': s['n']['id'], 'erro': type(e).__name__})
            return
        policy = self.case.get('editorial_asset_first') or {}
        self.mapa_unidades.update(policy.get('review_units', {}))
        k = identidade(c)
        for n in novas:
            u = (n.get('proposta_dinamica') or {}).get('unidade') or self.mapa_unidades.get(n['id'])
            # the same bytes are already queued/reviewed for a need of that sentence
            if any(self.mapa_unidades.get(i) == u and (k in x['vistos'] or any(identidade(q) == k for q in x['fila']))
                   for i, x in self.S.items()):
                if n['id'] not in self.S:
                    self.tri[:]=[x for x in self.tri if x['id']!=n['id']]
                    if self.case.get('necessidades') is not self.tri and 'necessidades' in self.case:
                        self.case['necessidades'][:]=[x for x in self.case['necessidades'] if x['id']!=n['id']]
                    for ch in self.case.get('chapters',[]):
                        ch['needs'][:]=[i for i in ch['needs'] if i!=n['id']]
                    self.case['chapters'][:]=[ch for ch in self.case.get('chapters',[]) if ch['needs'] or not ch.get('dinamico')]
                    policy.get('review_units',{}).pop(n['id'],None)
                    self.mapa_unidades.pop(n['id'],None)
                    self._indices()
                self.log.append({'acao': 'PROPOSTA_REDUNDANTE_IGNORADA', 'necessidade': n['id'], 'unidade': u})
                continue
            if n['id'] not in self.S:
                from src.v4.formatos import asset_first_e405 as AF
                policy.setdefault('review_units',{})[n['id']]=u
                self.mapa_unidades[n['id']]=u
                if n['id'] not in {x['id'] for x in self.tri}:AF._anexar(self.case,self.tri,[n])
                self.adicionar(n, candidatos=[c])

    @staticmethod
    def _custosa(resultado, c):
        """Flush now what would cost a repeated external operation if lost
        (fresh download or fresh vision); batch free cache-only reuse."""
        return resultado == 'APROVADA' or c.get('fonte') != 'biblioteca_v3' or not c.get('revisao_reutilizada')

    def _reserva(self, nid):
        f = (self.S[nid]['n'].get('fatos') or [])
        return bool(f) and set(f) <= self.fatos_reserva

    def _local_pendente(self, nid):
        """Already acquired originals still unreviewed for this need (no download)."""
        s = self.S[nid]
        return not s['esgotada'] and ('local' in s['rotas'] or any(
            c.get('fonte') == 'biblioteca_v3' and identidade(c) not in s['vistos'] for c in s['fila']))

    def passo_acervo(self, nid):
        """One acervo-only step: open the local route or review one local original."""
        s = self.S[nid]
        if 'local' in s['rotas']:
            s['rotas'].remove('local')
            self._rota(s, 'local')
            return 'ROTA'
        loc = [c for c in s['fila'] if c.get('fonte') == 'biblioteca_v3' and identidade(c) not in s['vistos']]
        if not loc:
            return 'ESGOTADA'
        c = loc[0]
        s['fila'].remove(c)
        s['acoes'] += 1
        self.cont['acoes'] += 1
        r = self._inspecionar(s, c)
        s['vistos'].add(identidade(c))
        feitas = s.setdefault('feitas', {'local': 0, 'externo': 0})
        feitas['local'] += 1
        if self.persist is not None:
            self.persist.concluir_inspecao(s['n'], c, c.get('decisao'), urgente=self._custosa(r, c))
        return r

    def proximo(self):
        """Next need: real gaps of the global plan, fairness (fewest actions),
        largest estimated temporal deficit of its chapter, story order."""
        cand = [i for i in self.lacunas() if not self.S[i]['esgotada']]
        if not cand:
            return None
        def prioridade(i):
            # Reuse earlier exact-scope approvals before spending fresh vision.
            # Afterwards resolve the original promise's missing units before
            # alternatives/context. Individual approvals do not count if the
            # global planner cannot actually use their interval.
            st = self.S[i]
            unit = self.mapa_unidades.get(i)
            unidades_cobertas = {self.mapa_unidades.get(j) for j in self.chosen}
            exact = bool(self.prog_aprovados.get(i)) and not st['aprovados'] and ('local' in st['rotas'] or any(c.get('sha_catalogo') in self.prog_aprovados.get(i, ()) for c in st['fila']))
            central = unit in self.unidades_centrais and unit not in unidades_cobertas
            rede_reserva = self._reserva(i) and not self._local_pendente(i)
            return (not exact, not central, rede_reserva, i not in self.prior_narr,
                    bool(st['aprovados']) and i in self.chosen,
                    st['acoes'], i not in self.prioridade_editorial,
                    -self.deficit_capitulo(self.cap_de.get(i, -1)), self.ordem.get(i, 1 << 20))
        return min(cand, key=prioridade)

    # ───────── main ─────────
    def executar(self):
        # Inventory BEFORE acquisition: territory -> ATLAS (no footage search);
        # local/acervo candidates are the first route of every other need.
        for n in self.tri:
            if n.get('necessidade') == 'territorio':
                self._inv(n['id'], 'COMPLEMENTO_POTENCIAL', modalidade='atlas_map', motivo='HIERARQUIA_NATUREZA')
        self.avaliar()
        while True:
            # E406: acquisition is a means, not a quota. Once the narrative
            # selector already composes a valid >= minimum edit from reviewed
            # evidence, further searches/vision only cost time and bytes.
            if (self.narr or {}).get('aplicado') is True:
                # E406: below the preferred band (but valid) only ALREADY ACQUIRED
                # originals are reviewed for the still missing sentences; no new
                # network search is opened just to lengthen a valid film.
                # Then, for sentences of the authorized brief still without
                # picture (never reserve), the normal route may continue: a
                # valid film below the band keeps its relevant facts.
                fx = (self.narr.get('faixa_duracao') or {}).get('estado')
                abaixo = fx == 'ABAIXO'
                acervo = [i for i in self.lacunas() if self._local_pendente(i)] if abaixo else []
                if acervo and self.amb.pode_continuar():
                    nid = min(acervo, key=lambda i: (i not in self.prior_narr, self.ordem.get(i, 1 << 20)))
                    self.cont['margem_acervo'] = self.cont.get('margem_acervo', 0) + 1
                    if self.passo_acervo(nid) == 'APROVADA':
                        self.avaliar()
                    continue
                # A fact of the authorized brief entirely absent from the film is
                # a loss of content, not of duration: it is still searched even
                # inside the band (reserve facts never are).
                usados = {u.split(':')[0] for u in self.narr.get('unidades_selecionadas') or []}
                ausente = lambda i: not ({*(self.S[i]['n'].get('fatos') or [])} & usados)
                base = [i for i in self.lacunas() if i in self.prior_narr and not self._reserva(i) and not self.S[i]['esgotada']
                        and (abaixo or ausente(i))]
                if base and self.amb.pode_continuar():
                    nid = self.proximo()
                    if nid in base:
                        self.cont['margem_base'] = self.cont.get('margem_base', 0) + 1
                        r = self.passo(nid)
                        if r == 'APROVADA':
                            self.avaliar()
                        if r != 'PARADA':
                            continue
                self.parada = self.parada or 'PLANO_EDITORIAL_VIAVEL'
                self.log.append({'acao': 'ENCERRAR_AQUISICAO', 'motivo': 'PLANO_EDITORIAL_VIAVEL', 'capacidade_viavel_s': self.narr.get('capacidade_viavel_s'),
                                 'fala_estimada_s': self.narr.get('fala_estimada_s'), 'faixa': fx})
                break
            nid = self.proximo()
            if nid is None:
                break
            r = self.passo(nid)
            if r == 'PARADA':
                # finish what is free (restored local originals with stored analyses)
                for i in self.lacunas():
                    s = self.S[i]
                    if self.amb.cache_disponivel is not None and 'local' in s['rotas']:
                        s['rotas'].remove('local')
                        self._rota(s, 'local')
                    s['fila'] = [c for c in s['fila'] if c.get('fonte') == 'biblioteca_v3']
                    while s['fila']:
                        c = s['fila'].pop(0)
                        if identidade(c) in s['vistos']:
                            continue
                        if self.amb.cache_disponivel is not None and not self.amb.cache_disponivel(c, s['n']):
                            self.cont['pendentes_sem_decodificar'] += 1
                            self.cont['pendentes_sem_revisao'] += 1
                            self._t(c.get('fonte'), i)['pendentes'] += 1
                            self._inv(i, 'ADIADA_SEM_REVISAO', fonte=c.get('fonte'), motivo='CACHE_EXATO_AUSENTE_SEM_DECODIFICAR', classe='PENDENTE_ANALISE')
                            s.setdefault('pendentes', []).append({'ref': list(identidade(c)), 'motivo': 'CACHE_EXATO_AUSENTE_SEM_DECODIFICAR'})
                            continue
                        rr = self._inspecionar(s, c)
                        if self.persist is not None:
                            self.persist.concluir_inspecao(s['n'], c, c.get('decisao'), urgente=self._custosa(rr, c))
                break
            if r == 'APROVADA':
                self.avaliar()
        self.avaliar()
        if self.persist is not None:
            self.persist.descarregar()
        return self.relatorio()

    def relatorio(self):
        snap = self.snapshot()
        resumo = {}
        for x in self.inventario:
            resumo[x['estado']] = resumo.get(x['estado'], 0) + 1
        return {'schema': SCHEMA, 'publicar': False, 'direitos_aprovados': False, 'autoridade': 'DIRETOR_E405',
                'laco_legado_executado': False, 'cobertura': snap['cobertura'],
                'plano_global': {'escolhidas': sorted(self.chosen), 'lacunas': self.gate.get('lacunas'), 'capacidade_s': self.gate.get('capacidade_s'),
                                 'erro': self.gate.get('erro_planejador')},
                'deficit_temporal_estimado_s': {k: self.deficit_capitulo(k) for k in self.est_cap},
                'parada': self.parada, 'contadores': self.cont, 'inventario': {'itens': self.inventario, 'resumo': resumo},
                'classes_resultado': dict(self.classes), 'telemetria': self.telemetria(),
                'realimentacao_narrativa': self.narr,
                'necessidades_dinamicas': [n['id'] for n in self.tri if n.get('proposta_dinamica')],
                'rendimento': self.rend.resumo(), 'decisoes': self.log,
                'persistencia': self.persist.resumo() if self.persist is not None else None}


    def telemetria(self):
        """Per source and need; raw approved seconds are NOT selectable capacity."""
        por = [{'fonte': f, 'necessidade': n, **{k: (round(v, 3) if isinstance(v, float) else v) for k, v in m.items()}}
               for (f, n), m in sorted(self.tel.items())]
        bruto = round(sum(x['segundos_uteis_brutos'] for x in self.tel.values()), 3)
        pend = {nid: s.get('pendentes', []) for nid, s in self.S.items() if s.get('pendentes')}
        return {'por_fonte_necessidade': por, 'fases_s': {k: round(v, 3) for k, v in self.fases.items()},
                'capacidade_bruta_aprovada_s': bruto, 'capacidade_selecionavel_s': self.gate.get('capacidade_s'),
                'pendencias_sem_revisao': pend, 'motivo_parada': self.parada or 'FILA_E_ROTAS_ESGOTADAS_OU_COBERTURA'}


# ───────────────────────── persistence DURING acquisition (Tarefa B) ─────────────────────────
class PersistenciaAquisicao:
    """Remote, content-addressed persistence of acquired originals and
    completed reviews while the acquisition runs.

    * every refreshed checkpoint package (original + private analyses +
      receipts/windows/SHA bindings, the existing E250 export) is uploaded by
      content: identical bytes are never re-sent, originals > 40 MB travel as
      SHA-verified segments (ObjetosPersistentes);
    * a progress journal records ONLY completed review decisions;
    * uploads are batched: one manifest per flush (approval -> immediate
      flush; otherwise every ``lote`` completed inspections or ``intervalo_s``);
    * the package of an inspection is always flushed in the same manifest as,
      or before, its journal entry (consistent restoration).
    """
    DIR = 'aquisicao-persistente'
    SCHEMA = 'coringa.e405.aquisicao_persistente.v1'

    def __init__(self, transporte, out, *, raiz=None, limites=None, lote=3, intervalo_s=90.0, relogio=time.monotonic, assincrono=False):
        from src.v4.checkpoint_incremental_e405 import ObjetosPersistentes
        import threading, queue
        # E407 efficiency: package uploads (originals, tens of MB) overlap with
        # the next inspections on ONE background worker (FIFO). Every flush
        # first drains the queue, so a package is still in the same manifest
        # as, or before, its journal entry.
        self._lock = threading.Lock()
        self._fila = queue.Queue() if assincrono else None
        self._erro = None
        if assincrono:
            def _trabalhar():
                while True:
                    item = self._fila.get()
                    try:
                        if item is not None and self._erro is None:
                            with self._lock:
                                self.obj.put(item, dependencias=False, manifestar=False)
                    except Exception as e:  # surfaced at the next flush (never silently lost)
                        self._erro = e
                    finally:
                        self._fila.task_done()
            threading.Thread(target=_trabalhar, daemon=True).start()
        self.out = Path(out)
        self.raiz = Path(raiz) if raiz else self.out
        self.obj = ObjetosPersistentes(transporte, raiz=self.raiz, limites=[self.out] if limites is None else limites)
        self.dir = self.out / self.DIR
        self.p_prog = self.dir / 'progresso.json'
        self.progresso = {'schema': self.SCHEMA, 'publicar': False, 'direitos_aprovados': False, 'concluidas': {}}
        self.lote, self.intervalo_s, self.relogio = lote, intervalo_s, relogio
        self.pendentes, self.ultimo = 0, relogio()
        self.cont = {'pacotes': 0, 'inspecoes_registradas': 0, 'descargas': 0, 'objetos_enviados_inicio': len(self.obj.enviados)}

    # called by Checkpoints after a package export (before the local ZIP)
    def pacote(self, mid, stage):
        _t0 = time.monotonic()
        try:
            return self._pacote(mid, stage)
        finally:
            self.cont['tempo_persistencia_s'] = round(self.cont.get('tempo_persistencia_s', 0) + time.monotonic() - _t0, 2)

    def _pacote(self, mid, stage):
        from src.v4.checkpoint_incremental_e405 import escrever_atomico  # noqa: F401 (same atomic contract)
        dst = self.dir / 'pacotes' / mid
        tmp = dst.with_name(dst.name + '.novo')
        shutil.rmtree(tmp, ignore_errors=True)
        shutil.copytree(stage, tmp, copy_function=_link_ou_copia)
        shutil.rmtree(dst, ignore_errors=True)
        os.replace(tmp, dst)
        for f in sorted(p for p in dst.rglob('*') if p.is_file()):
            if self._fila is not None:
                self._fila.put(f)
            else:
                with self._lock:
                    self.obj.put(f, dependencias=False, manifestar=False)
        self.cont['pacotes'] += 1

    def _drenar(self):
        if self._fila is not None:
            self._fila.join()
        if self._erro is not None:
            e, self._erro = self._erro, None
            raise e

    def concluir_inspecao(self, n, c, d, *, urgente=False):
        if not concluida(d):
            return False
        from src.v4.checkpoint_incremental_e405 import escrever_atomico
        h = (c.get('aquisicao') or {}).get('sha256')
        k = identidade(c)
        chave = f"{n['id']}|{k[0]}|{k[1]}|{h}"
        anterior=self.progresso['concluidas'].get(chave)
        if anterior and anterior.get('estado')=='PERTINENTE_PRIVADO' and d['estado']!='PERTINENTE_PRIVADO':
            # The package contains the new negative windows. Do not destroy
            # the earlier independently approved interval in the resume index.
            anterior['revisao_adicional_possivel']=c.get('revisao_adicional_possivel') is True
            escrever_atomico(self.p_prog,self.progresso)
            self.pendentes+=1
            if urgente:self.descarregar()
            return True
        self.progresso['concluidas'][chave] = {'necessidade_id': n['id'], 'identidade': list(k), 'sha256': h, 'estado': d['estado'],
                                              'motivo': d.get('motivo'), 'revisao_id': d.get('revisao_id'),
                                              'revisao_adicional_possivel': c.get('revisao_adicional_possivel') is True,
                                              'janela': c.get('selecao_janela'), 'biblioteca_id': c.get('biblioteca_id'),
                                              'publicar': False, 'direitos_aprovados': False}
        escrever_atomico(self.p_prog, self.progresso)
        # Intermediate journal revisions need not be uploaded before the
        # matching manifest: persist only the newest atomic state at flush.
        self.pendentes += 1
        self.cont['inspecoes_registradas'] += 1
        if urgente or self.pendentes >= self.lote or self.relogio() - self.ultimo >= self.intervalo_s:
            self.descarregar()
        return True

    def estado(self, nome, dados):
        """Auxiliary resumable state (search cache, attempted queries)."""
        from src.v4.checkpoint_incremental_e405 import escrever_atomico
        p = self.dir / nome
        escrever_atomico(p, dados)
        with self._lock:
            self.obj.put(p, dependencias=False, manifestar=False)

    antes_descarregar = None  # optional: the executor saves its resumable search state in the same manifest

    def descarregar(self):
        _t0 = time.monotonic()
        try:
            return self._descarregar()
        finally:
            self.cont['tempo_persistencia_s'] = round(self.cont.get('tempo_persistencia_s', 0) + time.monotonic() - _t0, 2)

    def _descarregar(self):
        # §737: always (content-addressed: unchanged state is not re-sent). With
        # ``and self.pendentes`` searches made after the last inspection were
        # lost and repeated on resume.
        self._drenar()
        if self.pendentes and self.p_prog.is_file():
            with self._lock:
                self.obj.put(self.p_prog, dependencias=False, manifestar=False)
        if self.antes_descarregar is not None:
            self.antes_descarregar()
        with self._lock:
            ok = self.obj.confirmar()
        if ok:
            self.cont['descargas'] += 1
        self.pendentes, self.ultimo = 0, self.relogio()

    def restaurar(self):
        """Rebuild the journal, packages and auxiliary state from the vault
        BEFORE acquisition resumes. Every object is SHA-verified on download."""
        # E406: the run's object store also holds later-stage outputs (ATLAS
        # proofs, natives) outside this journal's scope; they are not the
        # acquisition journal and must not abort a resume (hidro 48175163018).
        mapa = self.obj._carregar()
        dentro = {k: v for k, v in mapa.items() if self.obj._permitido(self.raiz / k)}
        self.obj._carregar = lambda: dentro
        self.obj.mapa = dentro
        self.obj.restaurar(self.raiz, preservar_existentes=True)
        if self.p_prog.is_file():
            p = json.loads(self.p_prog.read_text(encoding='utf8'))
            if p.get('schema') != self.SCHEMA or p.get('publicar') is not False:
                raise ValueError('E405-AQUISICAO-PROGRESSO-INVALIDO')
            self.progresso = p
        pacotes = sorted(str(d) for d in (self.dir / 'pacotes').glob('*') if (d / 'index.json').is_file()) if (self.dir / 'pacotes').is_dir() else []
        aux = {f.name: json.loads(f.read_text(encoding='utf8')) for f in self.dir.glob('estado-*.json')} if self.dir.is_dir() else {}
        return {'pacotes': pacotes, 'progresso': self.progresso, 'estado': aux}

    def resumo(self):
        return {**self.cont, 'objetos_enviados': len(self.obj.enviados) - self.cont['objetos_enviados_inicio'],
                'concluidas_no_diario': len(self.progresso['concluidas'])}


def _link_ou_copia(src, dst):
    try:
        os.link(src, dst)
    except OSError:
        shutil.copy2(src, dst)
    return dst


def transporte_de_ambiente(env=None):
    """``CORINGA_E405_OBJETOS_AQUISICAO``: ``tag:<release>`` (private vault) or
    ``dir:<path>`` (local transport with the same contract, tests/offline)."""
    env = os.environ if env is None else env
    spec = env.get('CORINGA_E405_OBJETOS_AQUISICAO') or ''
    from src.v4.checkpoint_incremental_e405 import TransporteCofre, TransporteLocal
    if spec.startswith('tag:'):
        return TransporteCofre(spec[4:])
    if spec.startswith('dir:'):
        return TransporteLocal(spec[4:])
    return None
