"""E406: only pixel-approved native clips are reused, bound to the same obligation."""
import copy
import hashlib

import pytest

from src.v4 import reuso_nativos_e406 as NR


def _caso(tmp_path):
    clip = tmp_path / 'portrait.mp4'; clip.write_bytes(b'clip revisado')
    h = hashlib.sha256(clip.read_bytes()).hexdigest()
    packet = {'necessidade_id': 'dyn-exp-f4-1', 'acao': 'Explicar em esquema conceitual: subida', 'renderer': 'native_e405_' + h[:24], 'sha256': h,
              'local_source': str(clip), 'publicar': False}
    entry = {'status': 'CANDIDATO', 'reference_sha256': h, 'allowed_actions': [packet['acao']]}
    review = {'status': 'PASS', 'publish': False, 'sha256': h, 'need_id': packet['necessidade_id'], 'rules': {k: 'PASS' for k in NR.RULES}}
    return {'publish': False, 'entry': entry, 'packet': packet, 'visual_review': review}, packet, clip


def test_nativo_aprovado_e_reutilizado(tmp_path):
    proof, packet, clip = _caso(tmp_path)
    assert NR.validar_prova(proof, packet, clip)['reference_sha256'] == packet['sha256']


@pytest.mark.parametrize('mudar,erro', [
    (lambda p, k: p['visual_review'].update(status='FAIL'), 'NAO-APROVADA'),
    (lambda p, k: p['visual_review']['rules'].update(conceptual='FAIL'), 'REGRAS'),
    (lambda p, k: k.write_bytes(b'outro clip'), 'BYTES'),
    (lambda p, k: p['packet'].update(acao='outra frase'), 'VINCULO'),
])
def test_nativo_reprovado_alterado_ou_de_outra_obrigacao_nao_e_reutilizado(tmp_path, mudar, erro):
    proof, packet, clip = _caso(tmp_path)
    proof = copy.deepcopy(proof)
    mudar(proof, clip)
    with pytest.raises(ValueError, match=erro):
        NR.validar_prova(proof, packet, clip)
