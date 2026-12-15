"""E409 (Claude) — evidência de SUPERFÍCIE DIVISÍVEL: recorte contido na ROI revisada.

Problema (run 49417096678): fotos de paisagem de alta resolução com ROI revisada
cobrindo o quadro inteiro (ex.: vista aérea do planalto, 5184x3456, CC0) eram
exibidas inteiras em 9:16 (ocupação 37,5%) e corretamente recusadas pelo filtro
de 45%. O recorte existente (``propor_recorte_foto``) exige que a ROI CAIBA no
recorte — impossível quando a evidência é a paisagem toda.

Para referentes de superfície (terreno, relevo, planalto, montanhas, deserto,
mar, lago, nuvens…), a evidência é divisível: qualquer janela CONTIDA na região
revisada mostra o mesmo referente. Para objetos e relações (avião, asa,
aeroporto, cabine, pessoa, navio…) isso é falso — esses continuam no caminho
existente, sem alteração.

Regras (nenhum critério de qualidade é relaxado):
* a necessidade é classificada só pelo texto ``mostrar`` do brief (antes de
  "| Frase factual"), com léxico explícito; qualquer termo de objeto/relação
  veta a classificação;
* a janela 9:16 / 4:5 / 1:1 é a janela de ``object-fit: cover`` (sem zoom
  adicional, o renderizador não muda) e precisa caber INTEIRA na ROI revisada;
* ampliação máxima da fonte 1,25x (sem perda visível de nitidez);
* o vínculo SHA + ``revisao_id`` continua obrigatório; é candidato privado,
  pendente de revisão visual humana.
"""
from __future__ import annotations

import math
import re
import unicodedata

MAX_AMPLIACAO = 1.25
SUPERFICIE = ('paisagem', 'terreno', 'relevo', 'planalto', 'montanha', 'montanhas', 'montanhoso', 'montanhosa', 'cordilheira',
              'serra', 'vale', 'deserto', 'dunas', 'areia', 'mar', 'oceano', 'lago', 'rio', 'delta', 'geleira', 'gelo',
              'nuvens', 'nuvem', 'ceu', 'tempestade', 'floresta', 'campo', 'planicie', 'litoral', 'costa', 'superficie',
              'estepe', 'tundra', 'pantano', 'leito', 'cinzas', 'nevadas', 'nevado', 'neve')
OBJETO = ('aviao', 'avioes', 'aeronave', 'asa', 'janela', 'cabine', 'aeroporto', 'pista', 'terminal', 'piloto', 'tripulacao',
          'pessoa', 'pessoas', 'navio', 'navios', 'barco', 'barcos', 'carro', 'veiculo', 'predio', 'edificio', 'torre',
          'casa', 'cidade', 'vila', 'ponte', 'estrada', 'animal', 'rosto', 'placa', 'letreiro', 'instrumento', 'painel',
          'satelite', 'satelites', 'mapa', 'grafico', 'comparar', 'comparacao', 'antes', 'depois', 'contraste', 'detalhe')
# 'satélite' é ponto de vista (imagem de satélite), não objeto do quadro.
_VISTA_SATELITE = re.compile(r'\b(?:imagem|imagens|vista|vistas) (?:aereas? ou )?(?:(?:real|reais) )?de satelite\b|\b(?:imagem|imagens) aereas?\b')


def _norm(t):
    t = unicodedata.normalize('NFKD', t or '').encode('ascii', 'ignore').decode().lower()
    return t


def classificar(need) -> bool:
    """True when the need's visual referent is a divisible surface."""
    if not isinstance(need, dict) or need.get('necessidade') == 'lacuna_explicativa':
        return False
    if need.get('papel_visual') in ('comparacao', 'detalhe', 'mecanismo'):
        return False
    mostrar = _norm(str(need.get('mostrar') or '').split('|')[0])
    mostrar = _VISTA_SATELITE.sub(' ', mostrar)
    palavras = set(re.findall(r'[a-z]+', mostrar))
    if palavras & set(OBJETO):
        return False
    return bool(palavras & set(SUPERFICIE))


def recorte_contido(roi, dimensoes, *, alturas=(1920,1350,1080)):
    """Largest cover viewport (9:16 → 4:5 → 1:1) fully inside the reviewed
    ROI with source upscale <= MAX_AMPLIACAO. None when impossible."""
    b = (roi or {}).get('bbox')
    if not isinstance(b, list) or len(b) != 4 or any(type(x) not in (int, float) or not math.isfinite(x) for x in b):
        return None
    x0, y0, x1, y1 = b
    w, h = dimensoes
    if not (0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1) or min(w, h) < 600:
        return None
    for height in alturas:
        scale = max(1080 / w, height / h)
        if scale > MAX_AMPLIACAO + 1e-9:
            continue
        vw, vh = min(1., 1080 / (w * scale)), min(1., height / (h * scale))
        if vw > x1 - x0 + 1e-9 or vh > y1 - y0 + 1e-9:
            continue
        left = min(max(x0, (x0 + x1 - vw) / 2), x1 - vw)
        top = min(max(y0, (y0 + y1 - vh) / 2), y1 - vh)
        return {'height': height, 'position': [.5 if vw >= 1 else left / (1 - vw), .5 if vh >= 1 else top / (1 - vh)],
                'status': 'PRIVATE_CANDIDATE_REVIEW_PENDING', 'essential_screen': [0, 0, 1080, height],
                'modo': 'superficie_contida_e409', 'ampliacao': round(scale, 4)}
    return None


def recorte_video_contido(contrato, dimensoes, *, alturas=(1920,1350,1080)):
    """E409: same rule for a reviewed VIDEO window. The surface region is the
    reviewed region present at EVERY observed point (intersection of each
    point's single named surface/essential area); the cover window must fit inside
    it with upscale <= MAX_AMPLIACAO. Returns the compositor's framing strategy
    (one position per observed point) or None."""
    if not isinstance(contrato, dict) or contrato.get('modo') not in ('relacao_observada', 'roi_observada'):
        return None
    # An enclosing box of separate objects is NOT a reviewed surface.
    # Require one named region throughout the clip, or an explicit ROI.
    pontos = contrato.get('pontos')
    if not isinstance(pontos,list) or len(pontos)<2:
        return None
    caixas = []
    nomes = set()
    last = -1
    for pt in pontos:
        if not isinstance(pt,dict):
            return None
        at = pt.get('at')
        if type(at) not in (int,float) or not math.isfinite(at) or at<0 or at<=last:
            return None
        last=at
        if contrato['modo']=='relacao_observada':
            elems=pt.get('elementos')
            if not isinstance(elems,list) or len(elems)!=1 or not isinstance(elems[0],dict):
                return None
            nome=_norm(elems[0].get('nome') if isinstance(elems[0].get('nome'),str) else '')
            if not nome.strip():return None
            nomes.add(nome.strip())
            b=elems[0].get('bbox')
        else:
            b=pt.get('area_essencial')
        if not isinstance(b,list) or len(b)!=4 or any(type(v) not in (int,float) or not math.isfinite(v) for v in b):
            return None
        if not (0<=b[0]<b[2]<=1 and 0<=b[1]<b[3]<=1):return None
        caixas.append(b)
    if len(nomes)>1:return None
    inter = [max(b[0] for b in caixas), max(b[1] for b in caixas), min(b[2] for b in caixas), min(b[3] for b in caixas)]
    q = recorte_contido({'bbox': inter}, dimensoes, alturas=alturas)
    if not q:
        return None
    pos = [{'at': round(float(pt['at']), 4), 'position': [round(q['position'][0], 6), round(q['position'][1], 6)]} for pt in contrato['pontos']]
    out = {'layout': 'recorte_relacional_seguro', 'framing_positions': pos, 'modo': 'superficie_contida_e409', 'ampliacao': q['ampliacao'], 'roi_contida': inter}
    vp = {1350: '4:5', 1080: '1:1'}.get(q['height'])
    if vp:
        out['documentary_viewport'] = vp
    return out
