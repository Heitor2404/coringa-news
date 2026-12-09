from src.v4.formatos import legenda_sync as L

def words(text):
    return [{'w':w,'s':i*.29,'e':i*.29+.25} for i,w in enumerate(text.split())]

def test_sentence_boundary_even_without_audio_pause():
    p=words('A baleia sobe Ela respira na superfície')
    marked=L.marcar_fronteiras(p,['A baleia sobe. Ela respira na superfície.'])
    assert marked[3]['frase_inicio']
    assert [w['w'] for w in marked]==[w['w'] for w in p]
    assert [(w['s'],w['e']) for w in marked]==[(w['s'],w['e']) for w in p]
    assert all('sobe Ela' not in g['txt'] for g in L.grupos(marked,3))

def test_short_group_never_fuses_across_sentence():
    p=words('Subiu Ela respira na superfície')
    marked=L.marcar_fronteiras(p,['Subiu. Ela respira na superfície.'])
    assert L.grupos(marked,3)[0]['txt']=='Subiu'

def test_asr_mismatch_does_not_guess_boundary():
    p=words('A baleia sobe diferente respira')
    marked=L.marcar_fronteiras(p,['A baleia sobe. Ela respira.'])
    assert not any(w.get('frase_inicio') for w in marked)
