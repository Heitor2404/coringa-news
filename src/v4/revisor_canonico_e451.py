"""E451 — ponte entre o modelo local e o contrato da revisão CANÔNICA. Só forma, nunca veredito.

Medido (runs 50410272741, 50425113798, 50428276981): 11 de 14 janelas de vídeo morreram sem julgamento, 9 por
E412-LOCAL-BATCH-SCOPE (duas ou três janelas num esquema que só aceitava uma) e as outras por resposta que a gramática
permitia e o validador sempre recusa. Aqui:
- a caixa é pedida em inteiros 0..1000, a escala nativa do modelo, e convertida para 0..1 no campo que o contrato quer assim;
- defeito de FORMA (caixa invertida, índice sem mudança...) ganha UMA repetição que cita o defeito; recusa semântica não
  é repetida, e o que continuar malformado segue como veio, para o validador canônico recusar;
- resposta guardada pelo conteúdo exato (modelo + pedido + quadros + esquema): nada é perguntado duas vezes.
"""
import copy, hashlib, json

VERSAO = 'e451-v2'
SUFIXO = ('\nResponda exclusivamente no formato JSON imposto. Frases curtas e concretas. Use null se incerto. '
          'Todas as caixas (bbox e bbox_xy) em inteiros de 0 a 1000 relativos à imagem inteira: esquerda < direita, topo < base. '
          'A caixa é justa ao componente pedido ou ao sujeito visível: não inclua céu, água ou margem que não façam parte dele.')


def _janelas(r):
    return [x['resposta'] for x in r['janelas']] if isinstance(r, dict) and 'janelas' in r else [r]


def _caixa_ruim(b):
    return b is not None and not (0 <= b['esquerda'] < b['direita'] <= 1000 and 0 <= b['topo'] < b['base'] <= 1000)


def defeitos(resposta):
    """Só o que é FORMA e o validador recusaria de qualquer jeito. Nada aqui olha se o veredito é bom ou ruim."""
    out = []
    for r in _janelas(resposta):
        e = r.get('evidencia_direta')
        if e and _caixa_ruim(e.get('bbox')):
            out.append('evidencia_direta.bbox invertida ou vazia')
        g = r.get('regiao_contextual')
        if g and _caixa_ruim(g.get('bbox')):
            out.append('regiao_contextual.bbox invertida ou vazia')
        for p in r.get('pontos') or []:
            if any(_caixa_ruim(x['bbox_xy']) for x in p['elementos']):
                out.append(f"pontos[{p['indice']}].elementos com caixa invertida ou vazia")
        if 'pontos' in r and r.get('mudanca_observada') is not bool(r.get('indices_mudanca')):
            out.append('mudanca_observada=true exige dois indices_mudanca; false exige lista vazia')
    return list(dict.fromkeys(out))


def converter(resposta):
    """bbox_xy 0..1000 -> 0..1 (contrato da janela). `bbox` com escala xy_0_1000 já é o contrato."""
    r = copy.deepcopy(resposta)
    for j in _janelas(r):
        for p in j.get('pontos') or []:
            for x in p['elementos']:
                x['bbox_xy'] = {k: round(v / 1000, 4) for k, v in x['bbox_xy'].items()}
    return r


def pedir(local, modelo, cache, prompt, imagens, *, contar=None):
    from scripts.e412_local_schema import response_schema
    esquema = response_schema(prompt, len(imagens))
    k = 'canonico:' + hashlib.sha256(json.dumps([VERSAO, modelo, prompt, esquema, [hashlib.sha256(i).hexdigest() for i in imagens]]).encode()).hexdigest()
    if k not in cache:
        tokens = 1100 * max(1, len(imagens) // 3) + 700
        # menos pixels para o modelo, mesma imagem inteira: as caixas são relativas (medido: 210 s por foto a 1280 px)
        from scripts.e426_modelo_local import reduzir
        try:
            vis = reduzir(imagens, 896 if len(imagens) == 1 else 640)
        except Exception:
            vis = list(imagens)
        r = local(vis, prompt + SUFIXO, esquema, max_tokens=tokens)
        d = defeitos(r)
        if d:
            r2 = local(vis, prompt + SUFIXO + '\nA resposta anterior tinha defeito de formato: ' + '; '.join(d[:4]) + '. Refaça a observação no formato certo.', esquema, max_tokens=tokens)
            r = r2 if len(defeitos(r2)) < len(d) else r
        cache[k] = {'resposta': r, 'defeitos': defeitos(r), 'repetida': bool(d)}
        if contar is not None:
            contar['chamadas'] = contar.get('chamadas', 0) + 1 + bool(d)
    elif contar is not None:
        contar['reusos'] = contar.get('reusos', 0) + 1
    return converter(cache[k]['resposta'])
