"""E409 — inteligência narrativa: arco do roteiro (referências Neo/Vox/B1M).

Diagnóstico CONSULTIVO de um brief antes de qualquer aquisição: a estrutura que
retém em vídeos curtos documentais — gancho demonstrável, quebra de
expectativa, investigação, explicação/mecanismo, revelação progressiva,
consequência e fecho ligado ao início, quando apropriado. Não reescreve texto,
não reprova pauta sozinho (não é porta) e não inventa fato: aponta o que falta
para o editor/diretor decidir. Regras verificáveis e independentes de tema:

* GANCHO: a primeira unidade é central e de movimento (demonstrável em imagem);
* QUEBRA: alguma frase até ~40% do roteiro vira a expectativa ("Mas", "porém",
  "só que", pergunta, "não é"…);
* INVESTIGACAO: há pergunta explícita ou unidade de pista ("pista", "por quê",
  "como"…) antes do mecanismo;
* MECANISMO: alguma unidade central depois do gancho tem rota explicativa
  (complemento/ATLAS/cena de dados) ou é registro de movimento;
* REVELACAO: as unidades centrais não estão todas na primeira metade;
* CONSEQUENCIA: há frase de efeito/resultado na segunda metade;
* FECHO: a última frase retoma um termo-chave da primeira (circularidade).
"""
from __future__ import annotations

import re
import unicodedata

_QUEBRA = re.compile(r'^(mas|porém|porem|só que|so que|contudo|entretanto)\b|\bnão é\b|\bnao e\b|\?', re.I)
_INVEST = re.compile(r'\?|\b(pista|por que|por quê|como|o que explica|investiga)\b', re.I)
_CONSEQ = re.compile(r'\b(provoc|destru|causou|resultado|consequ|por isso|deixou|acabou|morreu|matou|desapareceu|pode não|não é possível|impede)', re.I)
_VAZIAS = set('a o as os um uma uns umas de da do das dos em no na nos nas e é que se por para com sem ao à mais muito muitos muitas foi era ser está são ele ela eles elas isso esse essa este esta tudo também ainda'.split())


def _norm(t):
    t = unicodedata.normalize('NFKD', t or '').encode('ascii', 'ignore').decode().lower()
    return re.findall(r'[a-z]{4,}', t)


def _chaves(t):
    return {w[:6] for w in _norm(t) if w not in _VAZIAS}


def diagnosticar(case):
    from src.v4.formatos import asset_first_e405 as AF
    u = AF.units(case);ks = list(u);n = len(ks)
    pol = case.get('editorial_asset_first') or {}
    core = list(pol.get('core_units') or []);motion = set(pol.get('motion_units') or [])
    comp = set((pol.get('complement_units') or {}).values())
    rot = {}
    rot['GANCHO'] = bool(ks) and ks[0] in core and ks[0] in motion
    lim = max(1, round(n * .4))
    rot['QUEBRA'] = any(_QUEBRA.search(u[k]['text'].strip()) for k in ks[1:lim + 1])
    rot['INVESTIGACAO'] = any(_INVEST.search(u[k]['text']) for k in ks[1:])
    rot['MECANISMO'] = any((k in comp or k in motion) for k in core[1:]) or any(k in comp for k in ks[1:])
    rot['REVELACAO'] = bool(core) and max(ks.index(k) for k in core) >= n // 2
    rot['CONSEQUENCIA'] = any(_CONSEQ.search(u[k]['text']) for k in ks[n // 2:])
    fato = lambda f: ' '.join(v['text'] for v in u.values() if v['fact'] == f)
    rot['FECHO_LIGADO'] = n > 2 and bool(_chaves(fato(u[ks[0]]['fact'])) & _chaves(fato(u[ks[-1]]['fact'])))
    faltam = [k for k, v in rot.items() if not v]
    sugestoes = {
        'GANCHO': 'abrir na unidade central filmada (movimento) — a imagem precisa provar a promessa no primeiro plano',
        'QUEBRA': 'inserir cedo uma virada verificada ("Mas…") que contradiga a expectativa criada pelo gancho',
        'INVESTIGACAO': 'formular a pergunta/pista antes do mecanismo para conduzir a atenção',
        'MECANISMO': 'garantir rota explicativa (ATLAS, cena de dados ou registro de movimento) para o porquê',
        'REVELACAO': 'distribuir revelações; não esgotar as unidades centrais na primeira metade',
        'CONSEQUENCIA': 'mostrar efeito concreto na segunda metade',
        'FECHO_LIGADO': 'retomar no fecho um elemento da abertura (quando a pauta permitir, sem forçar)'}
    return {'schema': 'coringa.e409.arco_narrativo.v1', 'publicar': False, 'consultivo': True, 'unidades': n,
            'papeis': rot, 'cobertura': round(sum(rot.values()) / len(rot), 3), 'faltam': faltam,
            'sugestoes': {k: sugestoes[k] for k in faltam}}
