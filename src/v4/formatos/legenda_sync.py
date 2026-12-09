"""Legendas × ÁUDIO REAL (sem IA): confere as marcas de tempo das palavras contra a voz gravada (voz.wav).

- atraso global: correlação entre "há palavra" (marcas) e "há fala" (energia do áudio, janelas de 10 ms), ±0,5 s;
- palavra no lugar: a fala precisa começar perto do início marcado (−80 ms … +200 ms);
- fala sem legenda: trecho de voz > 0,6 s sem palavra marcada (legenda atrasada/faltando);
- trocas bruscas: grupo de legenda (mesmo agrupamento da Camada: ≤ 4 palavras, páginas de 0,9 s) visível < 0,3 s.
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import numpy as np

PASSO = .01


def energia(wav: Path) -> np.ndarray:
    p = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(wav), '-ac', '1', '-ar', '16000', '-f', 's16le', '-'], capture_output=True, check=True)
    x = np.frombuffer(p.stdout, np.int16).astype(np.float32) / 32768
    n = int(16000 * PASSO)
    x = x[: len(x) // n * n].reshape(-1, n)
    return np.sqrt((x ** 2).mean(axis=1))


def mascara_fala(e: np.ndarray) -> np.ndarray:
    """fala = energia acima de ~0,6 % do pico (voz de TTS tem silêncio quase digital entre frases), buracos < 60 ms fechados"""
    # o ruído de fundo (p15) só eleva o limiar até 8 % do pico: narração densa (pouca pausa) não vira "silêncio" inteiro
    lim = max(e.max() * .006, min(np.percentile(e, 15) * 4, e.max() * .08))
    f = e > lim
    i = 0
    while i < len(f):
        if not f[i]:
            j = i
            while j < len(f) and not f[j]:
                j += 1
            if j - i < 6 and i > 0 and j < len(f):
                f[i:j] = True
            i = j
        i += 1
    return f


def pausas(f: np.ndarray, minimo: float = .15) -> list[tuple[float, float]]:
    out, i = [], 0
    while i < len(f):
        if not f[i]:
            j = i
            while j < len(f) and not f[j]:
                j += 1
            if (j - i) * PASSO >= minimo and i > 0 and j < len(f):
                out.append((i * PASSO, j * PASSO))
            i = j
        i += 1
    return out


def realinhar(palavras: list[dict], wav: Path) -> list[dict]:
    """corrige as marcas de tempo pela VOZ: cada pausa real (≥ 150 ms) vira âncora — a fronteira de palavra mais próxima
    passa a cair nela (fim da palavra anterior = início da pausa; início da seguinte = fim da pausa) — e o resto é
    reescalonado linearmente entre âncoras. Sem IA. Corrige o Whisper, que começa a palavra seguinte DENTRO da pausa."""
    f = mascara_fala(energia(wav))
    ps = pausas(f)
    if not palavras or not ps:
        return palavras
    palavras = [{**w, 'e': min(w['e'], palavras[i + 1]['s']) if i + 1 < len(palavras) else w['e']} for i, w in enumerate(palavras)]
    pts = [(0.0, 0.0)]
    j_ant = 0
    for a, b in ps:
        cand = [(abs(palavras[j]['s'] - (a + b) / 2), j) for j in range(max(1, j_ant + 1), len(palavras))
                if abs(palavras[j]['s'] - (a + b) / 2) <= .8 + (b - a) / 2]
        if not cand:
            continue
        _, j = min(cand)
        if palavras[j]['s'] <= pts[-1][0] + .05:
            continue
        pts.append((palavras[j]['s'] - 1e-3, a))
        pts.append((palavras[j]['s'], b))
        j_ant = j
    fim_m = max(w['e'] for w in palavras)
    pts.append((fim_m, max(fim_m, pts[-1][1] + (fim_m - pts[-1][0]))))
    xs = np.array([p[0] for p in pts]); ys = np.array([p[1] for p in pts])
    ordem = np.argsort(xs, kind='stable'); xs, ys = xs[ordem], np.maximum.accumulate(ys[ordem])
    mapa = lambda t: float(np.interp(t, xs, ys))
    out = []
    for w in palavras:
        s_, e_ = mapa(w['s']), mapa(w['e'])
        for a, b in ps:                  # nenhuma palavra atravessa uma pausa real: termina nela / começa depois dela
            if s_ < a + .02 < e_:
                e_ = a
            elif a <= s_ < b:
                s_ = b
        out.append({**w, 's': round(s_, 3), 'e': round(max(e_, s_ + .05), 3)})
    return out


def destacar_atlas(palavras: list[dict], plano: dict, maximo: int = 3) -> list[dict]:
    """No máximo UMA palavra-chave amarela por grupo ATLAS, fixa durante todo o grupo.

    Não muda texto, tempos, número de palavras ou layout. A escolha é determinística,
    baseada no assunto (fatos/título/nomes) e em números. NÃO é karaokê.
    O agrupamento é o mesmo do componente Remotion, inclusive fusões de grupos breves.
    """
    import re
    import unicodedata

    def norm(txt: str) -> str:
        txt = unicodedata.normalize('NFKD', str(txt).lower())
        return ''.join(c for c in txt if unicodedata.category(c) != 'Mn').strip('.,!?;:"()[]')

    # Vocábulos funcionais e verbos comuns NUNCA são destacados.
    fracas = set("""
        a as o os um uma uns umas de da do das dos e em no na nos nas por para com sem
        ao aos aonde onde que quem qual quais quando como porque pois mas ou se so ja
        ele ela eles elas isso isto esse essa esses essas aquele aquela meu minha seus suas
        seu sua nosso nossa sobre entre ate depois antes durante desde pelo pela pelos pelas
        mais menos muito muita muitos muitas pouco pouca outro outra outros outras todo
        todos todas cada mesmo mesma ambos ambas alguns algumas tambem ainda aqui ali la
        ha foi foram ser estar esta estao esteve era eram tem tinha tinham tera terao
        faz fazem feito pode podem consegue conseguem precisa precisam vai vao vamos
        ha ha existe existem ter e eh sao nao sim aos enquanto assim entao agora
        quase apenas cerca aproximadamente aproximadamente grande pequeno grandes pequenas
        """.split())
    nomes, siglas = nomes_do_plano(plano)
    nomes_norm = {norm(x) for x in nomes}
    siglas_norm = {norm(x) for x in siglas}
    titulo = {norm(x) for x in re.findall(r'[\wÀ-ÿ]+', plano.get('titulo') or '')}
    fatos = ' '.join(str(f.get('texto') or '') for f in (plano.get('narracao') or {}).get('fatos', [])
                     if isinstance(f, dict))
    termos_fato = {norm(x) for x in re.findall(r'[\wÀ-ÿ]+', fatos)}

    def pontuar(p: dict) -> int:
        w = norm(p['w'])
        if any(c.isdigit() for c in w):
            return 110  # números curtos como 26 m também devem ser enfatizados
        if len(w) < 3 or w in fracas:
            return -1
        if w in siglas_norm:
            return 95
        if w in nomes_norm:
            return 85
        if w in titulo:
            return 75
        if len(w) >= 4 and w in termos_fato:
            return 60
        # Palavras específicas, não gramaticais; quando o bloco não tem termo relevante,
        # conserva todo o texto branco.
        if len(w) >= 7:
            return 25
        return -1

    pal = [{**p, 'hl': False} for p in palavras]
    for g in grupos(pal, maximo):
        inicio, fim = g['i0'], g['i0'] + g['n']
        candidatos = [(pontuar(pal[i]), i) for i in range(inicio, fim)]
        melhores = [(nota, i) for nota, i in candidatos if nota >= 25]
        if melhores:
            pal[max(melhores)[1]]['hl'] = True
    return pal


def caixa_frase(palavras: list[dict], nomes: set[str], siglas: set[str], pausa_frase: float = .35) -> list[dict]:
    """palavras do TTS (MAIÚSCULAS, sem pontuação) → caixa de FRASE: maiúscula no início de frase (pausa real ≥ 0,35 s) e
    em nomes próprios/siglas que aparecem assim no próprio plano (fatos, rótulos, pinos, título)"""
    import unicodedata
    n = lambda w: unicodedata.normalize('NFKD', w).encode('ascii', 'ignore').decode().upper()
    proprios = {}
    for x in sorted(nomes, key=lambda w: sum(ord(ch) > 127 for ch in w)):   # a grafia COM acento vence (Panamá > Panama)
        proprios[n(x)] = x
    sig = {n(x): x for x in siglas}
    out = []
    for i, w in enumerate(palavras):
        k = n(w['w'])
        if k in sig:
            txt = sig[k]
        elif k in proprios:
            txt = proprios[k]
        else:
            txt = w['w'].lower()
            if i == 0 or w['s'] - palavras[i - 1]['e'] >= pausa_frase:
                txt = txt[:1].upper() + txt[1:]
        out.append({**w, 'w': txt})
    return out


def nomes_do_plano(pl: dict) -> tuple[set[str], set[str]]:
    """nomes próprios = palavras Capitalizadas no MEIO de frase nos textos do plano (fatos, título, rótulos do mapa, pinos),
    menos as que também aparecem em minúscula (ambíguas: 'canal'); siglas = MAIÚSCULAS de 2–5 letras dos FATOS e do
    título (rótulos de pílula são caixa-alta de desenho, não contam)"""
    import re
    fatos = [pl.get('titulo') or ''] + [f.get('texto', '') for f in (pl.get('narracao') or {}).get('fatos', []) if isinstance(f, dict)]
    mapa = [r.get('nome', '') for r in pl.get('rotulos') or []] + [d.get('nome_pt') or d.get('nome', '') for d in pl.get('destaques') or []]
    for b in pl.get('beats') or []:
        for L in b.get('camadas') or []:
            q = L.get('p') or {}
            if L.get('componente') == 'atlas.geoPin':
                mapa.append(str(q.get('rotulo') or ''))
    textos = fatos + mapa
    nomes, minus, siglas = set(), set(), set()
    for t in mapa:                       # rótulo de mapa/pino: nome próprio quando tem 2+ palavras capitalizadas ou é 1 palavra
        ws = re.findall(r"[\wÀ-ÿ]+", t)
        caps = [w for w in ws if w[:1].isupper() and w[1:].islower()]
        if len(caps) >= 2 or len(ws) == 1:
            nomes |= set(caps)
    for t in textos:
        for frase in re.split(r'[.!?;:]\s+', t):
            ws = re.findall(r"[\wÀ-ÿ]+", frase)
            for i, w in enumerate(ws):
                if w[:1].isupper() and w[1:].islower() and i > 0:
                    nomes.add(w)
                elif w.islower():
                    minus.add(w)
    for t in fatos:
        siglas |= {m for m in re.findall(r"\b([A-Z]{2,5})\b", t)}
    return {n for n in nomes if n.lower() not in minus}, siglas


def marcar_fronteiras(palavras, falas):
    """Bind sentence boundaries to matching measured words, not estimated time.
    Do not alter measured text or timestamps. On ASR mismatch only transfer a
    boundary when both adjacent words align in order.
    """
    import re,unicodedata
    from difflib import SequenceMatcher
    def norm(s):
        s=unicodedata.normalize('NFKD',str(s)).encode('ascii','ignore').decode().casefold()
        return re.sub(r'[^a-z0-9]','',s)
    def terminal(s):
        return str(s).rstrip(chr(34)+chr(39)+'”)]').endswith(('.', '!', '?'))
    script=[];breaks=set()
    for fala in falas:
        for raw in str(fala).split():
            k=norm(raw)
            if not k:continue
            script.append(k)
            if terminal(raw):breaks.add(len(script))
        if script:breaks.add(len(script))
    measured=[norm(w['w']) for w in palavras]
    mapping={}
    for a,b,n in SequenceMatcher(None,script,measured,autojunk=False).get_matching_blocks():
        mapping.update({a+i:b+i for i in range(n)})
    out=[dict(w) for w in palavras]
    for i in breaks:
        if i<len(script) and i-1 in mapping and i in mapping and mapping[i]==mapping[i-1]+1:
            out[mapping[i]]['frase_inicio']=True
    for i in range(1,len(out)):
        if terminal(out[i-1]['w']):
            out[i]['frase_inicio']=True
    return out


def grupos(palavras: list[dict], maximo: int = 4, pausa: float = .25, dur_max: float = 1.6, dur_min: float = .35) -> list[dict]:
    """agrupamento da legenda (MESMA regra da Camada.tsx): quebra na pausa real, em 4 palavras ou 1,6 s; grupo curto
    demais (< 0,35 s, troca brusca) é fundido com o vizinho que ainda tem espaço"""
    gs, cur = [], []
    for w in palavras:
        if cur and (w.get('frase_inicio') or w['s'] - cur[-1]['e'] >= pausa or len(cur) >= maximo or w['e'] - cur[0]['s'] > dur_max):
            gs.append(cur); cur = []
        cur.append(w)
    if cur:
        gs.append(cur)
    mudou = True
    while mudou:
        mudou = False
        for i, g in enumerate(gs):
            if g[-1]['e'] - g[0]['s'] >= dur_min or len(gs) == 1:
                continue
            viz = [k for k in (i - 1, i + 1) if 0 <= k < len(gs) and len(gs[k]) + len(g) <= maximo + 1]
            viz = [k for k in viz if not gs[max(i,k)][0].get('frase_inicio') and gs[max(i,k)][0]['s'] - gs[min(i,k)][-1]['e'] < pausa
                   and gs[max(i,k)][-1]['e'] - gs[min(i,k)][0]['s'] <= dur_max]
            if viz:
                k = min(viz, key=lambda k: abs((gs[k][0]['s'] if k > i else gs[k][-1]['e']) - (g[0]['s'] if k > i else g[-1]['e'])))
                gs[min(i, k)] = gs[min(i, k)] + gs[max(i, k)] if k > i else gs[k] + g
                del gs[max(i, k)]
                mudou = True
                break
    # If the final word of a sentence would flash, move one adjacent
    # word from the previous group, without crossing a sentence boundary.
    # Preserve all measured word times and the existing duration limits.
    for i in range(1,len(gs)):
        g,prev=gs[i],gs[i-1]
        if g[0].get('frase_inicio') or g[-1]['e']-g[0]['s']>=dur_min or len(prev)<3 or len(g)>=maximo:continue
        if g[0]['s']-prev[-1]['e']>=pausa or g[-1]['e']-prev[-1]['s']>dur_max or prev[-2]['e']-prev[0]['s']<dur_min:continue
        gs[i]=[prev.pop()]+g
    out = [{'ini': max(0.,g[0]['s'] - .06), 'fim': g[-1]['e'] + .12, 'txt': ' '.join(x['w'] for x in g), 'n': len(g), 'i0': palavras.index(g[0])} for g in gs]
    for a_, b_ in zip(out, out[1:]):
        a_['fim'] = min(a_['fim'], b_['ini'])
    return out


def conferir(narracao: Path, wav: Path, maximo: int = 4) -> dict:
    meta = json.loads(Path(narracao).read_text())
    pal = meta['palavras'] if 'palavras' in meta else meta['words']
    return conferir_palavras(pal, mascara_fala(energia(wav)), maximo)

def conferir_palavras(pal, fala, maximo=4):
    # Same acceptance criteria for all alignment candidates; no threshold relaxation.
    if not pal or not len(fala) or not fala.any():
        raise ValueError('SINCRONIA-SEM-FALA')
    if any(not (0<=w['s']<w['e']<=len(fala)*PASSO+.05) for w in pal):
        raise ValueError('SINCRONIA-TEMPO-INVALIDO')
    marc = np.zeros_like(fala)
    for w in pal:
        marc[int(w['s'] / PASSO): int(w['e'] / PASSO) + 1] = True
    n = min(len(fala), len(marc))
    f, m = fala[:n].astype(float) - fala[:n].mean(), marc[:n].astype(float) - marc[:n].mean()
    lags = range(-50, 51)
    corr = [float((f[max(0, L):n + min(0, L)] * m[max(0, -L):n - max(0, L)]).sum()) for L in lags]
    atraso = (list(lags)[int(np.argmax(corr))]) * PASSO          # > 0: a voz vem DEPOIS das marcas
    fora = []
    for w in pal:
        a, b = int((w['s'] - .08) / PASSO), int((w['s'] + .2) / PASSO)
        if b > a and not fala[max(0, a):b].any():
            fora.append({'w': w['w'], 's': round(w['s'], 2)})
    sem_leg, i = [], 0
    while i < n:
        if fala[i] and not marc[max(0, i - 15): i + 15].any():
            j = i
            while j < n and fala[j] and not marc[max(0, j - 15): j + 15].any():
                j += 1
            if (j - i) * PASSO > .6:
                sem_leg.append([round(i * PASSO, 2), round(j * PASSO, 2)])
            i = j
        i += 1
    gs = grupos(pal, maximo)
    flashes = [g for g in gs if g['fim'] - g['ini'] < .3]
    ok = abs(atraso) <= .1 and len(fora) <= max(1, .03 * len(pal)) and not sem_leg and not flashes
    return {'ok': ok, 'atraso_s': round(atraso, 2), 'palavras': len(pal), 'palavras_sem_fala': fora[:12], 'n_palavras_sem_fala': len(fora),
            'fala_sem_legenda': sem_leg, 'grupos': len(gs), 'trocas_bruscas': [{'txt': g['txt'], 'dur': round(g['fim'] - g['ini'], 2)} for g in flashes]}


def alinhar_documental(palavras, wav, maximo=3):
    """Compare the original with the existing pause aligner, then a conservative
    local repair. No change to audio, words, or acceptance thresholds.
    Return the best *candidate*, never a false approval.
    """
    f=mascara_fala(energia(wav))
    base=[dict(w) for w in palavras]
    def avaliar(p):
        return conferir_palavras(p,f,maximo)
    orig=avaliar(base)
    if orig['ok']:return base,{'escolhido':'original','original':orig,'final':orig}
    candidatos=[('original',base,orig)]
    try:
        p=realinhar(base,wav)
        if all(a['w']==b['w'] and abs(a['s']-b['s'])<=.85 and abs(a['e']-b['e'])<=.85 for a,b in zip(base,p,strict=True)) and all(a['e']<=b['s']+.005 for a,b in zip(p,p[1:])):
            candidatos.append(('pausas_existente',p,avaliar(p)))
    except (ValueError,IndexError):pass
    # Only repair groups of consecutive words whose timestamps overlap an
    # actual quiet interval. Anchor the first word at the next measured speech
    # onset, while respecting neighbouring words and a bounded displacement.
    # No word identity can be inferred from energy alone: human review remains.
    p=[dict(w) for w in base]
    for a,b in pausas(f,.15):
        ids=[i for i,w in enumerate(p) if a-.02<=w['s']<b-.12]
        if not ids:continue
        first,last=ids[0],ids[-1]
        if ids!=list(range(first,last+1)):continue
        if b-p[first]['s']>.85:continue
        # E406 (natural-speed narration): after a sentence pause the measured
        # words can start early AND the first voiced word after the onset can
        # still be squeezed. Extend the run to the following words that start
        # just after the onset until there is room to place them (same bounded
        # displacement, same acceptance check below).
        fim=lambda k:p[k+1]['s'] if k+1<len(p) else len(f)*PASSO
        while fim(last)-b<.12*(last-first+1) and last+1<len(p) and p[last+1]['s']<b+.6:
            last+=1
        ids=list(range(first,last+1))
        limite=p[last+1]['s'] if last+1<len(p) else len(f)*PASSO
        if limite-b<.05*len(ids):continue
        old=[p[i] for i in ids]
        span=min(limite-b,max(.05*len(ids),old[-1]['e']-old[0]['s']))
        weights=[max(.05,w['e']-w['s']) for w in old]
        if first and p[first-1]['e']>b:continue
        cur=b;temp=[]
        for w,weight in zip(old,weights):
            end=cur+span*weight/sum(weights)
            temp.append({**w,'s':round(cur,3),'e':round(end,3)})
            cur=end
        if any(abs(x['s']-y['s'])>.85 or abs(x['e']-y['e'])>.85 for x,y in zip(old,temp)):continue
        for i,w in zip(ids,temp):p[i]=w
    try:
        if all(a['e']<=b['s']+.005 for a,b in zip(p,p[1:])):
            candidatos.append(('pausas_locais',p,avaliar(p)))
    except ValueError:pass
    def nota(row):
        r=row[2]
        return (not r['ok'],len(r['fala_sem_legenda']),r['n_palavras_sem_fala'],len(r['trocas_bruscas']),abs(r['atraso_s']))
    nome,words,final=min(candidatos,key=nota)
    return words,{'escolhido':nome,'original':orig,'final':final,'alternativas':{n:r for n,_,r in candidatos}}

if __name__ == '__main__':
    import sys
    print(json.dumps(conferir(Path(sys.argv[1]), Path(sys.argv[2])), ensure_ascii=False, indent=1))
,raw) and not re.fullmatch(r'(?:[A-Za-z]\.){2,}',raw):
                breaks.add(len(script))
        if script:breaks.add(len(script))
    measured=[norm(w['w']) for w in palavras]
    mapping={}
    for a,b,n in SequenceMatcher(None,script,measured,autojunk=False).get_matching_blocks():
        mapping.update({a+i:b+i for i in range(n)})
    out=[dict(w) for w in palavras]
    for i in breaks:
        if i<len(script) and i-1 in mapping and i in mapping and mapping[i]==mapping[i-1]+1:
            out[mapping[i]]['frase_inicio']=True
    # Explicit punctuation carried by the ASR is also trustworthy evidence.
    for i in range(1,len(out)):
        if re.search(r'[.!?]["”\')\]]* list[dict], maximo: int = 4, pausa: float = .25, dur_max: float = 1.6, dur_min: float = .35) -> list[dict]:
    """agrupamento da legenda (MESMA regra da Camada.tsx): quebra na pausa real, em 4 palavras ou 1,6 s; grupo curto
    demais (< 0,35 s, troca brusca) é fundido com o vizinho que ainda tem espaço"""
    gs, cur = [], []
    for w in palavras:
        if cur and (w['s'] - cur[-1]['e'] >= pausa or len(cur) >= maximo or w['e'] - cur[0]['s'] > dur_max):
            gs.append(cur); cur = []
        cur.append(w)
    if cur:
        gs.append(cur)
    mudou = True
    while mudou:
        mudou = False
        for i, g in enumerate(gs):
            if g[-1]['e'] - g[0]['s'] >= dur_min or len(gs) == 1:
                continue
            viz = [k for k in (i - 1, i + 1) if 0 <= k < len(gs) and len(gs[k]) + len(g) <= maximo + 1]
            viz = [k for k in viz if gs[max(i,k)][0]['s'] - gs[min(i,k)][-1]['e'] < pausa
                   and gs[max(i,k)][-1]['e'] - gs[min(i,k)][0]['s'] <= dur_max]
            if viz:
                k = min(viz, key=lambda k: abs((gs[k][0]['s'] if k > i else gs[k][-1]['e']) - (g[0]['s'] if k > i else g[-1]['e'])))
                gs[min(i, k)] = gs[min(i, k)] + gs[max(i, k)] if k > i else gs[k] + g
                del gs[max(i, k)]
                mudou = True
                break
    out = [{'ini': g[0]['s'] - .06, 'fim': g[-1]['e'] + .12, 'txt': ' '.join(x['w'] for x in g), 'n': len(g), 'i0': palavras.index(g[0])} for g in gs]
    for a_, b_ in zip(out, out[1:]):
        a_['fim'] = min(a_['fim'], b_['ini'])
    return out


def conferir(narracao: Path, wav: Path, maximo: int = 4) -> dict:
    meta = json.loads(Path(narracao).read_text())
    pal = meta['palavras'] if 'palavras' in meta else meta['words']
    return conferir_palavras(pal, mascara_fala(energia(wav)), maximo)

def conferir_palavras(pal, fala, maximo=4):
    # Same acceptance criteria for all alignment candidates; no threshold relaxation.
    if not pal or not len(fala) or not fala.any():
        raise ValueError('SINCRONIA-SEM-FALA')
    if any(not (0<=w['s']<w['e']<=len(fala)*PASSO+.05) for w in pal):
        raise ValueError('SINCRONIA-TEMPO-INVALIDO')
    marc = np.zeros_like(fala)
    for w in pal:
        marc[int(w['s'] / PASSO): int(w['e'] / PASSO) + 1] = True
    n = min(len(fala), len(marc))
    f, m = fala[:n].astype(float) - fala[:n].mean(), marc[:n].astype(float) - marc[:n].mean()
    lags = range(-50, 51)
    corr = [float((f[max(0, L):n + min(0, L)] * m[max(0, -L):n - max(0, L)]).sum()) for L in lags]
    atraso = (list(lags)[int(np.argmax(corr))]) * PASSO          # > 0: a voz vem DEPOIS das marcas
    fora = []
    for w in pal:
        a, b = int((w['s'] - .08) / PASSO), int((w['s'] + .2) / PASSO)
        if b > a and not fala[max(0, a):b].any():
            fora.append({'w': w['w'], 's': round(w['s'], 2)})
    sem_leg, i = [], 0
    while i < n:
        if fala[i] and not marc[max(0, i - 15): i + 15].any():
            j = i
            while j < n and fala[j] and not marc[max(0, j - 15): j + 15].any():
                j += 1
            if (j - i) * PASSO > .6:
                sem_leg.append([round(i * PASSO, 2), round(j * PASSO, 2)])
            i = j
        i += 1
    gs = grupos(pal, maximo)
    flashes = [g for g in gs if g['fim'] - g['ini'] < .3]
    ok = abs(atraso) <= .1 and len(fora) <= max(1, .03 * len(pal)) and not sem_leg and not flashes
    return {'ok': ok, 'atraso_s': round(atraso, 2), 'palavras': len(pal), 'palavras_sem_fala': fora[:12], 'n_palavras_sem_fala': len(fora),
            'fala_sem_legenda': sem_leg, 'grupos': len(gs), 'trocas_bruscas': [{'txt': g['txt'], 'dur': round(g['fim'] - g['ini'], 2)} for g in flashes]}


def alinhar_documental(palavras, wav, maximo=3):
    """Compare the original with the existing pause aligner, then a conservative
    local repair. No change to audio, words, or acceptance thresholds.
    Return the best *candidate*, never a false approval.
    """
    f=mascara_fala(energia(wav))
    base=[dict(w) for w in palavras]
    def avaliar(p):
        return conferir_palavras(p,f,maximo)
    orig=avaliar(base)
    if orig['ok']:return base,{'escolhido':'original','original':orig,'final':orig}
    candidatos=[('original',base,orig)]
    try:
        p=realinhar(base,wav)
        if all(a['w']==b['w'] and abs(a['s']-b['s'])<=.85 and abs(a['e']-b['e'])<=.85 for a,b in zip(base,p,strict=True)) and all(a['e']<=b['s']+.005 for a,b in zip(p,p[1:])):
            candidatos.append(('pausas_existente',p,avaliar(p)))
    except (ValueError,IndexError):pass
    # Only repair groups of consecutive words whose timestamps overlap an
    # actual quiet interval. Anchor the first word at the next measured speech
    # onset, while respecting neighbouring words and a bounded displacement.
    # No word identity can be inferred from energy alone: human review remains.
    p=[dict(w) for w in base]
    for a,b in pausas(f,.15):
        ids=[i for i,w in enumerate(p) if a-.02<=w['s']<b-.12]
        if not ids:continue
        first,last=ids[0],ids[-1]
        if ids!=list(range(first,last+1)):continue
        if b-p[first]['s']>.85:continue
        # E406 (natural-speed narration): after a sentence pause the measured
        # words can start early AND the first voiced word after the onset can
        # still be squeezed. Extend the run to the following words that start
        # just after the onset until there is room to place them (same bounded
        # displacement, same acceptance check below).
        fim=lambda k:p[k+1]['s'] if k+1<len(p) else len(f)*PASSO
        while fim(last)-b<.12*(last-first+1) and last+1<len(p) and p[last+1]['s']<b+.6:
            last+=1
        ids=list(range(first,last+1))
        limite=p[last+1]['s'] if last+1<len(p) else len(f)*PASSO
        if limite-b<.05*len(ids):continue
        old=[p[i] for i in ids]
        span=min(limite-b,max(.05*len(ids),old[-1]['e']-old[0]['s']))
        weights=[max(.05,w['e']-w['s']) for w in old]
        if first and p[first-1]['e']>b:continue
        cur=b;temp=[]
        for w,weight in zip(old,weights):
            end=cur+span*weight/sum(weights)
            temp.append({**w,'s':round(cur,3),'e':round(end,3)})
            cur=end
        if any(abs(x['s']-y['s'])>.85 or abs(x['e']-y['e'])>.85 for x,y in zip(old,temp)):continue
        for i,w in zip(ids,temp):p[i]=w
    try:
        if all(a['e']<=b['s']+.005 for a,b in zip(p,p[1:])):
            candidatos.append(('pausas_locais',p,avaliar(p)))
    except ValueError:pass
    def nota(row):
        r=row[2]
        return (not r['ok'],len(r['fala_sem_legenda']),r['n_palavras_sem_fala'],len(r['trocas_bruscas']),abs(r['atraso_s']))
    nome,words,final=min(candidatos,key=nota)
    return words,{'escolhido':nome,'original':orig,'final':final,'alternativas':{n:r for n,_,r in candidatos}}

if __name__ == '__main__':
    import sys
    print(json.dumps(conferir(Path(sys.argv[1]), Path(sys.argv[2])), ensure_ascii=False, indent=1))
,str(out[i-1]['w'])):
            out[i]['frase_inicio']=True
    return out


def grupos(palavras: list[dict], maximo: int = 4, pausa: float = .25, dur_max: float = 1.6, dur_min: float = .35) -> list[dict]:
    """agrupamento da legenda (MESMA regra da Camada.tsx): quebra na pausa real, em 4 palavras ou 1,6 s; grupo curto
    demais (< 0,35 s, troca brusca) é fundido com o vizinho que ainda tem espaço"""
    gs, cur = [], []
    for w in palavras:
        if cur and (w['s'] - cur[-1]['e'] >= pausa or len(cur) >= maximo or w['e'] - cur[0]['s'] > dur_max):
            gs.append(cur); cur = []
        cur.append(w)
    if cur:
        gs.append(cur)
    mudou = True
    while mudou:
        mudou = False
        for i, g in enumerate(gs):
            if g[-1]['e'] - g[0]['s'] >= dur_min or len(gs) == 1:
                continue
            viz = [k for k in (i - 1, i + 1) if 0 <= k < len(gs) and len(gs[k]) + len(g) <= maximo + 1]
            viz = [k for k in viz if gs[max(i,k)][0]['s'] - gs[min(i,k)][-1]['e'] < pausa
                   and gs[max(i,k)][-1]['e'] - gs[min(i,k)][0]['s'] <= dur_max]
            if viz:
                k = min(viz, key=lambda k: abs((gs[k][0]['s'] if k > i else gs[k][-1]['e']) - (g[0]['s'] if k > i else g[-1]['e'])))
                gs[min(i, k)] = gs[min(i, k)] + gs[max(i, k)] if k > i else gs[k] + g
                del gs[max(i, k)]
                mudou = True
                break
    out = [{'ini': g[0]['s'] - .06, 'fim': g[-1]['e'] + .12, 'txt': ' '.join(x['w'] for x in g), 'n': len(g), 'i0': palavras.index(g[0])} for g in gs]
    for a_, b_ in zip(out, out[1:]):
        a_['fim'] = min(a_['fim'], b_['ini'])
    return out


def conferir(narracao: Path, wav: Path, maximo: int = 4) -> dict:
    meta = json.loads(Path(narracao).read_text())
    pal = meta['palavras'] if 'palavras' in meta else meta['words']
    return conferir_palavras(pal, mascara_fala(energia(wav)), maximo)

def conferir_palavras(pal, fala, maximo=4):
    # Same acceptance criteria for all alignment candidates; no threshold relaxation.
    if not pal or not len(fala) or not fala.any():
        raise ValueError('SINCRONIA-SEM-FALA')
    if any(not (0<=w['s']<w['e']<=len(fala)*PASSO+.05) for w in pal):
        raise ValueError('SINCRONIA-TEMPO-INVALIDO')
    marc = np.zeros_like(fala)
    for w in pal:
        marc[int(w['s'] / PASSO): int(w['e'] / PASSO) + 1] = True
    n = min(len(fala), len(marc))
    f, m = fala[:n].astype(float) - fala[:n].mean(), marc[:n].astype(float) - marc[:n].mean()
    lags = range(-50, 51)
    corr = [float((f[max(0, L):n + min(0, L)] * m[max(0, -L):n - max(0, L)]).sum()) for L in lags]
    atraso = (list(lags)[int(np.argmax(corr))]) * PASSO          # > 0: a voz vem DEPOIS das marcas
    fora = []
    for w in pal:
        a, b = int((w['s'] - .08) / PASSO), int((w['s'] + .2) / PASSO)
        if b > a and not fala[max(0, a):b].any():
            fora.append({'w': w['w'], 's': round(w['s'], 2)})
    sem_leg, i = [], 0
    while i < n:
        if fala[i] and not marc[max(0, i - 15): i + 15].any():
            j = i
            while j < n and fala[j] and not marc[max(0, j - 15): j + 15].any():
                j += 1
            if (j - i) * PASSO > .6:
                sem_leg.append([round(i * PASSO, 2), round(j * PASSO, 2)])
            i = j
        i += 1
    gs = grupos(pal, maximo)
    flashes = [g for g in gs if g['fim'] - g['ini'] < .3]
    ok = abs(atraso) <= .1 and len(fora) <= max(1, .03 * len(pal)) and not sem_leg and not flashes
    return {'ok': ok, 'atraso_s': round(atraso, 2), 'palavras': len(pal), 'palavras_sem_fala': fora[:12], 'n_palavras_sem_fala': len(fora),
            'fala_sem_legenda': sem_leg, 'grupos': len(gs), 'trocas_bruscas': [{'txt': g['txt'], 'dur': round(g['fim'] - g['ini'], 2)} for g in flashes]}


def alinhar_documental(palavras, wav, maximo=3):
    """Compare the original with the existing pause aligner, then a conservative
    local repair. No change to audio, words, or acceptance thresholds.
    Return the best *candidate*, never a false approval.
    """
    f=mascara_fala(energia(wav))
    base=[dict(w) for w in palavras]
    def avaliar(p):
        return conferir_palavras(p,f,maximo)
    orig=avaliar(base)
    if orig['ok']:return base,{'escolhido':'original','original':orig,'final':orig}
    candidatos=[('original',base,orig)]
    try:
        p=realinhar(base,wav)
        if all(a['w']==b['w'] and abs(a['s']-b['s'])<=.85 and abs(a['e']-b['e'])<=.85 for a,b in zip(base,p,strict=True)) and all(a['e']<=b['s']+.005 for a,b in zip(p,p[1:])):
            candidatos.append(('pausas_existente',p,avaliar(p)))
    except (ValueError,IndexError):pass
    # Only repair groups of consecutive words whose timestamps overlap an
    # actual quiet interval. Anchor the first word at the next measured speech
    # onset, while respecting neighbouring words and a bounded displacement.
    # No word identity can be inferred from energy alone: human review remains.
    p=[dict(w) for w in base]
    for a,b in pausas(f,.15):
        ids=[i for i,w in enumerate(p) if a-.02<=w['s']<b-.12]
        if not ids:continue
        first,last=ids[0],ids[-1]
        if ids!=list(range(first,last+1)):continue
        if b-p[first]['s']>.85:continue
        # E406 (natural-speed narration): after a sentence pause the measured
        # words can start early AND the first voiced word after the onset can
        # still be squeezed. Extend the run to the following words that start
        # just after the onset until there is room to place them (same bounded
        # displacement, same acceptance check below).
        fim=lambda k:p[k+1]['s'] if k+1<len(p) else len(f)*PASSO
        while fim(last)-b<.12*(last-first+1) and last+1<len(p) and p[last+1]['s']<b+.6:
            last+=1
        ids=list(range(first,last+1))
        limite=p[last+1]['s'] if last+1<len(p) else len(f)*PASSO
        if limite-b<.05*len(ids):continue
        old=[p[i] for i in ids]
        span=min(limite-b,max(.05*len(ids),old[-1]['e']-old[0]['s']))
        weights=[max(.05,w['e']-w['s']) for w in old]
        if first and p[first-1]['e']>b:continue
        cur=b;temp=[]
        for w,weight in zip(old,weights):
            end=cur+span*weight/sum(weights)
            temp.append({**w,'s':round(cur,3),'e':round(end,3)})
            cur=end
        if any(abs(x['s']-y['s'])>.85 or abs(x['e']-y['e'])>.85 for x,y in zip(old,temp)):continue
        for i,w in zip(ids,temp):p[i]=w
    try:
        if all(a['e']<=b['s']+.005 for a,b in zip(p,p[1:])):
            candidatos.append(('pausas_locais',p,avaliar(p)))
    except ValueError:pass
    def nota(row):
        r=row[2]
        return (not r['ok'],len(r['fala_sem_legenda']),r['n_palavras_sem_fala'],len(r['trocas_bruscas']),abs(r['atraso_s']))
    nome,words,final=min(candidatos,key=nota)
    return words,{'escolhido':nome,'original':orig,'final':final,'alternativas':{n:r for n,_,r in candidatos}}

if __name__ == '__main__':
    import sys
    print(json.dumps(conferir(Path(sys.argv[1]), Path(sys.argv[2])), ensure_ascii=False, indent=1))
