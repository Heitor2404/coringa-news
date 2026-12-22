"""Curated exact-title hints, not factual or artistic acceptance.
Scope narrows search; the existing reviewed-window and rights gates decide.
"""
from .escala_cartografica_e409 import norm
import re
TITLE='File:Hydroelectric dam animation.ogv'
def titles(query):
    q=norm(query)
    if re.search(r'\b(hydroelectric|hydropower|hydro power|hidreletrica|pumped hydro|pumped storage|hydroelectricity)\b',q) and re.search(r'\b(turbine|generator|penstock|dam|turbina|gerador|barragem|water path|generation)\b',q):
        return [TITLE]
    return []
