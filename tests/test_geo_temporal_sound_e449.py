"""Source-clock and verified-marker SFX integration (no fabricated reviews)."""
from pathlib import Path

import numpy as np
import pytest

from scripts import geo_temporal_e448 as G
from scripts import geo_temporal_sound_e449 as T
from scripts import sound_design_e444 as S
from src.v4.formatos import geo_temporal_intake_e448 as I

ROOT = Path(__file__).resolve().parents[1]


def real_source(name):
    # The source descriptions reference archived real NASA data; constructing
    # a timeline from them for a unit test is not independent media review.
    src = G.read(ROOT/'benchmarks/e448'/f'{name}.json')
    tl = G.timeline(src, 'a'*64)
    rc = {'frames': tl['duration_s']*30, 'fps': 30}
    return src, tl, rc


def test_real_source_clock_events_sparse_legacy():
    for name, frame in [('ian', 30), ('california', 60)]:
        src, tl, rc = real_source(name)
        cues = T.source_cues(src, tl, rc)
        assert [(c['local_frame'], c['kind']) for c in cues] == [(frame, 'time')]
        assert cues[0]['source_time'] == tl['frames'][1]['time']
        assert cues[0]['source_sample_sha256'] == tl['frames'][1]['sha256']
        assert cues[0]['basis'] == 'SOURCE_CLOCK_LABEL_CHANGE'


def test_e449_real_marker_visible_and_geographic_binding(monkeypatch):
    src, tl, rc = real_source('ian')
    rc['profile'] = G.PROFILE_E449
    cues = T.source_cues(src, tl, rc)
    markers = [c for c in cues if c['kind'] == 'marker']
    expected = G.visible_marker_events(src, tl, profile=rc['profile'])
    assert markers, 'the real Ian landfall source marker should be visible'
    assert [(c['local_frame'], c['source_time'], c['marker_label']) for c in markers] == [
        (m['first_frame'], m['source_time'], m['marker_label'])
        for m in expected if T.MIN_LOCAL_FRAME <= m['first_frame'] <= rc['frames'] - T.TAIL_FRAMES
    ]
    assert all(c['basis'] == 'SOURCE_MARKER_VISIBLE' for c in markers)
    assert all(G.timestamp(c['source_time']) >= G.timestamp(src['markers'][0]['start_at']) for c in markers)
    # A malformed/unbound reveal cannot become a marker sound.
    monkeypatch.setattr(G, 'visible_marker_events', lambda *_a, **_k: [
        dict(first_frame=30, source_time=tl['frames'][1]['time'], marker_label='UNVERIFIED')
    ])
    with pytest.raises(ValueError, match='E449_SOUND_MARKER_SOURCE'):
        T.source_cues(src, tl, rc)


def test_no_sound_for_unchanged_visible_clock_or_opening_marker(monkeypatch):
    src = {'markers': [{'label':'reference','start_at':'2022-09-28T00:00:00Z'}]}
    frame = lambda t, i: {'time':t, 'sha256': 'a'*64, 'first_frame':i}
    tl = {'frames': [frame('2022-09-28T00:00:00Z',0),
                     frame('2022-09-28T00:00:01Z',30),
                     frame('2022-09-28T00:00:02Z',60)],
          'duration_s':4, 'fps':30}
    assert T.source_cues(src, tl, {'frames':120,'fps':30}) == []
    monkeypatch.setattr(G, 'visible_marker_events', lambda *_a, **_k: [
        dict(first_frame=0, source_time=tl['frames'][0]['time'], marker_label='reference')
    ])
    assert T.source_cues(src, tl, {
        'frames':120,'fps':30,'profile':G.PROFILE_E449
    }) == []


def bound_fixture(tmp_path, monkeypatch):
    """Synthetic envelope for exercising the real verification call seam;
    no independent review, actual render or commercial approval is asserted.
    """
    monkeypatch.chdir(tmp_path)
    root = Path('stage_documental/geotest')
    root.mkdir(parents=True)
    src, tl, rc = real_source('california')
    G.write(root/'source.json',src)
    G.write(root/'timeline.json',tl)
    G.write(root/'render.json',rc)
    (root/'mapa.mp4').write_bytes(b'TEST ONLY - not media')
    proof = {key:G.row(root/f,root) for key,f in [
        ('source','source.json'),('timeline','timeline.json'),
        ('render','render.json'),('output','mapa.mp4')]}
    proof['output'].update(fps=30,frames=240)
    G.write(root/'proof.json',proof)
    digest = proof['output']['sha256']
    shot = dict(id='test',type='animation_clip',start=1.05,end=9.05,
                asset='animation_e213/'+digest+'.mp4',
                animation_proof=dict(renderer=I.PREFIX+digest[:24],sha256=digest),
                animation_review={'geo_temporal_envelope':
                    {'kind':I.KIND,'publish':False,'proof':str(root/'proof.json'),
                     'proof_sha256':G.sha(root/'proof.json')}})
    props = dict(private_review_only=True,preview=True,
        documentary_contract_version='coringa.aderencia.e405.v1',
        documentary_caption_origin='PALAVRAS_MEDIDAS',
        scene_narration_asset='e202/'+'b'*64+'.wav',
        duracao=60.6,documentary_captions=[],shots=[shot])
    calls = []
    monkeypatch.setattr(I, 'verify_shot', lambda s: calls.append(s['id']))
    return root, shot, props, calls


def test_verified_shot_uses_exact_sequence_clock_and_voice_protection(tmp_path,monkeypatch):
    root, shot, props, calls = bound_fixture(tmp_path,monkeypatch)
    events,rejected = S.visual_events(props)
    assert calls == ['test'] and not rejected
    assert len(events) == 1 and events[0]['source'] == 'geo_temporal_source'
    assert events[0]['frame'] == 92  # Math.round(1.05*30) + 60, not caption/guess
    c = events[0]['temporal_event']
    assert c['local_frame']==60 and c['timeline_sha256']==G.sha(root/'timeline.json')
    assert c['package_proof_sha256']==G.sha(root/'proof.json')
    assert c['output_sha256']==shot['animation_proof']['sha256']
    samples = (.18*np.sin(np.arange(S.RATE*10)*2*np.pi*181/S.RATE)).astype(np.float32)
    mixed, receipt = S.mix_samples(samples, events)
    first_sample = 92*S.RATE//30
    assert receipt[0]['sample']==first_sample
    assert np.array_equal(mixed[:first_sample],samples[:first_sample])
    assert receipt[0]['effect_rms'] <= receipt[0]['voice_rms']*.08
    assert np.max(np.abs(mixed-samples)) <= .035
    high=np.full_like(samples,.95)
    assert np.array_equal(S.mix_samples(high,events)[0],high)


def test_refuses_changed_timeline_and_failed_review(tmp_path,monkeypatch):
    root,shot,p,_=bound_fixture(tmp_path,monkeypatch)
    (root/'timeline.json').write_bytes(b'{}')
    with pytest.raises(ValueError,match='E448_HASH'):
        S.visual_events(p)
    def deny(*a,**k):
        raise ValueError('E448-INDEPENDENT-REVIEW-REQUIRED')
    monkeypatch.setattr(I,'verify_shot',deny)
    with pytest.raises(ValueError,match='E448-INDEPENDENT-REVIEW-REQUIRED'):
        S.visual_events(p)


def test_generic_hints_or_spoken_words_do_not_make_temporal_events():
    p = dict(private_review_only=True,preview=True,
        documentary_contract_version='coringa.aderencia.e405.v1',
        documentary_caption_origin='PALAVRAS_MEDIDAS',
        scene_narration_asset='e202/'+'b'*64+'.wav',duracao=8.,
        documentary_captions=[dict(start=1.,end=1.4,words=[dict(w='tsunami'),dict(w='tempo')])],
        shots=[dict(id='n1',type='video',start=0.,end=8.,
                    geo_temporal_sound_cues=[dict(frame=60,kind='alert')])])
    assert S.visual_events(p)==([],[])
