"""Capacidade real por frase, diagnóstico por causa e plano para o compositor.

Conta só trechos distintos de originais adquiridos; cada trecho serve a uma
frase. Mapas e esquemas previstos aparecem separados, como PLANEJADOS, e não
viram segundos de evidência.
"""
from __future__ import annotations

import math

from .aquisicao import MIN_PLANO_S, PLANO_S
from .editorial import ALVO_S, TAXA

P_COMPATIVEL, P_CONTEXTO, P_DIRETO = .30, .12, .60
MIN_POSTO = .5                  # o quadro precisa combinar mais com esta frase que com a metade das outras
MAX_FAMILIA = 2
MIN_FRACAO_DIRETA = .5          # contexto acompanha; não sustenta o filme
MAX_FRACAO_ESQUEMA = .35         # mesmo teto da E406 para reconstruções
MAX_MAPAS = 3
NATIVO_S = 5.5
FALA_RAPIDA = 3.0                # limite do planejador canônico (combinations)

CAUSAS = ('FALTA_DE_MATERIAL', 'FALHA_DE_AQUISICAO', 'INCOMPATIBILIDADE_VISUAL', 'INSUFICIENCIA_NARRATIVA', 'LIMITACAO_TEMPORAL')


def avaliar(aq, ativo, j, f, gancho=False):
    """(nível, nota) do trecho para a frase: COMPATIVEL | CONTEXTO | None."""
    if (gancho or f.get('evidencia') == 'movimento') and not (ativo['candidato']['tipo'] == 'video' and j['movimento']):
        return None, 0
    qs = f['consultas_en'] + f['alternativas_en']
    meta = aq.afinidade(ativo['termos'], qs)
    pix, nat = None, None
    if j.get('_vet') is not None:
        from . import visao_local as V
        ck = f['mostrar_en']
        pix, nat = j.setdefault('_p', {}).get(ck) or j['_p'].setdefault(ck, V.probabilidade(aq.visao, j['_vet'], ck))
        if nat in V.NAO_REGISTRO and not any(w in f['mostrar_en'].lower() for w in ('map', 'document', 'text', 'newspaper', 'diagram', 'chart', 'graph', 'letter', 'poster')):
            return None, 0
    if meta < .5 or aq.vetado(ativo['pista'], qs):
        return None, 0
    # nem o título nem a busca do assunto: não é sequer contexto
    if not aq.no_titulo(ativo['pista'], qs) and not aq.no_titulo(ativo['pista'], [aq.assunto_en]):
        return None, 0
    posto = 1.
    if pix is not None and len(getattr(aq, 'pedidos', ())) >= 4:
        s = j.get('_s')
        if s is None or j.get('_sp') is not aq.pedidos:
            s = j['_s'] = {p: float(aq.visao.texto('a photo of ' + p) @ j['_vet']) for p in aq.pedidos}
            j['_sp'] = aq.pedidos
        eu = s.get(f['mostrar_en'])
        if eu is not None:
            posto = sum(v < eu for v in s.values()) / max(1, len(s) - 1)
    if ativo['candidato'].get('grau_maximo') == 'contexto':
        return (None if f['central'] else 'CONTEXTO'), .3 * meta
    if pix is not None and pix < P_COMPATIVEL:
        return ('CONTEXTO', .4 * meta + pix) if pix >= P_CONTEXTO and not f['central'] else (None, 0)
    # casar só com o nome do assunto prova o tema, não o que a frase afirma: é contexto
    if (not aq.especifico(ativo['termos'], qs) and (pix is None or pix < P_DIRETO)) or posto < MIN_POSTO or not aq.no_titulo(ativo['pista'], qs):
        return (None if f['central'] else 'CONTEXTO'), .5 * meta + (pix or 0)
    return 'COMPATIVEL', meta + .5 * (pix or 0) + .6 * posto + (.15 if j['movimento'] else 0)


def nativo(f, lugares, usados):
    from src.v4.formatos import asset_first_e405 as AF
    if f['rota_nativa'] == 'mapa' and lugares.get(f.get('lugar_en')) and usados['mapa'] < MAX_MAPAS and f['lugar_en'] not in usados['lugares']:
        return 'atlas_map'
    if f['rota_nativa'] == 'esquema':
        n = {'necessidade': 'registro', 'evidencia_visual': 'estatica', 'papel_visual': 'mecanismo' if f['papel'] == 'mecanismo' else 'estrutura'}
        if AF.tipo_lacuna(n, f['texto']) in ('comparacao', 'dado_quantitativo', 'mecanismo_conceitual', 'relacao_causal'):
            return 'esquema'
    return None


def alocar(aq, frases, deps, lugares):
    """Frases centrais e as com menos opções escolhem primeiro."""
    ops = {}
    aq.pedidos = tuple(dict.fromkeys(f['mostrar_en'] for f in frases))
    fam_uso = {}
    fam = lambda o: aq.ativos[o[1]]['pista']['familia'] if aq.ativos[o[1]]['candidato']['tipo'] != 'video' else None
    for i, f in enumerate(frases):
        ops[i] = []
        for a, at in enumerate(aq.ativos):
            for b, j in enumerate(at['janelas']):
                nv, nota = avaliar(aq, at, j, f, gancho=False)
                if nv:
                    ops[i].append((nota, a, b, nv))
        ops[i].sort(reverse=True)
    # abertura: precisa de ação filmada; se a primeira não tiver, outra frase independente abre
    def filmada(i):
        return [o for o in ops[i] if o[3] == 'COMPATIVEL' and aq.ativos[o[1]]['candidato']['tipo'] == 'video' and aq.ativos[o[1]]['janelas'][o[2]]['movimento']]
    abre = next((i for i in sorted(range(len(frases)), key=lambda i: (i != 0, not frases[i]['central'], frases[i]['reserva'], i)) if not deps.get(i) and filmada(i)), None)
    uso, escolha, por_original = set(), {}, {}
    def pegar(i, o):
        uso.add(o[1:3])
        por_original[o[1]] = por_original.get(o[1], 0) + 1
        escolha.setdefault(i, []).append(o)
        fam_uso[fam(o)] = fam_uso.get(fam(o), 0) + 1
    if abre is not None:
        pegar(abre, filmada(abre)[0])
    ordem = sorted(range(len(frases)), key=lambda i: (i != abre, not frases[i]['central'], frases[i]['reserva'], len(ops[i])))
    for i in ordem:
        alvo = len(frases[i]['texto'].split()) / TAXA
        cap = sum(aq.ativos[a]['janelas'][b]['cap'] for _, a, b, _ in escolha.get(i, []))
        while cap < alvo - 1e-6:
            # diversidade: originais menos usados ganham em nota próxima
            livres = [o for o in ops[i] if o[1:3] not in uso and (fam(o) is None or (fam_uso.get(fam(o), 0) < MAX_FAMILIA and fam(o) not in {fam(x) for x in escolha.get(i, [])}))]
            if not livres:
                break
            o = max(livres, key=lambda o: o[0] - .2 * por_original.get(o[1], 0))
            pegar(i, o)
            cap += aq.ativos[o[1]]['janelas'][o[2]]['cap']
        if cap < alvo - 1e-6 and i not in (abre,):
            if cap < len(frases[i]['texto'].split()) / FALA_RAPIDA:
                # não segura trecho que outra frase pode usar
                for o in escolha.pop(i, []):
                    uso.discard(o[1:3])
                    fam_uso[fam(o)] -= 1
                    por_original[o[1]] -= 1
    usados = {'mapa': 0, 'lugares': set()}
    nat = {}
    for i, f in enumerate(frases):
        if i in escolha:
            continue
        n = nativo(f, lugares, usados)
        if n == 'atlas_map':
            usados['mapa'] += 1
            usados['lugares'].add(f['lugar_en'])
        if n:
            nat[i] = n
    return {'opcoes': {i: len(v) for i, v in ops.items()}, 'escolha': escolha, 'nativos': nat, 'abertura': abre}


def selecionar(aq, frases, deps, al):
    """Sequência final: centrais + melhores opcionais, 65–80 s, sem antecedente cortado."""
    ok = set(al['escolha']) | set(al['nativos'])
    mudou = True
    while mudou:
        mudou = False
        for i in list(ok):
            if any(d not in ok for d in deps.get(i, [])):
                ok.discard(i)
                mudou = True
    # esquema precisa de registro real na mesma vizinhança e respeita o teto
    dur = lambda i: max(MIN_PLANO_S, len(frases[i]['texto'].split()) / TAXA)
    for i in sorted(i for i in ok if al['nativos'].get(i) == 'esquema'):
        if not any(k in ok and k in al['escolha'] for k in (i - 1, i + 1)):
            ok.discard(i)
    def esquemas():
        return [i for i in ok if al['nativos'].get(i) == 'esquema']
    while esquemas() and sum(map(dur, esquemas())) > MAX_FRACAO_ESQUEMA * sum(map(dur, ok)):
        corta = [i for i in esquemas() if not frases[i]['central']] or esquemas()
        ok.discard(corta[-1])
    valor = lambda i: (frases[i]['central'], not frases[i]['reserva'], frases[i]['papel'] != 'contexto', i in al['escolha'])
    while sum(map(dur, ok)) > ALVO_S[1]:
        cand = [i for i in ok if not frases[i]['central'] and i != al['abertura'] and not any(i in deps.get(k, []) for k in ok)]
        if not cand:
            break
        pior = min(cand, key=valor)
        if sum(map(dur, ok)) - dur(pior) < ALVO_S[0]:
            break
        ok.discard(pior)
    seq = sorted(ok)
    if al['abertura'] in ok and seq and seq[0] != al['abertura']:
        seq.remove(al['abertura'])
        seq.insert(0, al['abertura'])
    real = sum(min(dur(i), sum(aq.ativos[a]['janelas'][b]['cap'] for _, a, b, _ in al['escolha'].get(i, []))) for i in seq)
    total = sum(map(dur, seq))
    dir_s = 0.
    for i in seq:
        caps = [(aq.ativos[a]['janelas'][b]['cap'], nv) for _, a, b, nv in al['escolha'].get(i, [])]
        if caps:
            dir_s += min(dur(i), sum(c for c, _ in caps)) * sum(c for c, nv in caps if nv == 'COMPATIVEL') / sum(c for c, _ in caps)
    return {'deps': deps, 'direto_s': round(dir_s, 2), 'sequencia': seq, 'fala_s': round(total, 2), 'real_s': round(real, 2), 'nativo_planejado_s': round(total - real, 2) if total > real else 0.,
            'bruto_s': round(sum(aq.ativos[a]['janelas'][b]['cap'] for i in seq for _, a, b, _ in al['escolha'].get(i, [])), 2),
            'centrais_sem_imagem': [i for i, f in enumerate(frases) if f['central'] and i not in ok], 'abertura_filmada': al['abertura'] in ok if al['abertura'] is not None else False}


def diagnosticar(aq, frases, al, sel, buscadas):
    """Uma causa por frase descoberta, com a próxima ação automática."""
    out = []
    deps = sel.get('deps') or {}
    for i, f in enumerate(frases):
        if i in sel['sequencia'] or (not f['central'] and (i in al['escolha'] or i in al['nativos'])):
            continue
        qs = f['consultas_en'] + f['alternativas_en']
        rel = [k for k, p in aq.pool.items() if aq.afinidade(p['termos'], qs) >= .5]
        est = [aq.tentados[k]['estado'] for k in rel if k in aq.tentados]
        livres = len([k for k in rel if k not in aq.tentados])
        antes = [d for d in deps.get(i, []) if d not in sel['sequencia']]
        if (i in al['escolha'] or i in al['nativos']) and antes:
            out.append({'frase': antes[0], 'texto': frases[antes[0]]['texto'], 'central': True, 'reserva': False, 'causa': 'INSUFICIENCIA_NARRATIVA', 'acao': 'COBRIR_ANTECEDENTE', 'candidatos': 0, 'nao_tentados': 0, 'sustenta': i})
            continue
        if i in al['nativos']:
            causa, acao = 'INCOMPATIBILIDADE_VISUAL', 'REGISTRO_REAL_NO_LUGAR_DO_ESQUEMA'
        elif al['opcoes'].get(i):
            causa, acao = 'LIMITACAO_TEMPORAL', 'MAIS_TRECHOS_DISTINTOS'
        elif not rel:
            causa, acao = 'FALTA_DE_MATERIAL', 'BUSCAR_ALTERNATIVAS'
        elif est and all(e == 'FALHA_AQUISICAO' for e in est):
            causa, acao = 'FALHA_DE_AQUISICAO', 'OUTRA_FONTE'
        elif est and not livres:
            causa, acao = 'INCOMPATIBILIDADE_VISUAL', 'BUSCAR_ALTERNATIVAS'
        else:
            causa, acao = ('INCOMPATIBILIDADE_VISUAL' if est else 'FALTA_DE_MATERIAL'), 'PROXIMOS_CANDIDATOS'
        out.append({'frase': i, 'texto': f['texto'], 'central': f['central'], 'reserva': f['reserva'], 'causa': causa, 'acao': acao, 'candidatos': len(rel), 'nao_tentados': livres})
    fala = sum(len(f['texto'].split()) for f in frases) / TAXA
    if fala < ALVO_S[0]:
        out.append({'frase': None, 'causa': 'INSUFICIENCIA_NARRATIVA', 'acao': 'AMPLIAR_ROTEIRO', 'fala_total_s': round(fala, 1)})
    return out


def plano_compositor(caso_id, res, roteiro, aq, al, sel, lugares):
    """Planejamento executável: cena, trecho, recorte, tempo em quadros (30 fps), crédito."""
    cenas, t = [], 0
    for ordem, i in enumerate(sel['sequencia']):
        f = roteiro['frases'][i]
        q = max(round(MIN_PLANO_S * 30), round(len(f['texto'].split()) / TAXA * 30))
        planos = []
        esc = sorted(al['escolha'].get(i, []), key=lambda o: not aq.ativos[o[1]]['janelas'][o[2]]['movimento'])
        if esc:
            caps = [math.floor(aq.ativos[a]['janelas'][b]['cap'] * 30) for _, a, b, _ in esc]
            falta, p0 = q, t
            for k, (nota, a, b, nv) in enumerate(esc):
                resto = len(esc) - k - 1
                d = falta if not resto else min(caps[k], max(falta - sum(caps[k + 1:]), round(falta / (resto + 1))))
                d = min(d, caps[k])
                at, j = aq.ativos[a], aq.ativos[a]['janelas'][b]
                c = at['candidato']
                planos.append({'tipo': 'video' if c['tipo'] == 'video' else 'photo', 'de_q': p0, 'ate_q': p0 + d, 'sha256': c['aquisicao']['sha256'], 'arquivo': c['local_source'], 'inicio_na_fonte_s': j['inicio_s'],
                               'capacidade_s': j['cap'], 'enquadramento': at['analise'].get('vertical'), 'caixa_util': at['analise'].get('caixa_util'), 'pagina': c.get('pagina'), 'titulo': c.get('titulo'),
                               'credito': c.get('credito'), 'licenca': c.get('licenca') or 'REVIEW_PENDING', 'fonte': c['fonte'], 'nivel_triagem': nv, 'nota_triagem': round(float(nota), 3)})
                p0 += d
                falta -= d
            # fala ligeiramente acima da imagem: o compositor recebe o déficit explícito (<= ritmo rápido canônico)
            q = p0 - t
        else:
            n = al['nativos'][i]
            planos.append({'tipo': n, 'de_q': t, 'ate_q': t + q, 'estado': 'PLANEJADO_A_PRODUZIR', **({'lugar': lugares[f['lugar_en']]} if n == 'atlas_map' else {'rotulo': 'ESQUEMA CONCEITUAL · SEM ESCALA'})})
        cenas.append({'ordem': ordem + 1, 'unidade': f'f{i + 1}:1', 'papel': f['papel'], 'central': f['central'], 'texto': f['texto'], 'mostrar': f['mostrar_en'], 'de_q': t, 'ate_q': t + q, 'planos': planos,
                      'passagens': f['passagens']})
        t += q
    return {'schema': 'coringa.e411.plano_compositor.v1', 'publicar': False, 'caso': caso_id, 'assunto': res['assunto'], 'titulo': roteiro['titulo'], 'fps': 30, 'quadros': t, 'duracao_s': round(t / 30, 2), 'cenas': cenas,
            'pendencias': ['REVISAO_VISUAL_CANONICA', 'AUDITORIA_DE_DIREITOS', 'REVISAO_EDITORIAL', 'NARRACAO'] + (['MAPAS_E_ESQUEMAS'] if al['nativos'] else [])}
