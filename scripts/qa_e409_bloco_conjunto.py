"""Independently replay the exact reviewed Tibet checkpoint using the Claude
joint-measurement planner. No split, new voice, paid API or origin search.
"""
from scripts import qa_e409_laboratorio_integrado as L
from scripts import replay_lote_dirigido_e409 as R
if __name__=='__main__':L.main(extra=R.replay)
