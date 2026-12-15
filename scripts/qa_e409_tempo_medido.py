"""Replay only the authenticated improvement with refined measured timing.
No origin media acquisition, no provider, no full film.
"""
import sys
from scripts import qa_e409_instalacao_real as M,qa_e409_laboratorio_integrado as L
from scripts import replay_lote_dirigido_e409 as R,refinar_duracoes_e409 as T

def extra(stage):
    recovered=R.replay(stage)
    changes=T.apply(stage)
    if not changes:raise ValueError('E409-PREFLIGHT-AND-RESTORED-MEASUREMENT-DIVERGED')
    return {**recovered,'measured_split':changes}

if __name__=='__main__':
    if sys.argv[1:]==['restore']:
        M.restore();L.restore_inputs(locator=True);R.restore()
    elif sys.argv[1:]==['plan']:L.main(extra=extra)
    else:raise SystemExit(2)
