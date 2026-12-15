import json
import sys

from .motor import executar


def documentos(pedidos):
    """Só resolve assunto -> documento (sem modelo, sem mídia): confere se o motor não trocou de assunto."""
    from src.v4.aquisicao_documental import Transporte

    from . import pesquisa as PQ
    for c in pedidos:
        w = PQ.Wikipedia(Transporte(max_http=40, max_bytes=30_000_000, max_wait=30, max_elapsed=120).get)
        try:
            r = PQ.resolver(PQ.interpretar(c), w)
            print('E411 DOCUMENTO', json.dumps({'pedido': c, 'principais': [a['titulo'] for a in r['principais']], 'relacionados': [a['titulo'] for a in r['relacionados']],
                                                'abertura': r['principais'][0]['texto'][:110]}, ensure_ascii=False), flush=True)
        except Exception as e:
            print('E411 DOCUMENTO', json.dumps({'pedido': c, 'erro': str(e)[:100]}, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    if len(sys.argv) == 3 and sys.argv[1] == '--documentos':
        documentos(json.load(open(sys.argv[2], encoding='utf8'))['comandos'])
        raise SystemExit(0)
    if len(sys.argv) != 3:
        raise SystemExit('uso: python -m src.v4.autonomia_e411 "Quero um vídeo sobre X" <saida>')
    r = executar(sys.argv[1], sys.argv[2])
    raise SystemExit(0 if r['estado'] in ('PLANO_EXECUTAVEL', 'BLOQUEADO') else 1)
