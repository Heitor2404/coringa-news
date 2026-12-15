import sys

from .motor import executar

if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit('uso: python -m src.v4.autonomia_e411 "Quero um vídeo sobre X" <saida>')
    r = executar(sys.argv[1], sys.argv[2])
    raise SystemExit(0 if r['estado'] in ('PLANO_EXECUTAVEL', 'BLOQUEADO') else 1)
