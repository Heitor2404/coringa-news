"""CLI of the canonical route (P22, 3ª rodada).

    python -m scripts.rota_canonica_e405 real <stage_root> <etapa>          # workflow E254
    python -m scripts.rota_canonica_e405 offline <caso.json> <stage_root> [--cofre DIR] [--sem-render] [--ate ETAPA]
"""
import json
import sys

from src.v4 import rota_canonica_e405 as R


def main(a=None):
    a = list(sys.argv[1:] if a is None else a)
    if a[:1] == ['real'] and len(a) >= 3:
        transporte = None
        if '--cofre-tag' in a:
            from src.v4.checkpoint_incremental_e405 import TransporteCofre
            transporte = TransporteCofre(a[a.index('--cofre-tag') + 1])
        o = R.executar_real(a[1], a[2], transporte=transporte)
        if a[2] == 'render_fiscal' and any(n == 'render_fiscal' and st in ('EXECUTADA', 'REUTILIZADA') for n, st in o.execucoes):
            import os
            if os.getenv('GITHUB_OUTPUT'):
                with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf8') as f:
                    f.write('verificado=true\n')
    elif a[:1] == ['offline'] and len(a) >= 3:
        perfil = R.PerfilOffline(a[1], renderizar='--sem-render' not in a)
        o = R.executar(a[2], perfil, cofre=a[a.index('--cofre') + 1] if '--cofre' in a else None, ate=a[a.index('--ate') + 1] if '--ate' in a else None)
    else:
        raise SystemExit(__doc__)
    print(json.dumps({'execucoes': o.execucoes, 'autorizacao': o.aut}, ensure_ascii=False))


if __name__ == '__main__':
    main()
