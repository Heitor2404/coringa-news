"""Ponte para a memória de erros: roda os testes de acabamento da recuperação Wan."""
import unittest
from scripts.test_visual_recovery_jobs import Jobs


def _ok(name):
    r = unittest.TestResult(); Jobs(name).run(r)
    assert r.testsRun == 1 and r.wasSuccessful(), r.failures + r.errors


def test_fronteira_regenerada_sem_colagem(): _ok("test_regenerated_border_has_no_hard_paste_and_exact_core")


def test_tom_da_foto_e_salto_inicial(): _ok("test_photo_tone_is_restored_and_jump_dropped")
