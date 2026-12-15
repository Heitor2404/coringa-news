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
          'mapa', 'grafico', 'comparar', 'comparacao', 'antes', 'depois', 'contraste', 'detalhe')
# 'satélite' é ponto de vista (imagem de satélite), não objeto do quadro.
_VISTA_SATELITE = re.compile(r'imagem (aerea ou )?de satelite|vista de satelite|imagem aerea')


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


def recorte_contido(roi, dimensoes):
    """Largest cover viewport (9:16 → 4:5 → 1:1) fully inside the reviewed
    ROI with source upscale <= MAX_AMPLIACAO. None when impossible."""
    b = (roi or {}).get('bbox')
    if not isinstance(b, list) or len(b) != 4 or any(type(x) not in (int, float) or not math.isfinite(x) for x in b):
        return None
    x0, y0, x1, y1 = b
    w, h = dimensoes
    if not (0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1) or min(w, h) < 600:
        return None
    for height in (1920, 1350, 1080):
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


def recorte_video_contido(contrato, dimensoes):
    """E409: same rule for a reviewed VIDEO window. The surface region is the
    reviewed region present at EVERY observed point (intersection of each
    point's union of elements/essential area); the cover window must fit inside
    it with upscale <= MAX_AMPLIACAO. Returns the compositor's framing strategy
    (one position per observed point) or None."""
    if not isinstance(contrato, dict) or contrato.get('modo') not in ('relacao_observada', 'roi_observada'):
        return None
    caixas = []
    for pt in contrato.get('pontos') or []:
        bs = [e.get('bbox') for e in pt.get('elementos') or []] if contrato['modo'] == 'relacao_observada' else [pt.get('area_essencial')]
        bs = [b for b in bs if isinstance(b, list) and len(b) == 4]
        if not bs:
            return None
        caixas.append([min(b[0] for b in bs), min(b[1] for b in bs), max(b[2] for b in bs), max(b[3] for b in bs)])
    if not caixas:
        return None
    inter = [max(b[0] for b in caixas), max(b[1] for b in caixas), min(b[2] for b in caixas), min(b[3] for b in caixas)]
    q = recorte_contido({'bbox': inter}, dimensoes)
    if not q:
        return None
    pos = [{'at': round(float(pt['at']), 4), 'position': [round(q['position'][0], 6), round(q['position'][1], 6)]} for pt in contrato['pontos']]
    out = {'layout': 'recorte_relacional_seguro', 'framing_positions': pos, 'modo': 'superficie_contida_e409', 'ampliacao': q['ampliacao']}
    vp = {1350: '4:5', 1080: '1:1'}.get(q['height'])
    if vp:
        out['documentary_viewport'] = vp
    return out
