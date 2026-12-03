"""Canonical operational interface of the documentary engine (P22, P03).

    python -m src.v4.operacao_e405 estado <stage_dir>
    python -m src.v4.operacao_e405 inventario <stage_dir>
    python -m src.v4.operacao_e405 rendimento <stage_dir>
    python -m src.v4.operacao_e405 selecionar <case_id> [--modo private_validation|production]

One entry point that *coordinates* the existing stages of the canonical route
(.github/workflows/qa-documentario-integral-e254.yml) for any registered
brief, independent of benchmarks. It never runs a provider, never renders,
never sends, never changes gates, holds or books: it reads the artifacts each
stage already writes, verifies their hash bindings, invalidates downstream
work selectively when an upstream artifact changed, and states the single
next command to run. Production stays blocked by the existing gate.
"""
from __future__ import annotations
import hashlib
import json
import sys
from pathlib import Path

SCHEMA = 'coringa.operation.state.v1'

# (stage, artifacts, canonical command that (re)produces it)
ETAPAS = (
    ('operacao', ('operacao.json',), 'python -m scripts.operacao_integral_e405'),
    ('cobertura_midia', ('revisao.json',), 'python -m scripts.qa_revisao_documental_e247 "$E405_SPEC" stage_documental/e254 "$E405_CASE" --progressiva --multicenas --integral'),
    ('entregas_nativas', ('entregas_verificadas.json',), 'python -m scripts.entregas_integral_e405 stage_documental/e254 --autonomo'),
    ('roteiro_e_voz', ('integral.json',), 'python -m scripts.qa_documentario_integral_e254 stage_documental/e254'),
    ('render', ('filme.mp4', 'props.json', 'qa.json'), 'render condicional do workflow E254 (Remotion FilmeEditorial)'),
    ('fiscal_deterministico', ('qa-deterministico.json',), 'python -m scripts.qa_deterministico_e405 stage_documental/e254'),
    ('fiscal_pixels', ('qa-pixels-finais.json',), 'python -m scripts.qa_pixels_finais_e405 stage_documental/e254'),
    ('entrega_privada', ('delivery.json',), 'python -m scripts.documentario_telegram stage_documental/e254 --titulo "$TITULO" --canonical'),
)


def _sha(p: Path) -> str:
    with p.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def _json(p: Path):
    try:
        return json.loads(p.read_text(encoding='utf8'))
    except (OSError, ValueError):
        return None


def _verificar(nome: str, root: Path) -> tuple[str, str | None]:
    """(status, reason). status in CONCLUIDA, AUSENTE, BLOQUEADA, INVALIDA."""
    if nome == 'operacao':
        d = _json(root / 'operacao.json') or {}
        return ('CONCLUIDA', None) if d.get('publish') is False and d.get('case_id') else ('INVALIDA', 'OPERACAO_SEM_ESCOPO_PRIVADO')
    if nome == 'cobertura_midia':
        d = _json(root / 'revisao.json') or {}
        return ('CONCLUIDA', None) if d.get('publish') is False and d.get('cobertura') is not None else ('INVALIDA', 'REVISAO_SEM_COBERTURA')
    if nome == 'entregas_nativas':
        return ('CONCLUIDA', None) if isinstance(_json(root / 'entregas_verificadas.json'), dict) else ('INVALIDA', 'ENTREGAS_ILEGIVEIS')
    if nome == 'roteiro_e_voz':
        d = _json(root / 'integral.json') or {}
        if d.get('pronto_para_render_privado') is True:
            return 'CONCLUIDA', None
        return 'BLOQUEADA', str(d.get('motivo') or ('COBERTURA_INSUFICIENTE' if d.get('pronto_para_tts') is False else 'SEM_RENDER_AUTORIZADO'))[:200]
    if nome == 'render':
        qa = _json(root / 'qa.json') or {}
        if qa.get('video_sha256') != _sha(root / 'filme.mp4') or qa.get('props_sha256') != _sha(root / 'props.json'):
            return 'INVALIDA', 'FILME_OU_PROPS_DIFERENTES_DO_QA'
        return 'CONCLUIDA', None
    if nome in ('fiscal_deterministico', 'fiscal_pixels'):
        f = 'qa-deterministico.json' if nome == 'fiscal_deterministico' else 'qa-pixels-finais.json'
        d = _json(root / f) or {}
        if d.get('video_sha256') != _sha(root / 'filme.mp4'):
            return 'INVALIDA', 'RELATORIO_DE_OUTRO_FILME'
        return ('CONCLUIDA', None) if d.get('status') == 'PASS' else ('BLOQUEADA', 'REPROVADO_' + nome.upper())
    if nome == 'entrega_privada':
        d = _json(root / 'delivery.json') or {}
        if d.get('video_sha256') != _sha(root / 'filme.mp4'):
            return 'INVALIDA', 'RECIBO_DE_OUTRO_FILME'
        return ('CONCLUIDA', None) if d.get('enviado') is True and d.get('message_id') else ('BLOQUEADA', 'ENTREGA_NAO_CONFIRMADA')
    return 'INVALIDA', 'ETAPA_DESCONHECIDA'


OPCIONAIS = ('entregas_nativas',)


def estado(root) -> dict:
    root = Path(root)
    rows, quebra, proxima = [], None, None
    for nome, arquivos, comando in ETAPAS:
        if quebra is not None:
            rows.append({'etapa': nome, 'status': quebra[1], 'depende_de': quebra[0]}); continue
        if not all((root / a).is_file() for a in arquivos):
            status, motivo = ('OPCIONAL_AUSENTE' if nome in OPCIONAIS else 'AUSENTE'), None
        else:
            try:
                status, motivo = _verificar(nome, root)
            except (OSError, ValueError, KeyError, TypeError) as e:
                status, motivo = 'INVALIDA', type(e).__name__
        rows.append({'etapa': nome, 'status': status, **({'motivo': motivo} if motivo else {}), 'comando': comando})
        if status in ('CONCLUIDA', 'OPCIONAL_AUSENTE'):
            continue
        if proxima is None:
            proxima = {'etapa': nome, 'status': status, 'comando': comando, **({'motivo': motivo} if motivo else {})}
        # Selective invalidation: an upstream artifact that no longer matches
        # invalidates everything after it; an absent/blocked one leaves the
        # downstream stages waiting (their old artifacts are not trusted).
        quebra = (nome, 'INVALIDADA_POR_DEPENDENCIA' if status == 'INVALIDA' else 'AGUARDANDO_DEPENDENCIA')
    quarentena = _json(root / 'quarentena.json')
    return {'schema': SCHEMA, 'publish': False, 'production_release': False, 'etapas': rows, 'proxima_acao': proxima,
            'quarentena': quarentena.get('motivos') if isinstance(quarentena, dict) else None,
            'homologado': False}


ESTADOS_INVENTARIO = ('DESCOBERTA', 'ADQUIRIDA', 'REVISADA_APROVADA', 'REJEITADA', 'FALHA_TECNICA',
                      'CAPACIDADE_NATIVA_POTENCIAL', 'COMPLEMENTO_EM_PRODUCAO', 'COMPLEMENTO_VALIDADO', 'LACUNA_SEM_SOLUCAO')


def inventario(root) -> dict:
    """P03: one shared visual inventory with explicit states.
    Only REVISADA_APROVADA and COMPLEMENTO_VALIDADO count as evidence;
    potential native capacity is listed but never credited."""
    root = Path(root)
    rev = _json(root / 'revisao.json') or {}
    ent = _json(root / 'entregas_verificadas.json') or {}
    itens = []
    af = rev.get('asset_first') or {}
    descobertos = set(af.get('uninspected_asset_ids') or [])
    for aid in sorted(descobertos):
        itens.append({'id': aid, 'estado': 'DESCOBERTA', 'credito_cobertura': False})
    for row in rev.get('cobertura') or []:
        nid = row.get('necessidade_id')
        if row.get('estado') == 'DELEGAR_ATLAS':
            ok = nid in (ent.get('atlas') or {})
            itens.append({'id': nid, 'modalidade': 'atlas_map', 'estado': 'COMPLEMENTO_VALIDADO' if ok else 'CAPACIDADE_NATIVA_POTENCIAL', 'credito_cobertura': ok}); continue
        trilha = [t for r in row.get('rodadas') or [] for t in (r.get('cobertura') or {}).get('trilha', [])]
        if row.get('estado') == 'CANDIDATO_PRIVADO_REVISADO':
            itens.append({'id': nid, 'estado': 'REVISADA_APROVADA', 'selecionado': row.get('selecionado'), 'credito_cobertura': True}); continue
        last = (trilha[-1].get('decisao') if trilha else {}) or {}
        if last.get('falha_tecnica') or last.get('motivo_final') == 'FALHA_TECNICA_PERSISTENTE':
            itens.append({'id': nid, 'estado': 'FALHA_TECNICA', 'categoria': last.get('categoria_falha'), 'credito_cobertura': False}); continue
        if trilha:
            itens.append({'id': nid, 'estado': 'REJEITADA', 'motivo': last.get('motivo') or last.get('estado'), 'credito_cobertura': False}); continue
        itens.append({'id': nid, 'estado': 'LACUNA_SEM_SOLUCAO', 'credito_cobertura': False})
    for k, v in (ent.get('animacoes') or {}).items():
        itens.append({'id': k, 'modalidade': 'animation_clip', 'estado': 'COMPLEMENTO_EM_PRODUCAO', 'credito_cobertura': False})
    for c in ent.get('complementos_revisados') or []:
        itens.append({'id': c.get('need_id') or c.get('id'), 'modalidade': 'animation_clip', 'estado': 'COMPLEMENTO_VALIDADO', 'credito_cobertura': True})
    resumo = {e: sum(i['estado'] == e for i in itens) for e in ESTADOS_INVENTARIO}
    return {'schema': 'coringa.visual_inventory.v1', 'publish': False, 'itens': itens, 'resumo': resumo,
            'evidencia_creditada': sum(i['credito_cobertura'] for i in itens),
            'potencial_nao_creditado': resumo['CAPACIDADE_NATIVA_POTENCIAL'] + resumo['COMPLEMENTO_EM_PRODUCAO']}


def rendimento_fontes(root) -> dict:
    """P04: real yield per source, from the artifacts of one run. Registered
    sources are not capacity: only acquired AND approved bytes count, and the
    seconds reported are raw reviewed capacity (not viable edited duration)."""
    root = Path(root)
    rev = _json(root / 'revisao.json') or {}
    disc = (_json(root / 'descoberta-compartilhada.json') or {}).get('provider_stats') or {}
    fontes: dict[str, dict] = {}

    def f(nome):
        return fontes.setdefault(nome or 'desconhecida', {'consultas': 0, 'consultas_vazias': 0, 'erros_consulta': 0, 'pistas': 0,
                                                          'inspecionados': 0, 'adquiridos': 0, 'aprovados': 0, 'rejeitados': 0,
                                                          'falhas_tecnicas': 0, 'segundos_brutos_aprovados': 0.0,
                                                          'licenca_declarada': 0, 'sem_licenca_declarada': 0})
    for nome, st in disc.items():
        x = f(nome)
        x.update(consultas=st.get('calls', 0), consultas_vazias=st.get('empty', 0), erros_consulta=st.get('errors', 0), pistas=st.get('leads', 0))
    vistos = set()
    for row in rev.get('cobertura') or []:
        for rd in row.get('rodadas') or []:
            for c in (rd.get('pesquisa') or {}).get('candidatos') or []:
                key = (c.get('fonte'), c.get('source_id') or c.get('url'), row.get('necessidade_id'))
                d = c.get('decisao')
                if key in vistos or not isinstance(d, dict):
                    continue
                vistos.add(key)
                x = f(c.get('fonte'))
                x['inspecionados'] += 1
                if c.get('aquisicao'):
                    x['adquiridos'] += 1
                    x['licenca_declarada' if c.get('licenca') else 'sem_licenca_declarada'] += 1
                if d.get('falha_tecnica'):
                    x['falhas_tecnicas'] += 1
                elif d.get('estado') == 'PERTINENTE_PRIVADO':
                    x['aprovados'] += 1
                    w = c.get('selecao_janela') or {}
                    x['segundos_brutos_aprovados'] += float(w.get('duracao_s') or 0) if c.get('tipo') == 'video' else 3.8
                else:
                    x['rejeitados'] += 1
    for x in fontes.values():
        x['segundos_brutos_aprovados'] = round(x['segundos_brutos_aprovados'], 3)
        x['aprovados_por_consulta'] = round(x['aprovados'] / x['consultas'], 3) if x['consultas'] else None
    return {'schema': 'coringa.source_yield.v1', 'publish': False, 'fontes': fontes,
            'nota': 'segundos brutos revisados nao equivalem a duracao editorial viavel; direitos permanecem pendentes de auditoria'}


def selecionar(case_id: str, modo: str = 'private_validation') -> dict:
    """Registered brief selection through the existing contract (no secrets, no books)."""
    from scripts.operacao_integral_e405 import select
    return select(case_id, mode=modo)


def main(argv=None):
    a = list(sys.argv[1:] if argv is None else argv)
    if len(a) >= 2 and a[0] == 'estado':
        out = estado(a[1])
    elif len(a) >= 2 and a[0] == 'inventario':
        out = inventario(a[1])
    elif len(a) >= 2 and a[0] == 'rendimento':
        out = rendimento_fontes(a[1])
    elif len(a) >= 2 and a[0] == 'selecionar':
        out = selecionar(a[1], a[3] if len(a) >= 4 and a[2] == '--modo' else 'private_validation')
    else:
        raise SystemExit(__doc__)
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return out


if __name__ == '__main__':
    main()


# ───────────────────────── P22 (2ª rodada): orquestrador executável ─────────────────────────
class OperacaoBloqueada(RuntimeError):
    pass


AUTORIZACAO_OFFLINE = {'operacoes_externas': False, 'producao': False, 'publicacao': False}


def autorizacao_efetiva(env=None) -> dict:
    """Effective authorization from the EXISTING contracts, never from flags:
    external operations only when the private-validation gate authorizes this
    exact run (portao_validacao_privada_e405.current: branch, event, launch
    proof, books); production only when the consolidation hold is released and
    globally certified; publication only when, additionally, explicitly allowed."""
    import os
    e = dict(os.environ if env is None else env)
    root = Path(__file__).resolve().parents[2]
    hold = _json(root / 'docs/arquitetura/PORTAO_CONSOLIDACAO_E405.json') or {}
    motivos = []
    try:
        from scripts.portao_validacao_privada_e405 import current
        current(e)
        externa = True
    except Exception as exc:  # noqa: BLE001 - any contract failure keeps it closed
        externa = False; motivos.append(str(exc)[:120] or type(exc).__name__)
    producao = hold.get('production_hold') is False and hold.get('global_certification') is True
    if not producao:
        motivos.append('E405-HOLD-DE-PRODUCAO')
    publicacao = producao and hold.get('publication_allowed') is True
    if not publicacao:
        motivos.append('E405-PUBLICACAO-NAO-AUTORIZADA')
    return {'operacoes_externas': externa, 'producao': producao, 'publicacao': publicacao, 'motivos': motivos}


def validar_brief(brief: dict) -> dict:
    """Structurally valid UNREGISTERED brief (no code change per subject).
    Each claim: text, https source, and its evidence references."""
    if not isinstance(brief, dict) or brief.get('publish') is not False or not isinstance(brief.get('tema'), str) or not brief['tema'].strip():
        raise ValueError('E405-BRIEF-ESCOPO')
    if brief.get('modo') not in ('tema_solicitado', 'pauta_automatica'):
        raise ValueError('E405-BRIEF-MODO')
    caps = brief.get('capitulos')
    if not isinstance(caps, list) or not caps:
        raise ValueError('E405-BRIEF-CAPITULOS')
    for ch in caps:
        if not isinstance(ch.get('titulo'), str) or not isinstance(ch.get('afirmacoes'), list) or not ch['afirmacoes']:
            raise ValueError('E405-BRIEF-CAPITULO')
        for a in ch['afirmacoes']:
            if not isinstance(a.get('texto'), str) or not str(a.get('fonte', '')).startswith('https://') or not a.get('evidencias'):
                raise ValueError('E405-BRIEF-AFIRMACAO')
    return brief


class Orquestrador:
    """Runs the canonical stages with verifiable bindings.

    Each stage declares the artifacts/params it depends on. Its record stores the
    stage contract version, the SHA of every input and of every output. On
    resume a stage is skipped only if its inputs still hash the same AND its
    outputs still exist with the recorded SHA; otherwise it reruns, and every
    stage depending on a changed artifact reruns too (selective invalidation).
    External operations, production and publication are separate authorizations.
    """

    def __init__(self, root, *, autorizacao=None, persistir=None, env=None):
        self.root = Path(root); self.root.mkdir(parents=True, exist_ok=True)
        # 3ª rodada: the caller can only RESTRICT; what is allowed comes from the
        # existing security contracts (hold + private validation gate).
        self.contrato = autorizacao_efetiva(env)
        pedido = {**AUTORIZACAO_OFFLINE, **(autorizacao or {})}
        self.aut = {k: bool(pedido[k]) and bool(self.contrato[k]) for k in AUTORIZACAO_OFFLINE}
        self.estado_p = self.root / 'orquestracao.json'
        self.registro = _json(self.estado_p) or {'schema': 'coringa.orchestration.v1', 'publish': False, 'etapas': {}}
        self.persistir = persistir  # callable(path) -> remote persistence of outputs (P16)
        self.execucoes = []

    def _sha_insumo(self, nome):
        p = self.root / nome
        return _sha(p) if p.is_file() else None

    def _salvar(self):
        tmp = self.estado_p.with_suffix('.tmp')
        tmp.write_text(json.dumps(self.registro, ensure_ascii=False, indent=2), encoding='utf8'); tmp.replace(self.estado_p)

    def etapa(self, nome, fn, *, insumos=(), parametros=None, saidas=(), contrato='v1', externa=False, producao=False, publicacao=False):
        if publicacao and not self.aut['publicacao']:
            raise OperacaoBloqueada('E405-PUBLICACAO-BLOQUEADA')
        if producao and not self.aut['producao']:
            raise OperacaoBloqueada('E405-PRODUCAO-NAO-AUTORIZADA')
        if externa and not self.aut['operacoes_externas']:
            raise OperacaoBloqueada('E405-OPERACAO-EXTERNA-NAO-AUTORIZADA ' + nome)
        chave = {'contrato': contrato, 'insumos': {i: self._sha_insumo(i) for i in insumos},
                 'parametros': hashlib.sha256(json.dumps(parametros, sort_keys=True, default=str).encode()).hexdigest()}
        if any(v is None for v in chave['insumos'].values()):
            raise OperacaoBloqueada('E405-INSUMO-AUSENTE ' + nome)
        old = self.registro['etapas'].get(nome)
        if old and old.get('chave') == chave and all(self._sha_insumo(s) == h for s, h in (old.get('saidas') or {}).items()) and set(saidas() if callable(saidas) else saidas) == set(old.get('saidas') or {}):
            self.execucoes.append((nome, 'REUTILIZADA'))
            return old
        fn()
        saidas_sha = {}
        for s in (saidas() if callable(saidas) else saidas):
            h = self._sha_insumo(s)
            if h is None:
                raise OperacaoBloqueada('E405-SAIDA-AUSENTE ' + nome + ':' + s)
            saidas_sha[s] = h
            if self.persistir:
                self.persistir(self.root / s)
        rec = {'chave': chave, 'saidas': saidas_sha, 'status': 'CONCLUIDA'}
        self.registro['etapas'][nome] = rec
        self._salvar()
        if self.persistir:
            self.persistir(self.estado_p)  # state travels with the objects (P16)
        self.execucoes.append((nome, 'EXECUTADA'))
        return rec
