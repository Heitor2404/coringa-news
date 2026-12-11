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
                         'nos quadros; julgue se a VISTA a partir dela mostra o sujeito pedido. Não confirme a procedência pelos pixels.')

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
    txt = ' '.join(str(candidato.get(k) or '') for k in ('titulo', 'descricao', 'pagina', 'source_title')).casefold()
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
