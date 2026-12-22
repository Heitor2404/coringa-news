import json,tempfile,unittest
from pathlib import Path
from src.v4.formatos.art_rejection_e446 import index,rejection,is_rejected,require_not_rejected
WAN='de5f98c29d8957ae891bc94701070e40c9809ce1cb52835c9e95062330b4bd5f'
MAP='5294e0faeb12d004d3283271ea9e4baeaed12438197c60719264b5ad5227b6ce'
SOURCE='e341bba65deafbf5857f7913af45cef74de2effe0e431323884e88f88574443b'

class TestArtRejection(unittest.TestCase):
    def test_owner_veto_binds_exact_original_and_received_preview(self):
        self.assertTrue(is_rejected(WAN))
        self.assertTrue(is_rejected(MAP))
        self.assertTrue(is_rejected('5539d82804dea8bff0b35ffd185486d7b81c346041affa7545793881556fc191'))
        self.assertTrue(is_rejected('feb323e7b29e19b755f0ff2cb7f956824ed3194eec16fa052a0a0419b9a2a245'))
        self.assertFalse(is_rejected(SOURCE))
        for v in (WAN,MAP):
            with self.assertRaisesRegex(ValueError,'E446_ART_REJECTED'):
                require_not_rejected(v)
        require_not_rejected(SOURCE)
    def test_invalid_registry_refuses_to_silently_accept(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'registry.json'
            with self.assertRaisesRegex(ValueError,'REGISTRY_INVALID'):index(path)
            path.write_text(json.dumps({'schema':'coringa.art.rejections.e446.v1','publish':False,'entries':[]}))
            with self.assertRaisesRegex(ValueError,'REGISTRY_INVALID'):index(path)
    def test_receive_recompression_not_reapprove_new_hash(self):
        self.assertEqual(rejection(WAN)['scope'],'GENERATED_MASTER_ONLY')
        self.assertIsNone(rejection('a'*64))

    def test_final_delivery_refuses_rejected_shot_even_in_different_film(self):
        from scripts.e415_delivery import rejected_art_in_props
        self.assertTrue(rejected_art_in_props({'shots':[{'type':'atlas_map','asset':'film_editorial/'+MAP+'.mp4'}]},'b'*64))
        self.assertTrue(rejected_art_in_props({'shots':[{'type':'video','asset':'film_editorial/'+SOURCE+'.mp4',
             'documentary_recovery_preview':{'sha256':WAN}}]},'b'*64))
        self.assertTrue(rejected_art_in_props({'shots':[]},MAP))
        self.assertFalse(rejected_art_in_props({'shots':[{'asset':'film_editorial/'+SOURCE+'.mp4'}]},'b'*64))
    def test_diagnostic_delivery_rejects_known_hash_before_probe(self):
        from scripts.e445_diagnostic_delivery import verify
        row={'publish':False,'commercial_approval':False,'scope':'DIAGNOSTIC_ONLY','status':'PRIVATE_TECHNICAL_PASS_PENDING_ART',
             'frames':150,'duration_s':5,'width':1080,'height':1920,'audio':False,'video_sha256':MAP}
        def never(*args,**kwargs):raise AssertionError('probe called for rejected clip')
        with self.assertRaisesRegex(ValueError,'E446_ART_REJECTED'):
            verify('unused',row,digest=lambda p:MAP,probe=never)
