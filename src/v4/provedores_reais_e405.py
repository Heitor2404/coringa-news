"""Real-provider adapters for the editorial director (P04/P15, NOAA).

They wrap the EXISTING acquisition code (galerias_oficiais_e356 for the NOAA
Ocean Exploration gallery, aquisicao_documental.Transporte for bytes) behind
the director's provider interface, and map every failure to the director's
classes. Network access is NOT available in the development session: the
NOAA route is validated here only through its integration contract (recorded
-style HTML served by an injected transport). It is not declared functional
against the real host.
"""
from __future__ import annotations

from pathlib import Path

from src.v4.diretor_editorial_e405 import FalhaProvedor

STATUS_REAL = {'noaa': 'CONTRATO_OFFLINE_VALIDADO_REDE_NAO_VALIDADA'}


def mapear_falha(exc) -> str:
    """Existing provider classification -> director failure class."""
    from src.v4 import provedores_e405 as PV
    msg = str(exc)
    if 'ORIGEM_NAO_AUTORIZADA' in msg or 'GALERIA_RESTRICAO' in msg or 'GALERIA_CREDITO' in msg:
        return 'DIREITOS_INSUFICIENTES'
    if 'GALERIA_PAGE' in msg:
        return 'METADADOS_INSUFICIENTES'
    cat = PV.classificar(exc)
    if cat in PV.TRANSITORIAS:
        return 'FALHA_TEMPORARIA'
    if cat in (PV.LIMITE_DIARIO, PV.BLOQUEIO_POLITICA, PV.CREDENCIAL):
        return 'LIMITE_PROVEDOR'
    if cat == PV.FORMATO:
        return 'ARQUIVO_INVALIDO'
    return 'FALHA_INTERNA'


class ProvedorGaleriaOficial:
    """NOAA / NIST official galleries: page lead -> individual receipt -> direct variant."""
    def __init__(self, provider='noaa', kind='video', *, transport=None, max_recibos=4):
        self.provider, self.kind, self.t, self.max = provider, kind, transport, max_recibos
        self.nome = provider + '_galeria'
        self.modalidades = (kind,)
        self.especialidades = ('acao_especifica', 'registro') if provider == 'noaa' else ('mecanismo',)
        self._recibos = {}

    def buscar(self, consulta):
        from src.v4 import galerias_oficiais_e356 as G
        try:
            leads = G.candidatos(consulta, self.provider, self.kind, transport=self.t)
        except Exception as e:  # noqa: BLE001 - classified, never swallowed
            raise FalhaProvedor(mapear_falha(e), self.nome) from e
        out = []
        for c in leads[:self.max]:
            try:
                r = G.receipt(c['pagina'], self.provider, self.kind, transport=self.t)
            except Exception as e:  # noqa: BLE001
                out.append({'id': c['pagina'], 'titulo': c['titulo'], 'descricao': c['descricao'], 'tipo': self.kind, 'pagina': c['pagina'],
                            'licenca': None, 'arquivo_disponivel': False, 'falha_recibo': mapear_falha(e)})
                continue
            v = sorted(r['variants'], key=lambda x: x['size'] or 10 ** 12)
            self._recibos[c['pagina']] = r
            out.append({'id': c['pagina'], 'titulo': c['titulo'], 'descricao': c['descricao'], 'tipo': self.kind, 'pagina': c['pagina'],
                        # US government work per the official policy page; recorded as declared, never as publication right
                        'licenca': 'Public domain' if v else None, 'autor': r['credit'], 'atribuicao': r['credit'],
                        'arquivo_disponivel': bool(v), 'url_variante': v[0]['url'] if v else None,
                        'extensao': Path(v[0]['url']).suffix if v else '.bin', 'recibo_status': r['status'], 'politica': r['policy']})
        return out

    def adquirir(self, ref, dst):
        from src.v4 import galerias_oficiais_e356 as G
        from src.v4.aquisicao_documental import Transporte
        if not ref.get('url_variante'):
            raise FalhaProvedor('REFERENCIA_SEM_ARQUIVO', ref['id'])
        t = self.t or Transporte(max_http=3, max_bytes=80_000_000, max_wait=60)
        try:
            t.get_file(ref['url_variante'], G.MEDIA[self.provider], 80_000_000, dst)
        except Exception as e:  # noqa: BLE001
            raise FalhaProvedor(mapear_falha(e), ref['id']) from e
        return Path(dst)
