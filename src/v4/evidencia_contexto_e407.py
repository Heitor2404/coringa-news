"""E407 — true context evidence (eliminate unnecessary literal correspondence).

Run 48346925426 (estuário): 13 reviewed windows of a real estuary/river-mouth
aerial were rejected because the reviewer wanted to *see* "fresh and salt water
mixing" — an invisible process — and answered ``contexto``. A documentary shows
the real subject while the narration states the fact; that is not false.

Contract (theme independent, Portuguese narration):
- A need may accept TRUE CONTEXT unless its sentence states a specific
  observable behaviour of an agent (an animal jumping, a person building, an
  explosion): then a direct shot of that action is still required.
- True context = an authentic record (``registro_compativel`` or
  ``mosaico_observacional``) where the reviewer confirms the need's SUBJECT
  itself is visible (``sujeito_visivel: true``), not a generic landscape or a
  thematic association. The decision carries ``grau_evidencia='contexto'``.
- Nothing about rights changes: discovery/reference/use stay separate and the
  bridge still requires a compatible license and provenance for every shot.
"""
from __future__ import annotations

import re

# Observable behaviours of an agent that a film must show when it claims them.
# Verb stems (pt-BR) with common inflections; deliberately NOT states,
# definitions, quantities or invisible processes (formar, conter, ficar,
# depender, mudar, influenciar, armazenar, migrar, abrigar ...).
_ACAO = re.compile(r'\b(salt(a|am|ar|ou|aram|ando)|pul(a|am|ar|ou|ando)|bat(e|em|er|eu|endo)|nad(a|am|ar|ou|ando)|'
                   r'mergulh\w*|engol\w*|devor\w*|mastig\w*|aliment(a|am|ar)\s+(de|se)\b|ca[cç](a|am|ar|ando)\b|ataca\w*|atac(ar|ou)\b|'
                   r'vo(a|am|ar|ou|ando)\b|corr(e|em|er|eu|endo)\b|emerg\w*|ergu\w*|lan[cç](a|am|ar|ou)\b|solt(a|am|ar|ou)\b|'
                   r'empurr\w*|explod\w*|desab\w*|constr(oi|oem|ói|uir|uiu)\b|captur\w*|persegu\w*|escav\w*|mord(e|em|er|eu)\b|'
                   r'amament\w*|choc(a|am|ar)\b|p[oõ]e(m)?\s+ovos|bot(a|am|ar)\s+ovos|sopr(a|am|ar)\b|esguich\w*)', re.I)

PROMPT_FOTO = ('\nCampo adicional obrigatório sujeito_visivel: true somente se o próprio sujeito da necessidade '
               '(o lugar, objeto, ser vivo ou instalação nomeado em "sujeito"/"mostrar") aparece de fato na imagem, '
               'mesmo que o processo ou dado da frase não seja visível; false para paisagem genérica, outro lugar, '
               'outro objeto ou mera associação temática. Não decida identidade pelo título. Use veredito "contexto" '
               'quando o sujeito real aparece mas o detalhe pedido não é discernível.')
# E408: distinguish evidence of the actual narrated relation from a generic subject.
PROMPT_FOTO += (' Campo adicional contexto_editorial: {"classe":"especifico|generico|incerto",'
                '"ganho":"observacao concreta do que a imagem esclarece na frase factual",'
                '"limite":"o que a imagem NAO prova"}. Especifico somente se o referente preciso e a '
                'contribuicao para a afirmacao estao demonstrados; assunto genericamente relacionado, '
                'paisagem ou objeto intercambiavel sao generico. Nao deduza local, evento, movimento ou '
                'causa nao demonstrados. Se a frase exige comparar grandezas, mecanismo ou consequencia, '
                'o contexto por si so nao prova essa relacao.')
PROMPT_JANELA = PROMPT_FOTO.replace('na imagem', 'nos quadros')
PROMPT_PONTO_DE_VISTA = ('\nA procedência declara que a câmera estava a bordo de: {plataforma}. Não exija ver a plataforma '
                         'nos quadros; julgue se a VISTA a partir dela mostra o sujeito pedido. Não confirme a procedência pelos pixels.'
                         # E409: the E408 editorial field must not contradict this contract (run 48867792174
                         # classified an on-board Himalaya view "generico" only because no airplane was visible).
                         ' Em contexto_editorial, a ausência da plataforma nos quadros NÃO torna a vista genérica: julgue só se a '
                         'vista mostra o sujeito/local pedido.')

NATUREZAS_REGISTRO = ('registro_compativel', 'mosaico_observacional')


def texto_da_frase(n: dict) -> str:
    m = str(n.get('mostrar') or '')
    return m.split(' | Frase factual: ')[-1].split(' | ')[0] if ' | Frase factual: ' in m else m


def acao_indispensavel(texto: str) -> bool:
    return bool(_ACAO.search(str(texto or '')))


def ponto_de_vista(n: dict) -> dict | None:
    pov = n.get('ponto_de_vista')
    return pov if isinstance(pov, dict) and pov.get('termos_fonte') else None


def aceita_contexto(n: dict, texto: str | None = None) -> bool:
    """True context is admissible for this need (never for a map route or a
    sentence that states an agent's specific observable behaviour, unless the
    brief declares the footage is filmed FROM that agent: then the view is the
    behaviour, with provenance checked against the source text)."""
    if n.get('necessidade') in ('territorio', 'lacuna_explicativa') or n.get('papel_visual') == 'localizacao':
        return False
    if ponto_de_vista(n):
        return True
    return not acao_indispensavel(texto if texto is not None else texto_da_frase(n))


def procedencia_ponto_de_vista(n: dict, candidato: dict) -> bool:
    """The candidate's own source text (title/description/page) states the
    declared platform; pixels never establish where the camera was."""
    pov = ponto_de_vista(n)
    if not pov:
        return True
    txt = ' '.join(str(candidato.get(k) or '') for k in ('titulo', 'descricao', 'descricao_integral', 'categories', 'pagina', 'source_title')).casefold()
    tem = lambda termos: any(re.search(r'(?<!\w)' + re.escape(t.casefold()) + r'(?!\w)', txt) for t in termos)
    # optional place provenance: footage of ANOTHER mountain range never
    # illustrates the named one (run 48529278057: Alps clip for the Himalaya)
    return tem(pov['termos_fonte']) and (not pov.get('termos_local') or tem(pov['termos_local']))


def marcar(n: dict, texto: str | None = None) -> dict:
    """Set the flag in place (idempotent) and return the need."""
    if aceita_contexto(n, texto):
        n['aceita_contexto'] = True
    else:
        n.pop('aceita_contexto', None)
    return n


def contexto_verdadeiro(resposta: dict, natureza: str | None = None) -> bool:
    """The reviewer saw the real subject in an authentic record."""
    if not isinstance(resposta, dict):
        return False
    nat = natureza if natureza is not None else resposta.get('natureza_visual')
    return (resposta.get('veredito') in ('pertinente', 'contexto') and resposta.get('sujeito_visivel') is True
            and nat in NATUREZAS_REGISTRO)

def contexto_editorial_especifico(resposta: dict) -> bool:
    """An explicit reviewed contribution, not a keyword or an invented proof.
    Historical receipts lacking the new field are not silently upgraded."""
    if not contexto_verdadeiro(resposta):
        return False
    e=resposta.get('contexto_editorial')
    return (isinstance(e,dict) and e.get('classe')=='especifico'
            and isinstance(e.get('ganho'),str) and len(e['ganho'].strip())>=25
            and isinstance(e.get('limite'),str) and len(e['limite'].strip())>=12)


# Capitalised words that name a category, not a referent ("Mount Everest" names
# Everest; "Mount" alone names nothing). Lower-case query words never count.
_GENERICOS_NOME = frozenset('''mount monte lake lago river rio plateau planalto airport aeroporto city cidade
island ilha valley vale sea mar ocean oceano bay baia national park desert deserto glacier geleira volcano vulcao
north south east west the a an of from in on at to over view aerial footage photo photograph image video file
beautiful airplane plane aircraft flight window cabin'''.split())


def termos_referente(n: dict) -> list[str]:
    """Proper names that identify the referent of a need: declared place terms
    of a point of view, else capitalised non-generic words of its English
    queries (brief data already used for discovery; no new field)."""
    if isinstance(n.get('termos_referente'), list):
        return [str(t) for t in n['termos_referente'] if str(t).strip()]
    pov = n.get('ponto_de_vista') if isinstance(n.get('ponto_de_vista'), dict) else {}
    if pov.get('termos_local'):
        return [str(t) for t in pov['termos_local'] if str(t).strip()]
    out = []
    pesquisa = n.get('pesquisa') if isinstance(n.get('pesquisa'), dict) else {}
    for q in (n.get('consultas_en') or pesquisa.get('consultas_en') or []):
        for w in re.findall(r"[A-Z][\w'-]{3,}", str(q)):
            if w.casefold() not in _GENERICOS_NOME and w not in out:
                out.append(w)
    return out


def referente_na_procedencia(n: dict, candidato: dict) -> bool:
    termos = termos_referente(n)
    if not termos:
        return False
    txt = ' '.join(str(candidato.get(k) or '') for k in ('titulo', 'descricao', 'descricao_integral', 'categories', 'pagina', 'source_title')).casefold()
    return any(re.search(r'(?<!\w)' + re.escape(t.casefold()) + r'(?!\w)', txt) for t in termos)


def contexto_referente_comprovado(n: dict, candidato: dict, resposta: dict) -> bool:
    """E409: true context of the NAMED referent, identity from the source text.

    E408 rightly refuses interchangeable context (a San Jose suburb for "the
    crew must descend"). It also refused, as "generic", footage whose own source
    text names the very place of the sentence: "Mount Everest from a plane"
    ("no airplane is visible") and "Tibet Plateau ... aerial view" ("no altitude
    measurement") — run 48867792174 lost the hook f1:1 and the plateau support.
    Pixels never establish place (§831); the source text does, and the reviewer
    confirms the subject is visible. Requirements, all of them:
    - point-of-view needs: platform provenance AND declared place terms found
      in the source text (a platform alone names no referent, §840);
    - other needs: a referent name (proper names of the need's own queries)
      appears in the candidate's source text;
    - authentic record with the subject visible (``contexto_verdadeiro``);
    - the reviewer did not call the contribution ``incerto``.
    Explanatory units still need an independent non-context proof
    (asset_first E408) — this never proves a quantity, mechanism or cause.
    """
    # Point of view (§831): the platform provenance (and the place terms, when
    # declared) IS the referent; otherwise a named referent must be in the text.
    if ponto_de_vista(n):
        # A platform without a declared PLACE does not name a referent: an
        # on-board view of any suburb would pass (§840: "Saída segura" over San
        # Jose). Then the explicit specific editorial verdict (E408) decides.
        if not (n.get('ponto_de_vista') or {}).get('termos_local') or not procedencia_ponto_de_vista(n, candidato):
            return False
    elif not referente_na_procedencia(n, candidato):
        return False
    if not contexto_verdadeiro(resposta):
        return False
    e = resposta.get('contexto_editorial')
    return not (isinstance(e, dict) and e.get('classe') == 'incerto')


def contexto_admissivel(n: dict, candidato: dict, resposta: dict) -> str | None:
    """Single E408/E409 decision used by review and bridge: why this context
    receipt may support the sentence, or None."""
    if contexto_editorial_especifico(resposta):
        return 'CONTEXTO_EDITORIAL_ESPECIFICO'
    if contexto_referente_comprovado(n, candidato, resposta):
        return 'REFERENTE_NOMEADO_NA_PROCEDENCIA'
    return None
