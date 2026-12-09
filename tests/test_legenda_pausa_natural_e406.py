"""E406: with the natural-speed documentary voice (pauses between sentences),
words after a pause were measured starting inside it (real run 48270010985:
10/169 words 'sem fala', limit 3%). The existing local repair skipped them when
the next word also started before the onset. Same acceptance check."""
import numpy as np

from src.v4.formatos import legenda_sync as LS


def _cenario():
    P = LS.PASSO
    f = np.ones(int(14 / P), dtype=bool)
    f[int(9.58 / P):int(10.3 / P)] = False           # sentence pause measured in the audio
    words = []
    t = 0.05
    while t < 9.4:
        words.append({'w': 'PALAVRA', 's': round(t, 3), 'e': round(t + .3, 3)}); t += .31
    # measured as starting inside the pause (contiguous to the previous word)
    words += [{'w': 'NAS', 's': 9.567, 'e': 9.822}, {'w': 'ÁGUAS', 's': 9.822, 'e': 10.206},
              {'w': 'DE', 's': 10.206, 'e': 10.398}, {'w': 'ALIMENTAÇÃO', 's': 10.398, 'e': 11.228}]
    t = 11.228
    while t < 13.6:
        words.append({'w': 'PALAVRA', 's': round(t, 3), 'e': round(t + .3, 3)}); t += .31
    return words, f


def test_palavras_apos_pausa_sao_ancoradas_no_inicio_medido_da_fala(monkeypatch):
    words, f = _cenario()
    antes = LS.conferir_palavras(words, f, 3)
    assert antes['n_palavras_sem_fala'] >= 1
    monkeypatch.setattr(LS, 'energia', lambda wav: None)
    monkeypatch.setattr(LS, 'mascara_fala', lambda e: f)
    monkeypatch.setattr(LS, 'realinhar', lambda p, wav: (_ for _ in ()).throw(ValueError()))
    novas, rep = LS.alinhar_documental(words, 'x.wav', 3)
    depois = rep['final']
    assert depois['n_palavras_sem_fala'] < antes['n_palavras_sem_fala']
    nas = next(w for w in novas if w['w'] == 'NAS')
    assert abs(nas['s'] - 10.3) < .02 and [w['w'] for w in novas] == [w['w'] for w in words]
    assert all(a['e'] <= b['s'] + .005 for a, b in zip(novas, novas[1:]))
