"""Canonical route E405 (P22, 3ª rodada): ONE implementation of the editorial
logic, executed by the Orquestrador, for both profiles.

    brief -> pesquisa factual -> inventário/acervo/aquisição/revisão/complementos
    (diretor) -> seleção global (planejador) -> roteiro -> narração ->
    planejamento temporal (+ recuperação pós-narração) -> composição existente
    -> fiscalizações existentes -> arquivamento -> entrega autorizada

A profile supplies INTERFACES only (providers, vision, natives, narrator,
storage, delivery); every decision is taken by the same code below. External
operations, production and publication are authorized by the existing
security contracts (operacao_e405.autorizacao_efetiva), never by a caller's
boolean.
"""
from __future__ import annotations

import hashlib
import json
import math
import shutil
import subprocess
import wave
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
FPS = 30


def _w(p, x):
    Path(p).write_text(json.dumps(x, ensure_ascii=False, indent=2, default=str), encoding='utf8')


def _r(p):
    return json.loads(Path(p).read_text(encoding='utf8'))


def _sha(p):
    with open(p, 'rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


# ───────────────────────── profiles (interfaces only) ─────────────────────────
class PerfilOffline:
    """External interfaces unavailable offline: providers/vision/natives from a
    case catalog (interfaces_offline_e405), SYNTHETIC narration (tonal pulses,
    not a voice), no delivery. Never used to inject a media selection."""
    nome = 'offline'
    externo = False

    def __init__(self, caso_path, *, taxa_fala=1.86, renderizar=True):
        self.caso_path, self.taxa, self.renderizar = Path(caso_path), taxa_fala, renderizar

    def interfaces(self, raiz):
        from src.v4 import interfaces_offline_e405 as IO
        caso, itf = IO.carregar_caso(self.caso_path)
        mem = raiz / 'estado-diretor' / 'memoria-observacoes.json'
        itf['memoria'] = _r(mem) if mem.is_file() else {}
        return caso, itf

    def originais_versionados(self):
        c = _r(self.caso_path)
        fs = [it['arquivo'] for p in c['provedores'] for it in p['itens'] if it.get('arquivo')] + [n['arquivo'] for n in c.get('nativos', [])]
        return {_sha(REPO / f): f for f in fs if (REPO / f).is_file() and not f.startswith('stage_documental/')}

    regeneracao_segmentada = True   # synthetic narrator: segments are independent by construction

    def _segmento(self, texto, k0, sr):
        """One chapter of synthetic narration (tonal pulses, NOT a voice): local
        timing, local tone index -> identical bytes for identical text."""
        import numpy as np
        slot = 1 / self.taxa
        ws = texto.split()
        n = int(round(len(ws) * slot * sr))
        sig = np.zeros(n, dtype=np.float32)
        words = []
        for j, w in enumerate(ws):
            a, e = int(round(j * slot * sr)), int(round((j + .82) * slot * sr))
            m = e - a; tt = np.arange(m) / sr
            sig[a:e] += .22 * np.sin(np.pi * np.arange(m) / m) ** 2 * np.sin(2 * np.pi * (150 + 25 * (j % 4)) * tt)
            words.append({'w': w, 's': a / sr, 'e': e / sr, 'hl': any(c.isdigit() for c in w)})
        return sig, words

    def narrar(self, roteiro, raiz):
        """Per-chapter synthesis with a content cache: after a selective text
        adjustment only the modified chapters are synthesized again; unchanged
        chapters reuse their exact samples (Tarefa D, step 7)."""
        import numpy as np
        sr = 48000
        cache = Path(raiz) / 'narracao-segmentos'; cache.mkdir(exist_ok=True)
        partes, words, segs, off = [], [], [], 0
        for k, ch in enumerate(roteiro['capitulos']):
            chave = hashlib.sha256(json.dumps({'texto': ch['fala'], 'taxa': self.taxa, 'sr': sr, 'voz': 'SINTETICA_SEM_VOZ'}, sort_keys=True).encode()).hexdigest()
            arq = cache / (chave + '.npy'); meta = cache / (chave + '.json')
            if arq.is_file() and meta.is_file():
                sig, ws = np.load(arq), _r(meta); reuso = True
            else:
                sig, ws = self._segmento(ch['fala'], 0, sr); reuso = False
                np.save(arq, sig); _w(meta, ws)
            t0 = off / sr
            words += [{**w, 's': round(t0 + w['s'], 3), 'e': round(t0 + w['e'], 3)} for w in ws]
            segs.append({'capitulo': k, 'texto_sha256': hashlib.sha256(ch['fala'].encode()).hexdigest(), 'chave': chave,
                         'amostras_sha256': hashlib.sha256(sig.tobytes()).hexdigest(), 'reutilizado': reuso, 'inicio_s': round(t0, 6)})
            partes.append(sig); off += len(sig)
        total = math.ceil(off / sr * FPS) / FPS
        sig = np.zeros(int(round(total * sr)), dtype=np.float32)
        full = np.concatenate(partes) if partes else sig[:0]
        sig[:len(full)] = full[:len(sig)]
        with wave.open(str(raiz / 'narracao48k.wav'), 'wb') as f:
            f.setnchannels(1); f.setsampwidth(2); f.setframerate(sr); f.writeframes((np.clip(sig, -1, 1) * 32767).astype('<i2').tobytes())
        return {'origem': 'AUDIO_SINTETICO_OFFLINE_SEM_VOZ', 'audio_sha256': _sha(raiz / 'narracao48k.wav'), 'duration_s': total, 'words': words,
                'segmentos': segs, 'regeneracao_segmentada': True, 'publish': False}


# ───────────────────────── stages (shared editorial logic) ─────────────────────────
def etapa_brief(raiz, perfil):
    caso, _ = perfil.interfaces(raiz)
    _w(raiz / 'brief.json', {'publish': False, 'caso': caso['caso'], 'modo': caso['modo'], 'minimo_s': caso['minimo_s'], 'pautas': caso['pautas'],
                             **({'documentos_locais': caso['documentos_locais']} if caso.get('documentos_locais') else {})})


def etapa_pesquisa_factual(raiz, perfil):
    """Tarefa C (4ª rodada): documentary research + documentary and semantic
    verification for every claim; documents acquired once and reused."""
    from src.v4 import verificacao_factual_e405 as VF
    b = _r(raiz / 'brief.json')
    acervo = VF.AcervoDocumental(raiz, obter=getattr(perfil, 'obter_documento', None), locais=b.get('documentos_locais') or {}, repo=REPO)
    out = {p['id']: VF.pesquisar(p['afirmacoes'], acervo) for p in b['pautas']}
    _w(raiz / 'afirmacoes.json', {'publish': False, 'pautas': out, 'documentos': acervo.cont, 'metodo_semantico': VF.METODO_SEMANTICO,
                                  'resumo': {k: {a['id']: a['estado_verificacao'] for a in v} for k, v in out.items()}})


def _pautas_verificadas(raiz, b):
    """Brief pautas with the researched claims (evidence bound to the stage
    documents). The director re-checks the documentary contract and can only
    be downgraded by the semantic/contradiction states."""
    p_af = raiz / 'afirmacoes.json'
    if not p_af.is_file():
        return b['pautas']
    af = _r(p_af)['pautas']
    out = []
    for p in b['pautas']:
        por_id = {a['id']: a for a in af.get(p['id'], [])}
        novas = []
        for a in p['afirmacoes']:
            v = por_id.get(a['id'])
            if v is None:
                novas.append(a); continue
            curada = (v.get('verificacao_documental') or {}).get('documentos') == 'CURADOS'
            novas.append({**a, **{k: v[k] for k in ('estado_verificacao', 'verificacao_semantica', 'verificacao_documental', 'contradicoes', 'validacao_externa') if k in v},
                          'evidencia_documental': a.get('evidencia_documental') if curada else v.get('evidencia_documental', []),
                          '_raiz_evidencia': str(REPO if curada else raiz)})
        out.append({**p, 'afirmacoes': novas})
    return out


def _diretor(raiz, perfil, b):
    from src.v4 import diretor_editorial_e405 as D
    _, itf = perfil.interfaces(raiz)
    rend = raiz / 'estado-diretor' / 'rendimento-fontes.json'
    itf['rendimento'] = D.Rendimento(_r(rend)) if rend.is_file() else None
    cache = raiz / 'estado-diretor' / 'cache-buscas.json'
    itf['cache_busca'] = _r(cache) if cache.is_file() else None
    return D, itf


def _salvar_estado_diretor(raiz, d):
    """Director memory shared by every stage (observations, yield, query cache).
    It is STATE, not a stage output: stages never invalidate each other through it."""
    from src.v4 import diretor_editorial_e405 as D
    e = raiz / 'estado-diretor'; e.mkdir(exist_ok=True)
    mem = e / 'memoria-observacoes.json'
    _w(mem, {**(_r(mem) if mem.is_file() else {}), **d.memoria})
    _w(e / 'rendimento-fontes.json', d.rend.resumo())
    _w(e / 'cache-buscas.json', D.serializar_cache(d.cache_busca))


def _meta(raiz):
    m = _r(raiz / 'necessidades-diretor.json')
    amp = raiz / 'estado-diretor' / 'necessidades-ampliadas.json'
    return {**m, **(_r(amp) if amp.is_file() else {})}


def etapa_direcao(raiz, perfil):
    """Inventory, acervo, gap-driven acquisition, review and native complements (director)."""
    b = _r(raiz / 'brief.json')
    D, itf = _diretor(raiz, perfil, b)
    r, d = D.dirigir(raiz, _pautas_verificadas(raiz, b), modo=b['modo'], minimo_s=b['minimo_s'], **itf)
    _salvar_estado_diretor(raiz, d)
    _w(raiz / 'inventario-visual.json', r['inventario'])
    _w(raiz / 'revisao.json', r['revisao'])
    _w(raiz / 'case.json', r['case'])
    _w(raiz / 'direcao.json', {k: v for k, v in r.items() if k not in ('revisao', 'case', 'inventario')})
    _w(raiz / 'necessidades-diretor.json', {n['id']: {k: v for k, v in n.items() if not k.startswith('_')} for p in b['pautas'] for n in p['necessidades']})
    if not r['viavel']:
        raise RuntimeError('E405-ROTA-PAUTA-INVIAVEL ' + json.dumps(r['lacunas_essenciais'], ensure_ascii=False)[:300])


def _reorganizar(case, chosen, essenciais):
    """Drop uncovered optional needs; drop claims left without any visual if the
    claim is not essential (authorized reorganization). Subject preserved."""
    removidas = []
    for ch in case['chapters']:
        claims = []
        for c in ch['claims']:
            c['needs'] = [i for i in c['needs'] if i in chosen]
            if c['needs']:
                claims.append(c)
            elif c['unit'] in essenciais:
                raise RuntimeError('E405-ROTA-AFIRMACAO-ESSENCIAL-SEM-VISUAL ' + c['unit'])
            else:
                removidas.append(c['unit'])
        ch['claims'] = claims
        ch['needs'] = [i for c in claims for i in c['needs']]
        ch['speech'] = ' '.join(c['text'] for c in claims)
    case['chapters'] = [ch for ch in case['chapters'] if ch['claims']]
    return case, removidas


def selecionar(raiz, perfil, rev, case, *, orcamento_capitulos=None, max_rodadas=3):
    """Global selection with the director in the loop: needs the planner could
    not cover (conflict / repetition / revalidation / time) trigger acquisition or
    production of ONLY the missing alternatives, then a new global plan."""
    from src.v4.formatos import ponte_cobertura_filme as P
    b = _r(raiz / 'brief.json')
    D, itf = _diretor(raiz, perfil, b)
    d = D.Diretor(raiz, minimo_s=b['minimo_s'], **itf)
    needs_meta = _meta(raiz)
    rodadas = []
    for k in range(max_rodadas):
        chosen, gate = P.preparar_cobertura(rev, case, minimo_s=0, orcamento_capitulos=orcamento_capitulos)
        faltas = [x for x in gate['lacunas'] if x.get('id') in needs_meta] + [x for x in gate.get('lacunas_opcionais', []) if x.get('id') in needs_meta]
        rodadas.append({'rodada': k, 'cobertas': sorted(chosen), 'lacunas': gate['lacunas'], 'opcionais': gate.get('lacunas_opcionais'),
                        'planejamento': {kk: gate['planejamento_global'].get(kk) for kk in ('pontuacao', 'iteracoes', 'opcoes_removidas', 'diagnostico')}})
        centrais = [x for x in gate['lacunas'] if x.get('id') in needs_meta]
        if not centrais:
            break
        novos = 0
        usados = {D.Diretor.chave_uso(c['candidate']) for c in chosen.values() if c.get('candidate')}
        for x in centrais:
            n = {**needs_meta[x['id']], 'fatos': [needs_meta[x['id']]['afirmacao']]}
            row = next(r for r in rev['cobertura'] if r['necessidade_id'] == x['id'])
            n['_evidencias'] = [{'cap': 0, 'candidato': c} for c in row['rodadas'][0]['pesquisa']['candidatos']]
            excl = usados | {D.Diretor.chave_uso(c) for c in row['rodadas'][0]['pesquisa']['candidatos']}
            ext = d.alternativas(n, excl)
            ja = {(c['aquisicao']['sha256'], json.dumps(c.get('selecao_janela'), sort_keys=True)) for c in row['rodadas'][0]['pesquisa']['candidatos']}
            for e in ext:
                k2 = (e['candidato']['aquisicao']['sha256'], json.dumps(e['candidato'].get('selecao_janela'), sort_keys=True))
                if k2 not in ja:
                    row['rodadas'][0]['pesquisa']['candidatos'].append(e['candidato']); ja.add(k2); novos += 1
        if not novos:
            break
    _salvar_estado_diretor(raiz, d)
    essenciais = {a['id'] for p in b['pautas'] for a in p['afirmacoes'] if a.get('essencial')}
    case, removidas = _reorganizar(case, chosen, essenciais)
    return chosen, gate, case, rodadas, removidas, d, rev


def _filtrar(rev, case):
    ids = {i for ch in case['chapters'] for i in ch['needs']}
    return {**rev, 'triagem': [n for n in rev['triagem'] if n['id'] in ids], 'cobertura': [r for r in rev['cobertura'] if r['necessidade_id'] in ids]}


def etapa_selecao(raiz, perfil):
    chosen, gate, case, rodadas, removidas, d, rev = selecionar(raiz, perfil, _r(raiz / 'revisao.json'), _r(raiz / 'case.json'))
    _w(raiz / 'case-final.json', case)
    _w(raiz / 'revisao-final.json', _filtrar(rev, case))
    _w(raiz / 'cobertura.json', {'publish': False, 'escolhidos': {i: {'kind': c['kind'], 'cap': c['cap'], 'sha256': (c.get('candidate') or {}).get('aquisicao', {}).get('sha256'),
                                                                     'fonte': (c.get('candidate') or {}).get('fonte'), 'source_id': (c.get('candidate') or {}).get('source_id')}
                                                                 for i, c in chosen.items()},
                                 'capacidade_s': gate['capacidade_s'], 'lacunas': gate['lacunas'], 'rodadas': rodadas, 'afirmacoes_reorganizadas': removidas,
                                 'chamadas_diretor_alternativas': d.cont,
                                 'lacunas_resolvidas_por_reorganizacao': [x for x in gate['lacunas'] if x.get('id') not in {i for ch in case['chapters'] for i in ch['needs']}],
                                 'pronto': not _restantes(gate, case)})
    if _restantes(gate, case):
        raise RuntimeError('E405-ROTA-SELECAO ' + json.dumps(_restantes(gate, case), ensure_ascii=False)[:300])


def _restantes(gate, case):
    """Gaps that still matter after the authorized reorganization (needs that remain in the film)."""
    ids = {i for ch in case['chapters'] for i in ch['needs']}
    return [x for x in gate['lacunas'] if x.get('id') in ids or x.get('id') == 'filme']


def etapa_roteiro(raiz, perfil):
    case = _aplicar_ajustes(_r(raiz / 'case-final.json'), _ajustes(raiz))
    _w(raiz / 'roteiro.json', {'publish': False, 'tema': case['tema'], 'capitulos': [{'titulo': ch['title'], 'fala': ch['speech'], 'afirmacoes': [c['unit'] for c in ch['claims']]} for ch in case['chapters']]})


def etapa_narracao(raiz, perfil):
    _w(raiz / 'narracao.json', perfil.narrar(_r(raiz / 'roteiro.json'), raiz))


def _fronteiras(case, nar):
    words, ends, i = nar['words'], [], 0
    for ch in case['chapters']:
        i += len(ch['speech'].split())
        ends.append(round(words[i - 1]['e'] * FPS) if i < len(words) else math.ceil(nar['duration_s'] * FPS))
    ends[-1] = round(nar['duration_s'] * FPS)
    return ends


def _duracoes(case, nar):
    words, i, seq, starts = nar['words'], 0, [(ch, c) for ch in case['chapters'] for c in ch['claims']], []
    for ch, c in seq:
        starts.append(float(words[i]['s']) if i < len(words) else nar['duration_s']); i += len(c['text'].split())
    starts.append(nar['duration_s'])
    return {c['unit']: starts[k + 1] - starts[k] for k, (ch, c) in enumerate(seq)}


def _cortes_admissiveis(case, chosen, nar):
    """B4 step 1: a claim whose chosen shots have a MINIMUM longer than its
    measured speech drops its last extra shots (the claim stays covered by at
    least one reviewed shot). Never trims a shot below its reviewed minimum."""
    dur, cortes = _duracoes(case, nar), []
    for ch in case['chapters']:
        for c in ch['claims']:
            while len(c['needs']) > 1 and sum(chosen[n]['min'] for n in c['needs'] if n in chosen) > dur[c['unit']] + 0.5:
                cortes.append({'afirmacao': c['unit'], 'necessidade_cortada': c['needs'].pop()})
        ch['needs'] = [i for c in ch['claims'] for i in c['needs']]
    return cortes


def _deficits(case, chosen, nar):
    """Measured spoken duration of each claim vs. the visual capacity of its chosen needs."""
    words, i, out = nar['words'], 0, {}
    seq = [(ch, c) for ch in case['chapters'] for c in ch['claims']]
    starts = []
    for ch, c in seq:
        starts.append(float(words[i]['s']) if i < len(words) else nar['duration_s']); i += len(c['text'].split())
    starts.append(nar['duration_s'])
    for k, (ch, c) in enumerate(seq):
        cap = sum(chosen[n]['cap'] for n in c['needs'] if n in chosen)
        falta = (starts[k + 1] - starts[k]) - cap
        if falta > 1 / FPS:
            out[c['unit']] = round(falta, 3)
    return out


def _ampliar(raiz, perfil, case, rev, chosen, deficit, tentados):
    """New needs (same claim, same nature) answered by the director, excluding
    every original already in use. Returns the ids of the needs added."""
    b = _r(raiz / 'brief.json')
    D, itf = _diretor(raiz, perfil, b)
    d = D.Diretor(raiz, minimo_s=b['minimo_s'], **itf)
    meta = _meta(raiz)
    usados = {D.Diretor.chave_uso(c['candidate']) for c in chosen.values() if c.get('candidate')}
    novos = []
    for ch in case['chapters']:
        for cl in ch['claims']:
            restante = deficit.get(cl['unit'], 0)
            if restante <= 0:
                continue
            base = meta[cl['needs'][0].split('+')[0]]
            nid = f"{base['id']}+{sum(1 for i in cl['needs'] if i.startswith(base['id']))}"
            n = {**base, 'id': nid, 'fatos': [cl['unit']], '_evidencias': [], 'opcional': False}
            ev = [e for e in d.alternativas(n, usados) if (cl['unit'], D.Diretor.chave_uso(e['candidato'])) not in tentados]
            if not ev:
                continue
            tentados.update((cl['unit'], D.Diretor.chave_uso(e['candidato'])) for e in ev)
            cands = [e['candidato'] for e in ev]
            for c in cands:
                c['decisao']['necessidade_id'] = nid
                w = c.get('selecao_janela'); jan = (w['source_in_seconds'], round(w['source_in_seconds'] + w['duracao_s'], 3)) if w else None
                c['decisao']['revisao_id'] = 'rev-' + hashlib.sha256(f"{nid}|{c['aquisicao']['sha256']}|{jan}".encode()).hexdigest()[:16]
            usados |= {D.Diretor.chave_uso(c) for c in cands}
            tri0 = next(t for t in rev['triagem'] if t['id'] == cl['needs'][0])
            rev['triagem'].append({**tri0, 'id': nid})
            rev['cobertura'].append({'necessidade_id': nid, 'estado': 'CANDIDATO_PRIVADO_REVISADO', 'selecionado': [cands[0]['fonte'], cands[0]['source_id']],
                                     'rodadas': [{'pesquisa': {'candidatos': cands}}]})
            cl['needs'].append(nid); ch['needs'] = [i for c2 in ch['claims'] for i in c2['needs']]
            meta[nid] = {k: v for k, v in n.items() if not k.startswith('_')}
            novos.append({'id': nid, 'candidatos': [[c['source_id'], (c.get('selecao_janela') or {}).get('source_in_seconds')] for c in cands]}); restante -= sum(e['cap'] for e in ev[:1])
    _w(raiz / 'estado-diretor' / 'necessidades-ampliadas.json', {k: v for k, v in meta.items() if '+' in k})
    _salvar_estado_diretor(raiz, d)
    return novos


class RecuperacaoNarrativa(RuntimeError):
    """Tarefa D step 6: a verified, meaning-preserving text adjustment was
    planned; the route re-runs ONLY the stages that depend on the script
    (roteiro -> narração of the modified segments -> planejamento -> ...)."""


# Tarefa D step 7 — limitation of the REAL voice, stated, never simulated.
LIMITACAO_REGENERACAO_GEMINI = (
    'src/voz.py gera a narração Gemini (voz configurada) numa ÚNICA chamada para o roteiro inteiro e aplica atempo ao todo; '
    'regenerar só um capítulo produziria outra tomada (prosódia, energia, ritmo e ruído de fundo próprios) sem verificação de '
    'continuidade nas emendas. Por isso a rota real NÃO emenda tomadas: com texto ajustado, regenera a narração completa com a '
    'mesma voz Gemini e revalida duração, legendas e sincronia; as etapas anteriores (aquisição, revisão, seleção) são preservadas. '
    'A regeneração segmentada está implementada e validada apenas no narrador offline (áudio sintético sem voz).')

_NEG = {'nao', 'nunca', 'nem', 'sem', 'jamais', 'nenhum', 'nenhuma', 'not', 'never', 'without'}
_QUALIFICADORES = set('algum alguma alguns algumas certos certas todo toda todos todas cada sempre apenas somente so exclusivamente pode podem poderia poderiam possivel provavelmente talvez geralmente normalmente raramente frequentemente quase cerca aproximadamente ate minimo maximo menos mais exceto salvo quando enquanto se caso porque portanto antes depois durante entre desde sob segundo'.split())


def _tokens_pt(t):
    import unicodedata
    t = unicodedata.normalize('NFKD', t or '')
    t = ''.join(c for c in t if not unicodedata.combining(c)).casefold()
    return [w for w in __import__('re').findall(r'[\w%]+', t)]


def variante_fiel(original, variante):
    """Deletion-only, meaning-preserving adjustment: every word of the variant
    exists in the original (no new information), all numbers and proper
    names are kept, negations are kept, and it is actually shorter."""
    import re
    to, tv = _tokens_pt(original), _tokens_pt(variante)
    motivos = []
    if not tv or len(tv) >= len(to):
        motivos.append('NAO_E_MAIS_CURTA')
    # Preserve word order; deleting/reordering a subject and object can invert the claim.
    it = iter(to)
    if not all(any(w == x for x in it) for w in tv):
        motivos.append('ORDEM_OU_MULTIPLICIDADE_ALTERADA')
    from collections import Counter
    if Counter(w for w in to if w in _QUALIFICADORES) != Counter(w for w in tv if w in _QUALIFICADORES):
        motivos.append('QUALIFICADOR_OU_CONDICAO_ALTERADO')
    if set(tv) - set(to):
        motivos.append('INFORMACAO_NOVA:' + ','.join(sorted(set(tv) - set(to)))[:80])
    num = lambda t: sorted(re.findall(r'\d+(?:[.,]\d+)?', t))
    if num(original) != num(variante):
        motivos.append('NUMEROS_ALTERADOS')
    nomes = lambda t: {w for i, w in enumerate(re.findall(r'\b\w+\b', t)) if i and w[:1].isupper()}
    if not nomes(original) <= nomes(variante) | {variante.split()[0].strip(',.') if variante.split() else ''}:
        motivos.append('NOME_PROPRIO_REMOVIDO')
    if Counter(w for w in to if w in _NEG) != Counter(w for w in tv if w in _NEG):
        motivos.append('NEGACAO_ALTERADA')
    return not motivos, motivos


def _aplicar_ajustes(case, ajustes):
    for ch in case['chapters']:
        for c in ch['claims']:
            if c['unit'] in ajustes:
                c['text'] = ajustes[c['unit']]['texto_ajustado']
        ch['speech'] = ' '.join(c['text'] for c in ch['claims'])
    return case


def _ajustes(raiz):
    p = raiz / 'roteiro-ajustes.json'
    return _r(p)['ajustes'] if p.is_file() else {}


def _planejar_ajuste_textual(raiz, case, chosen, nar):
    """Step 6: for claims whose MEASURED speech still exceeds their reviewed
    visual capacity after steps 1–5, use a brief-authored variant that is
    deletion-only (variante_fiel) and still passes the factual contract. Never
    below the minimum film duration; never twice for the same claim."""
    from src.v4 import contratos_editoriais_e405 as CE
    b = _r(raiz / 'brief.json')
    afs = {a['id']: a for p in b['pautas'] for a in p['afirmacoes']}
    pesquisa = _r(raiz / 'afirmacoes.json')['pautas'] if (raiz / 'afirmacoes.json').is_file() else {}
    estado = {a['id']: a.get('estado_verificacao') for v in pesquisa.values() for a in v}
    ja = _ajustes(raiz)
    dur = _duracoes(case, nar)
    total, novos, recusas = nar['duration_s'], {}, []
    for ch in case['chapters']:
        for c in ch['claims']:
            cap = sum(chosen[n]['cap'] for n in c['needs'] if n in chosen)
            mn = sum(chosen[n]['min'] for n in c['needs'] if n in chosen)
            fala = dur[c['unit']]
            if fala <= cap + 0.5 or c['unit'] in ja:
                continue
            spw = fala / max(1, len(c['text'].split()))
            opcoes = []
            for v in afs.get(c['unit'], {}).get('variantes') or []:
                ok, mot = variante_fiel(c['text'], v)
                est = len(v.split()) * spw
                if not ok:
                    recusas.append({'afirmacao': c['unit'], 'variante': v, 'motivos': mot}); continue
                if estado.get(c['unit']) not in (None, CE.VERIFICADA):
                    recusas.append({'afirmacao': c['unit'], 'variante': v, 'motivos': ['AFIRMACAO_NAO_VERIFICADA']}); continue
                if not (mn - 0.5 <= est <= cap + 0.5):
                    recusas.append({'afirmacao': c['unit'], 'variante': v, 'motivos': ['NAO_CABE', round(est, 3), round(cap, 3)]}); continue
                opcoes.append((est, v))
            if not opcoes:
                continue
            est, v = max(opcoes)
            if total - (fala - est) < b['minimo_s']:
                recusas.append({'afirmacao': c['unit'], 'variante': v, 'motivos': ['FILME_ABAIXO_DO_MINIMO']}); continue
            total -= fala - est
            novos[c['unit']] = {'texto_original': c['text'], 'texto_ajustado': v, 'fala_medida_s': round(fala, 3), 'capacidade_visual_s': round(cap, 3),
                                'fala_estimada_s': round(est, 3), 'verificacao_factual': estado.get(c['unit']) or 'CONTRATO_DOCUMENTAL',
                                'motivo': 'FALA_EXCEDE_CAPACIDADE_VISUAL_APOS_RECUPERACAO_VISUAL'}
    return novos, recusas, round(total, 3)


def etapa_planejamento_temporal(raiz, perfil):
    """B4: measured speech vs visual capacity. On mismatch: admissible cuts,
    reviewed alternatives, global replan with the measured chapter budgets,
    missing resources via the director. Never stretch, freeze or repeat."""
    from src.v4.formatos import ponte_cobertura_filme as P, filme_editorial as F, replanejamento_temporal_e405 as RT
    case = _aplicar_ajustes(_r(raiz / 'case-final.json'), _ajustes(raiz)); nar = _r(raiz / 'narracao.json')
    rev = _r(raiz / 'revisao-final.json')
    chosen, gate = P.preparar_cobertura(rev, case, minimo_s=0)
    ends = _fronteiras(case, nar)
    adjusted, temporal = RT.fronteiras_capitulos(case, chosen, ends)
    recuperacao = []
    if adjusted is None:
        # global replan with the measured budget of every chapter (seconds of speech)
        starts = [0] + ends[:-1]
        orc = {k: (e - s) / FPS for k, (s, e) in enumerate(zip(starts, ends))}
        chosen2, gate2, case2, rodadas, removidas, _, rev2 = selecionar(raiz, perfil, json.loads(json.dumps(rev)), json.loads(json.dumps(case)), orcamento_capitulos=orc)
        recuperacao.append({'acao': 'REPLANEJAMENTO_GLOBAL_COM_ORCAMENTO_MEDIDO', 'orcamento_s': orc, 'rodadas': rodadas})
        if not gate2['lacunas'] and [c['needs'] for c in case2['chapters']] == [c['needs'] for c in case['chapters']]:
            adjusted, temporal = RT.fronteiras_capitulos(case2, chosen2, ends)
            chosen, rev = chosen2, _filtrar(rev2, case2)
    k, tentados = 0, set()  # (claim, original/window) already offered: never re-proposed in a loop
    sync = None
    if adjusted is not None:
        subs, sync = RT.subdivisoes_por_afirmacao(case, chosen, ends, nar['words'], imagem_ends=adjusted)
    while (adjusted is None or sync['status'] != 'SINCRONIZADO') and k < 4:
        cortes = _cortes_admissiveis(case, chosen, nar)
        if cortes:
            recuperacao.append({'acao': 'CORTES_SEMANTICAMENTE_ADMISSIVEIS', 'cortes': cortes})
            rev = _filtrar(rev, case)
            adjusted, temporal = RT.fronteiras_capitulos(case, chosen, ends)
            if adjusted is not None:
                subs, sync = RT.subdivisoes_por_afirmacao(case, chosen, ends, nar['words'], imagem_ends=adjusted)
                if sync['status'] == 'SINCRONIZADO':
                    break
        # capacity deficit: acquire/produce ONLY the missing evidence for the
        # claims whose measured speech exceeds their visual capacity.
        k += 1
        falta = _deficits(case, chosen, nar)
        if not falta:
            break
        novos = _ampliar(raiz, perfil, case, rev, chosen, falta, tentados)
        recuperacao.append({'acao': 'AMPLIAR_EVIDENCIA_DAS_AFIRMACOES', 'deficit_s': falta, 'novas_necessidades': novos})
        if not novos:
            break
        chosen, gate = P.preparar_cobertura(rev, case, minimo_s=0)
        case, removidas = _reorganizar(case, chosen, {a['id'] for p in _r(raiz / 'brief.json')['pautas'] for a in p['afirmacoes'] if a.get('essencial')})
        rev = _filtrar(rev, case)
        adjusted, temporal = RT.fronteiras_capitulos(case, chosen, ends)
        if adjusted is not None:
            subs, sync = RT.subdivisoes_por_afirmacao(case, chosen, ends, nar['words'], imagem_ends=adjusted)
    temporal['recuperacao'] = recuperacao
    _w(raiz / 'replanejamento-temporal.json', temporal)
    if adjusted is None or (sync or {}).get('status') != 'SINCRONIZADO':
        novos, recusas, total = _planejar_ajuste_textual(raiz, case, chosen, nar)
        recuperacao.append({'acao': 'AJUSTE_TEXTUAL_SELETIVO_VERIFICADO', 'ajustes': novos, 'recusas': recusas, 'duracao_estimada_s': total})
        _w(raiz / 'replanejamento-temporal.json', temporal)
        if novos:
            todos = {**_ajustes(raiz), **novos}
            _w(raiz / 'roteiro-ajustes.json', {'publish': False, 'ajustes': todos, 'limitacao_voz_real': LIMITACAO_REGENERACAO_GEMINI})
            raise RecuperacaoNarrativa('E405-ROTA-AJUSTE-TEXTUAL ' + json.dumps(sorted(novos), ensure_ascii=False))
    if adjusted is None:
        raise RuntimeError('E405-ROTA-TEMPO ' + json.dumps({'capitulos': temporal.get('capitulos'), 'deficit_por_afirmacao_s': _deficits(case, chosen, nar)}, ensure_ascii=False)[:600])
    subs, sync = RT.subdivisoes_por_afirmacao(case, chosen, ends, nar['words'], imagem_ends=adjusted)
    _w(raiz / 'sincronia-afirmacoes.json', sync)
    _w(raiz / 'revisao-plano.json', rev); _w(raiz / 'case-plano.json', case)
    if sync['status'] != 'SINCRONIZADO':
        dur = _duracoes(case, nar)
        diag = {c['unit']: {'fala_s': round(dur[c['unit']], 3), 'min_s': round(sum(chosen[n]['min'] for n in c['needs'] if n in chosen), 3),
                            'cap_s': round(sum(chosen[n]['cap'] for n in c['needs'] if n in chosen), 3)} for ch in case['chapters'] for c in ch['claims']}
        _w(raiz / 'diagnostico-temporal.json', {'publish': False, 'por_afirmacao': diag, 'sincronia': sync, 'recuperacao': recuperacao})
        raise RuntimeError('E405-ROTA-SINCRONIA ' + json.dumps({k: v for k, v in diag.items() if not v['min_s'] - 0.5 <= v['fala_s'] <= v['cap_s'] + 0.5}, ensure_ascii=False))
    plan = P.plano(case, chosen, adjusted, subdivisoes=subs)
    # Same bytes (SHA-verified) as a versioned original: the composition reads the
    # versioned file, which the private-proof preflight explicitly allows.
    orig = perfil.originais_versionados() if hasattr(perfil, 'originais_versionados') else {}
    for m in plan['media'].values():
        o = orig.get(m.get('expected_sha256'))
        if o and _sha(REPO / o) == m['expected_sha256']:
            m['local_source'] = o
    check = F.avaliar(plan)
    _w(raiz / 'preflight.json', check)
    if not check['pronto']:
        raise RuntimeError('E405-ROTA-PREFLIGHT ' + json.dumps(check['bloqueios'], ensure_ascii=False)[:300])
    _w(raiz / 'plano.json', plan)


def etapa_composicao(raiz, perfil):
    """Existing composition (FilmeEditorial + Taiwan identity) and Remotion render."""
    import os
    from src.v4.formatos import filme_editorial as F, diretor_visual_e202 as DV, legenda_sync as LS
    public = REPO / 'motor4/remotion/public'
    plan = _r(raiz / 'plano.json')
    result = F.preparar(plan, raiz / 'documental', public)
    props = _r(result['props']); props['private_review_only'] = True; props['documentary_text_probe'] = True
    shutil.copyfile(raiz / 'documental/identidade-documental.json', raiz / 'identidade-documental.json')
    nar = _r(raiz / 'narracao.json'); words = nar['words']; groups = []
    for g in LS.grupos(words, maximo=3):
        ws = words[g['i0']:g['i0'] + g['n']]; a = max(0, g['ini']); b = min(nar['duration_s'], g['fim'])
        if groups:
            a = max(a, groups[-1]['end'])
        if b > a:
            groups.append({'start': a, 'end': b, 'words': [{'w': w['w'], 'hl': w['hl']} for w in ws]})
    asset = 'e202/' + nar['audio_sha256'] + '.wav'
    (public / 'e202').mkdir(exist_ok=True); shutil.copyfile(raiz / 'narracao48k.wav', public / asset)
    props = DV.anexar_audio_documental(props, asset, groups, public, 'FRASES_MEDIDAS_LAB')
    _w(raiz / 'props.json', props)
    (raiz / 'filme.mp4').unlink(missing_ok=True)
    env = {**os.environ}
    env.setdefault('REMOTION_CHROME', next((c for c in ('/usr/bin/google-chrome', '/usr/bin/chromium') if Path(c).exists()), ''))
    subprocess.run(['node', 'scripts/qa_clean_compositor_e4022.mjs', str(raiz.resolve()), 'filme.mp4', '0.5'], cwd=REPO / 'motor4', check=True, timeout=3000, env=env)


def etapa_fiscalizacao(raiz, perfil):
    import sys
    from src.v4.formatos.aderencia_motor_e405 import fiscalizar_cenas
    props = _r(raiz / 'props.json')
    q = json.loads(subprocess.check_output(['ffprobe', '-v', 'error', '-show_streams', '-show_format', '-of', 'json', str(raiz / 'filme.mp4')]))
    v = next(s for s in q['streams'] if s['codec_type'] == 'video')
    qa = {'duration': props['duracao'], 'shots': len(props['shots']), 'video_sha256': _sha(raiz / 'filme.mp4'), 'props_sha256': _sha(raiz / 'props.json'),
          'width': v['width'], 'height': v['height'], 'probe_duration': float(q['format']['duration']),
          'has_audio': any(s['codec_type'] == 'audio' for s in q['streams']), 'publish': False, 'visual_approval': 'PENDING', 'voice_approval': 'PENDING'}
    probes = [_r(raiz / n) if (raiz / n).is_file() else [] for n in ('text-probe.json', 'detail-probe.json', 'chart-probe.json', 'chart-context-probe.json')]
    ader = fiscalizar_cenas(props, _r(raiz / 'identidade-documental.json'), *probes)
    _w(raiz / 'aderencia-cenas.json', ader)
    qa.update(adherence_status=ader['status'], adherence_sha256=_sha(raiz / 'aderencia-cenas.json'))
    _w(raiz / 'qa.json', qa)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(raiz / 'filme.mp4'), '-vf', 'fps=1/3,scale=216:384,tile=7x3', '-frames:v', '1', str(raiz / 'contato.jpg')], check=True)
    subprocess.run([sys.executable, '-m', 'scripts.qa_deterministico_e405', str(raiz)], cwd=REPO, capture_output=True, text=True)
    if not (raiz / 'qa-deterministico.json').is_file():
        raise RuntimeError('E405-ROTA-FISCAL-SEM-RELATORIO')


def etapa_arquivamento(raiz, perfil, persist):
    """Manifest of the run: every artifact SHA; objects persisted by content."""
    arquivos = sorted(p for p in raiz.rglob('*') if p.is_file() and not p.name.endswith(('.tmp', '.restaurando')) and p.name != 'arquivamento.json')
    man = {'publish': False, 'arquivos': {p.relative_to(raiz).as_posix(): _sha(p) for p in arquivos}}
    if persist is not None:
        for p in arquivos:
            persist.put(p, dependencias=False)
        man['objetos_persistidos'] = len(persist.mapa)
    _w(raiz / 'arquivamento.json', man)


# ───────────────────────── execution through the Orquestrador ─────────────────────────
ORDEM = ('brief', 'pesquisa_factual', 'direcao', 'selecao_global', 'roteiro', 'narracao', 'planejamento_temporal', 'composicao', 'fiscalizacao', 'arquivamento', 'entrega')


def executar(raiz, perfil, *, cofre=None, ate=None, env=None, transporte=None):
    """Run (or resume) the canonical route. Returns the Orquestrador."""
    from src.v4.operacao_e405 import Orquestrador
    from src.v4.checkpoint_incremental_e405 import ObjetosPersistentes, TransporteLocal
    raiz = Path(raiz)
    persist = None
    if cofre or transporte:
        persist = ObjetosPersistentes(transporte or TransporteLocal(cofre), raiz=raiz)
        if not (raiz / 'orquestracao.json').exists():
            persist.restaurar(raiz)  # total loss -> rebuild every byte from persisted objects
    o = Orquestrador(raiz, persistir=persist.put if persist else None, env=env)
    caso_sha = _sha(perfil.caso_path) if getattr(perfil, 'caso_path', None) else None
    def _plano():
        aj = ('roteiro-ajustes.json',) if (raiz / 'roteiro-ajustes.json').is_file() else ()
        plano = [
            ('brief', lambda: etapa_brief(raiz, perfil), dict(parametros={'perfil': perfil.nome, 'caso': caso_sha}, saidas=('brief.json',))),
            ('pesquisa_factual', lambda: etapa_pesquisa_factual(raiz, perfil), dict(insumos=('brief.json',), saidas=('afirmacoes.json',), contrato='verificacao_factual_e405.v1')),
            ('direcao', lambda: etapa_direcao(raiz, perfil), dict(insumos=('brief.json', 'afirmacoes.json'), externa=perfil.externo,
                                                             saidas=('revisao.json', 'case.json', 'inventario-visual.json', 'direcao.json', 'necessidades-diretor.json'))),
            ('selecao_global', lambda: etapa_selecao(raiz, perfil), dict(insumos=('revisao.json', 'case.json'), saidas=('case-final.json', 'cobertura.json', 'revisao-final.json'), contrato='planejador_global_e405.v2')),
            ('roteiro', lambda: etapa_roteiro(raiz, perfil), dict(insumos=('case-final.json',) + aj, saidas=('roteiro.json',))),
            ('narracao', lambda: etapa_narracao(raiz, perfil), dict(insumos=('roteiro.json',), externa=perfil.externo, saidas=('narracao48k.wav', 'narracao.json'))),
            ('planejamento_temporal', lambda: etapa_planejamento_temporal(raiz, perfil), dict(insumos=('case-final.json', 'narracao.json', 'revisao-final.json') + aj,
                                                                                             saidas=('plano.json', 'replanejamento-temporal.json', 'sincronia-afirmacoes.json', 'preflight.json', 'case-plano.json', 'revisao-plano.json'))),
        ]
        if getattr(perfil, 'renderizar', True):
            plano += [
                ('composicao', lambda: etapa_composicao(raiz, perfil), dict(insumos=('plano.json', 'narracao48k.wav'), saidas=('props.json', 'filme.mp4', 'identidade-documental.json'), contrato='filme_editorial')),
                ('fiscalizacao', lambda: etapa_fiscalizacao(raiz, perfil), dict(insumos=('filme.mp4', 'props.json'), saidas=('qa.json', 'qa-deterministico.json', 'aderencia-cenas.json', 'contato.jpg'))),
            ]
        return plano
    # Tarefa D: a verified text adjustment re-runs only what depends on the script;
    # every other stage is REUTILIZADA by the Orquestrador (same inputs, same outputs).
    for passada in range(3):
        try:
            plano = _plano()
            for nome, fn, kw in plano:
                o.etapa(nome, fn, **kw)
                if persist is not None and (raiz / 'estado-diretor').is_dir():
                    for f in sorted((raiz / 'estado-diretor').glob('*.json')):
                        persist.put(f, dependencias=False)
                if ate == nome:
                    return o
            break
        except RecuperacaoNarrativa as e:
            hist = _r(raiz / 'recuperacao-narrativa.json') if (raiz / 'recuperacao-narrativa.json').is_file() else {'publish': False, 'passadas': []}
            antes = _r(raiz / 'replanejamento-temporal.json') if (raiz / 'replanejamento-temporal.json').is_file() else {}
            hist['passadas'].append({'passada': passada, 'motivo': str(e), 'ajustes': _ajustes(raiz), 'execucoes_ate_aqui': list(o.execucoes),
                                     'recuperacao_visual_antes_do_ajuste': antes.get('recuperacao', [])})
            _w(raiz / 'recuperacao-narrativa.json', hist)
            if persist is not None:
                persist.put(raiz / 'roteiro-ajustes.json', dependencias=False)
                persist.put(raiz / 'recuperacao-narrativa.json', dependencias=False)
            if passada == 2:
                raise
    plano = _plano()
    o.etapa('arquivamento', lambda: etapa_arquivamento(raiz, perfil, persist), insumos=tuple(s for _, _, kw in plano for s in kw.get('saidas', ())), saidas=('arquivamento.json',))
    return o


# ───────────────────────── real profile (workflow E254) ─────────────────────────
NATUREZA_E247 = {'territorio': 'localizacao', 'lacuna_explicativa': 'mecanismo'}


def ingerir_revisao_real(raiz, *, obter_documento=None):
    """Real acquisition/review interface output (E247 executor) -> director
    inventory and native-complement decision, with the SAME rules (hierarchy by
    nature, potential never credited, specific actions never complemented)."""
    from src.v4 import diretor_editorial_e405 as D
    from src.v4.operacao_e405 import inventario
    rev = _r(raiz / 'revisao.json')
    inv = inventario(raiz)
    decisao = []
    rows = {r['necessidade_id']: r for r in rev.get('cobertura') or []}
    for n in rev.get('triagem') or []:
        nat = D.natureza_documental(n)
        estado = (rows.get(n['id']) or {}).get('estado')
        pol = D.POLITICA[nat]
        if (rows.get(n['id']) or {}).get('bloqueio_factual'):
            acao = 'LACUNA_SEM_SUPORTE_FACTUAL'
        elif estado in ('CANDIDATO_PRIVADO_REVISADO',):
            acao = 'USAR_EVIDENCIA_REVISADA'
        elif estado == 'DELEGAR_ATLAS' or (pol['complementos'] and not pol['real_obrigatorio']):
            acao = 'PRODUZIR_COMPLEMENTO_NATIVO'
        else:
            acao = 'LACUNA_SEM_COMPLEMENTO_ADMISSIVEL'
        decisao.append({'id': n['id'], 'natureza': nat, 'estado_revisao': estado, 'proxima_acao': acao})
    case = rev.get('case') or {}
    if not (raiz / 'verificacao-factual-brief.json').is_file():
        verificar_brief_real(raiz,case,obter_documento=obter_documento,fatos_fallback=rev.get('fatos') or [])
    else:
        _w(raiz / 'verificacao-factual.json',_r(raiz / 'verificacao-factual-brief.json'))
    _w(raiz / 'inventario-visual.json', inv)
    _w(raiz / 'decisao-diretor.json', {'publish': False, 'necessidades': decisao,
                                        'complementos_necessarios': [d['id'] for d in decisao if d['proxima_acao'] == 'PRODUZIR_COMPLEMENTO_NATIVO']})

def verificar_brief_real(raiz,case,*,obter_documento=None,fatos_fallback=(),antecipada=False):
    from src.v4 import verificacao_factual_e405 as VF
    fatos = case.get('fatos') or fatos_fallback
    if isinstance(fatos, dict):
        fatos = [{'id': k, **(v if isinstance(v, dict) else {'texto': str(v)})} for k, v in fatos.items()]
    # Tarefa C (4ª rodada): documentary research through the same verifier as the
    # offline route. Network documents only with the existing authorization of
    # private external operations; local documents only when declared as such.
    acervo = VF.AcervoDocumental(raiz, obter=obter_documento, locais=case.get('documentos_locais') or {}, repo=REPO)
    claims = [{**f, 'texto': f.get('texto') or f.get('descricao')} for f in fatos if isinstance(f, dict)]
    verif = VF.resumo(VF.pesquisar(claims, acervo))
    _w(raiz / ('verificacao-factual-brief.json' if antecipada else 'verificacao-factual.json'), {**verif, 'publish': False, 'documentos': acervo.cont})


def _sh(cmd, env):
    import os
    subprocess.run(cmd, cwd=REPO, check=True, env={**os.environ, **(env or {})}, shell=isinstance(cmd, str))


ETAPAS_REAIS = ('cobertura_midia', 'inventario_diretor', 'entregas_nativas', 'roteiro_e_voz', 'render_fiscal')


def _progresso_recuperacao(report):
    """Compare new reviewed evidence, not changing telemetry/timestamps."""
    aprovadas=set()
    for row in report.get('cobertura',[]):
        i=row['necessidade_id']
        if row.get('estado')!='CANDIDATO_PRIVADO_REVISADO':continue
        for rodada in row.get('rodadas',[]):
            for c in rodada.get('pesquisa',{}).get('candidatos',[]):
                d=c.get('decisao') or {}
                if d.get('estado')=='PERTINENTE_PRIVADO' and d.get('necessidade_id')==i and d.get('revisao_id') and d.get('publicar') is False:
                    h=(c.get('aquisicao') or {}).get('sha256')
                    if h:
                        w=c.get('selecao_janela') or {}
                        aprovadas.add((i,h,w.get('inicio_s'),w.get('duracao_s')))
    nativas={n['id'] for n in report.get('triagem',[]) if n.get('necessidade')=='lacuna_explicativa' and n.get('proposta_dinamica')}
    return aprovadas,nativas


def recuperacao_promissora(revisao,lacunas,raiz=None):
    """E406: a second full acquisition pass is worth its cost only when the
    first one stopped with relevant work still pending. It is skipped when the
    first pass explored everything it found, when it inspected a meaningful
    sample without any approval, or when every prioritized gap is already
    routed to a planner-derived explanatory complement."""
    d=revisao.get('diretor_aquisicao') or {}
    cont=d.get('contadores') or {}
    pend=(cont.get('pendentes_sem_revisao') or 0)+(cont.get('pendentes_sem_decodificar') or 0)
    if d.get('parada')!='PROVEDOR_OU_TEMPO' or pend<=0:
        return False,'PRIMEIRA_PASSAGEM_SEM_PENDENCIAS_RELEVANTES'
    if (cont.get('inspecoes') or 0)>=20 and not (cont.get('aprovacoes') or 0):
        return False,'ESTRATEGIA_IMPRODUTIVA_SEM_APROVACOES'
    if raiz is not None:
        der=Path(raiz)/'complementos-derivados-e406.json'
        if der.is_file():
            cobertas={x.get('necessidade_origem') for x in (_r(der).get('necessidades') or [])}
            if set(lacunas.get('necessidades_prioritarias') or [])<=cobertas:
                return False,'LACUNAS_ENCAMINHADAS_A_COMPLEMENTO_EXPLICATIVO'
    return True,'PENDENCIAS_RELEVANTES'


def recuperar_prevoz_real(raiz,e,*,rodar,persistir=None):
    """One directed pre-TTS recovery with the same director and book.
    Stop on no gain; never repeat voice or restart an interrupted attempt blindly.
    """
    marker=raiz/'recuperacao-prevoz-e405.json';gap=raiz/'lacunas-recuperacao-e405.json'
    if marker.is_file() or not gap.is_file() or not _r(raiz/'operacao.json').get('spec_sha256'):
        return None
    q=_r(raiz/'integral.json')
    if q.get('pronto_para_tts') is not False or q.get('pronto_para_render_privado') is True or any((raiz/n).is_file() for n in ('narracao48k.wav','narracao48k-raw.wav')):
        return None
    lac=_r(gap)
    if lac.get('schema')!='coringa.e405.recuperacao_lacunas.v1' or lac.get('publicar') is not False or lac.get('credito_cobertura') is not False:
        raise ValueError('E405-RECUPERACAO-LACUNAS-INVALIDA')
    if not lac.get('necessidades_prioritarias'):return None
    before=_r(raiz/'revisao.json')
    if before.get('provedor_interrompido') is True:return None
    promissora,motivo=recuperacao_promissora(before,lac,raiz)
    if not promissora:
        # E406: an unproductive strategy is not repeated (no quota: a decision).
        _w(marker,{'publish':False,'status':'SEM_PERSPECTIVA_DE_GANHO','motivo':motivo,'tempo_faltante_s':lac.get('tempo_faltante_s')})
        if persistir:persistir(marker)
        return None
    prior=_progresso_recuperacao(before)
    entrada=raiz/'lacunas-recuperacao-entrada.json';_w(entrada,lac)
    state={'publish':False,'status':'INICIADA','gap_sha256':_sha(entrada),'tempo_faltante_s':lac.get('tempo_faltante_s')}
    def save(status,**extra):
        state.update(status=status,**extra);_w(marker,state)
        if persistir:persistir(marker)
    if persistir:persistir(entrada)
    save('INICIADA')
    try:
        env={**e,'CORINGA_E405_RECUPERACAO':'r1',
             'CORINGA_ACQUISITION_ATTEMPT':'e254-'+e['E405_CASE'].replace('_','-')+'-'+e['GITHUB_RUN_ID']+'-'+e['GITHUB_RUN_ATTEMPT']+'-r1'}
        result=rodar('cobertura_midia',env)
        after=_progresso_recuperacao(_r(raiz/'revisao.json'))
        novas=len(after[0]-prior[0]);complementos=len(after[1]-prior[1])
        if not novas and not complementos:
            save('SEM_GANHO_NOVO',novas_revisoes=0,novas_lacunas_nativas=0)
            return result
        save('REPLANEJANDO',novas_revisoes=novas,novas_lacunas_nativas=complementos)
        for etapa in ('inventario_diretor','entregas_nativas','roteiro_e_voz'):
            result=rodar(etapa,env)
        save('CONCLUIDA',pronto_para_render=_r(raiz/'integral.json').get('pronto_para_render_privado') is True)
        return result
    except Exception as exc:
        save('INTERROMPIDA',erro=type(exc).__name__+':'+str(exc)[:400])
        raise


def executar_real(raiz, etapa, *, env=None, transporte=None, obter_documento=None):
    """One E254 step through the Orquestrador (authorization from the contracts,
    selective invalidation, content-addressed persistence of every output)."""
    import os
    from src.v4.operacao_e405 import Orquestrador
    from src.v4.checkpoint_incremental_e405 import ObjetosPersistentes
    raiz = Path(raiz)
    e = dict(os.environ if env is None else env)
    # E407: measured durations of the preserved narration guide every stage
    dm = raiz / 'voz-preservada' / 'duracoes-medidas-e407.json'
    if dm.is_file():
        e.setdefault('CORINGA_E407_DURACOES_MEDIDAS', str(dm.resolve()))
    # Request only private external operations, never production/publication.
    # Orquestrador intersects the request with the existing gate. Check it
    # before instantiating storage (its constructor reads the remote vault).
    o = Orquestrador(raiz, autorizacao={'operacoes_externas': True}, env=e)
    if not o.aut['operacoes_externas']:
        from src.v4.operacao_e405 import OperacaoBloqueada
        raise OperacaoBloqueada('E405-OPERACAO-EXTERNA-NAO-AUTORIZADA ' + etapa)
    spec, caso = e.get('E405_SPEC', ''), e.get('E405_CASE', '')
    if etapa not in ETAPAS_REAIS:
        raise ValueError('E405-ETAPA-REAL-DESCONHECIDA ' + etapa)
    persist = None
    if transporte:
        base = raiz.resolve()
        limites = [base]
        refs = []
        if base == (REPO / 'stage_documental/e254').resolve():
            if not caso or not caso.replace('_', '').replace('-', '').isalnum():
                raise ValueError('E405-CASO-ESCOPO')
            base = REPO.resolve()
            public = REPO / 'motor4/remotion/public'
            limites += [REPO / 'stage_atlas/e405-integral' / caso, *[public / d for d in ('film_editorial', 'e202', 'animation_e213')]]
            refs.append(public)
        persist = ObjetosPersistentes(transporte, raiz=base, limites=limites, bases_referencias=refs)
        op = raiz / 'operacao.json'
        if not op.is_file():
            raise ValueError('E405-OPERACAO-AUSENTE')
        anterior = persist.mapa.get(persist._rel(op))
        if anterior and anterior['sha256'] != _sha(op):
            raise ValueError('E405-COFRE-OPERACAO-DIVERGENTE')
        if persist.mapa:
            persist.restaurar(base, preservar_existentes=True)
        persist.put(op)
        o = Orquestrador(raiz, autorizacao={'operacoes_externas': True}, env=e, persistir=persist.put)

    def saidas_documentos(nome):
        nomes = [nome]
        pasta = raiz / 'documentos-factuais'
        if pasta.is_dir():
            nomes += [p.relative_to(raiz).as_posix() for p in sorted(pasta.iterdir()) if p.is_file() and p.suffix in ('.json', '.html', '.txt')]
        return nomes

    def saidas_diretor():
        nomes = ['inventario-visual.json', 'decisao-diretor.json', 'verificacao-factual.json']
        pasta = raiz / 'documentos-factuais'
        if pasta.is_dir():
            nomes += [p.relative_to(raiz).as_posix() for p in sorted(pasta.iterdir()) if p.is_file() and p.suffix in ('.json', '.html', '.txt')]
        return nomes

    def saidas_voz():
        nomes = ['integral.json']
        nomes += [n for n in ('roteiro-factual-e405.json','fala-verificada-e405.json','plano-adaptativo-e405.json',
                              'recuperacao-pos-narracao.json','replanejamento-temporal.json','sincronia-afirmacoes.json','lacunas-recuperacao-e405.json',
                              'narracao48k-raw.wav','narracao48k-original.wav','narracao48k-raw-original.wav','audio-master-original.json',
                              'narracao48k.wav','audio-master.json',
                              # E407: measured words of that recording (reuse without a second
                              # transcription) and the per-subphase voice timing
                              'narracao-palavras-medidas.json','tempos-voz-e407.json','duracoes-medidas-e407.json') if (raiz/n).is_file()]
        for n in ('narracao48k-raw.wav','narracao48k.wav','audio-master.json'):
            p = raiz / 'voz-recuperacao' / n
            if p.is_file():
                nomes.append(p.relative_to(raiz).as_posix())
        if _r(raiz / 'integral.json').get('pronto_para_render_privado') is True:
            nomes += ['props.json', 'narracao48k.wav', 'narracao.json', 'sincronia-medida.json',
                      'identidade-documental.json', 'audio-master.json', 'plano.json', 'titulo-selecionado.json']
        return list(dict.fromkeys(nomes))
    if etapa == 'cobertura_midia':
        if persist is not None:
            # Tarefa B (4ª rodada): the executor persists originals and completed
            # reviews DURING acquisition in the same vault and key space as the
            # stage objects, so an interrupted run resumes from them.
            alvo = getattr(transporte, 'tag', None)
            e['CORINGA_E405_OBJETOS_AQUISICAO'] = ('tag:' + alvo) if alvo else ('dir:' + str(transporte.raiz))
            e['CORINGA_E405_OBJETOS_RAIZ'] = str(persist.raiz)
        op_data=_r(raiz/'operacao.json')
        insumos=['operacao.json']
        if op_data.get('spec_sha256'):
            sp=(REPO/spec).resolve()
            if op_data.get('case_id')!=caso or op_data.get('spec')!=spec or _sha(sp)!=op_data['spec_sha256']:
                raise ValueError('E405-PESQUISA-BRIEF-DIVERGENTE')
            from src.v4 import verificacao_factual_e405 as VF
            b=next(c for c in _r(sp)['cases'] if c['id']==caso)
            o.etapa('pesquisa_factual_previa',lambda: verificar_brief_real(raiz,b,obter_documento=obter_documento or VF.obtentor_http(),antecipada=True),
                    insumos=('operacao.json',),saidas=lambda:saidas_documentos('verificacao-factual-brief.json'),externa=True)
            e['CORINGA_E405_VERIFICACAO_ANTERIOR']=str((raiz/'verificacao-factual-brief.json').resolve())
            insumos.append('verificacao-factual-brief.json')
        if e.get('CORINGA_E405_RECUPERACAO'):
            insumos.append('lacunas-recuperacao-entrada.json')
        o.etapa(etapa, lambda: _sh(['python', '-m', 'scripts.qa_revisao_documental_e247', spec, str(raiz), caso, '--progressiva', '--multicenas', '--integral'], e),
                insumos=tuple(insumos), parametros={'spec': spec, 'caso': caso,'recuperacao':e.get('CORINGA_E405_RECUPERACAO')},
                saidas=lambda: ['revisao.json'] + [n for n in ('descoberta-universal-e407.json',) if (raiz / n).is_file()], externa=True)
    elif etapa == 'inventario_diretor':
        from src.v4 import verificacao_factual_e405 as VF
        o.etapa(etapa, lambda: ingerir_revisao_real(raiz, obter_documento=obter_documento or VF.obtentor_http()), insumos=('revisao.json',)+(('verificacao-factual-brief.json',) if (raiz/'verificacao-factual-brief.json').is_file() else ()),
                saidas=saidas_diretor, externa=True, contrato='verificacao_factual_e405.v3')
    elif etapa == 'entregas_nativas':
        dec = _r(raiz / 'decisao-diretor.json')
        # E406: gaps found by the canonical planner itself (after acquisition)
        # become labelled explanatory obligations for the existing native lane.
        from src.v4.formatos import narrativa_evidencia_e406 as NE
        o.etapa('complementos_derivados', lambda: NE.derivar_para_raiz(raiz), insumos=('revisao.json',) + (('verificacao-factual.json',) if (raiz / 'verificacao-factual.json').is_file() else ()),
                saidas=('complementos-derivados-e406.json',))
        derivados = (_r(raiz / 'complementos-derivados-e406.json').get('necessidades') or [])
        if not dec['complementos_necessarios'] and not derivados:
            _w(raiz / 'entregas_verificadas.json', {'publish': False, 'atlas': {}, 'animacoes': {}, 'complementos_revisados': [], 'motivo': 'DIRETOR_SEM_COMPLEMENTO_NECESSARIO'})
            o.etapa(etapa, lambda: None, insumos=('decisao-diretor.json',), saidas=('entregas_verificadas.json',))
        else:
            def saidas_nativas():
                # E406: reviewed native proofs travel with the run objects so a
                # later run (or replay) reuses them instead of regenerating.
                pasta = raiz / 'complementos-autonomos'
                return ['entregas_verificadas.json'] + ([q.relative_to(raiz).as_posix() for q in sorted(pasta.glob('*/proof.json'))] if pasta.is_dir() else [])
            o.etapa(etapa, lambda: _sh(['python', '-m', 'scripts.entregas_integral_e405', str(raiz), '--autonomo'], e),
                    insumos=('revisao.json', 'decisao-diretor.json', 'complementos-derivados-e406.json'), saidas=saidas_nativas, externa=True)
    elif etapa == 'roteiro_e_voz':
        # the script only voices verified facts (E254 reads verificacao-factual.json)
        o.etapa(etapa, lambda: _sh(['python', '-m', 'scripts.qa_documentario_integral_e254', str(raiz)], e),
                insumos=('revisao.json', 'entregas_verificadas.json', 'verificacao-factual.json') + (('complementos-derivados-e406.json',) if (raiz / 'complementos-derivados-e406.json').is_file() else ()), saidas=saidas_voz, externa=True)
        if not e.get('CORINGA_E405_RECUPERACAO') and persist is not None:
            def rodar(nome,amb):
                return executar_real(raiz,nome,env=amb,transporte=transporte,obter_documento=obter_documento)
            retry=recuperar_prevoz_real(raiz,e,rodar=rodar,persistir=persist.put)
            if retry is not None:return retry
    elif etapa == 'render_fiscal':
        integral = _r(raiz / 'integral.json')
        if integral.get('pronto_para_render_privado') is not True:
            return o
        o.etapa(etapa, lambda: _sh(['bash', 'scripts/render_integral_e254.sh'], e), insumos=('integral.json', 'props.json'),
                saidas=('filme.mp4', 'qa.json', 'qa-deterministico.json', 'qa-pixels-finais.json', 'audio-final.json', 'aderencia-cenas.json', 'contato.jpg', 'props.json', 'identidade-documental.json'), externa=True, contrato='filme_editorial')
    else:
        raise ValueError('E405-ETAPA-REAL-DESCONHECIDA ' + etapa)
    return o
