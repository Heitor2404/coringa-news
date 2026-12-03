"""P16/P20 — checkpoints incrementais e quarentena de filmes reprovados."""
import json
import zipfile

import pytest
from PIL import Image

from scripts import quarentena_filme_e405 as Q
from scripts.validar_arquivo_documental import validar
from src.v3 import pacote_biblioteca as P
from src.v3.biblioteca import Biblioteca
from src.v4.checkpoint_incremental_e405 import Checkpoints, recuperar_indice


def _lib(tmp_path, n=2):
    b = Biblioteca(tmp_path / 'a.db', tmp_path / 'a')
    ids = []
    for i in range(n):
        f = tmp_path / f'f{i}.jpg'
        Image.new('RGB', (40 + i, 40), (i * 40, 10, 10)).save(f)
        ids.append(b.ingerir(f, {'titulo': f'x{i}', 'url': f'https://example.org/{i}.jpg'})['id'])
    return b, ids


def test_checkpoint_sobrevive_a_excecao_antes_do_relatorio(tmp_path):
    """Reproduz o incidente: exceção depois da inspeção, sem revisao.json."""
    lib, ids = _lib(tmp_path)
    out = tmp_path / 'out'
    ck = Checkpoints(lib, out)

    def inspecao_que_falha():
        ck.atualizar(ids[0])  # inspeção concluída e verificável
        raise RuntimeError('runner interrompido depois da primeira revisão')

    with pytest.raises(RuntimeError):
        inspecao_que_falha()
    assert not (out / 'revisao.json').exists()
    idx = recuperar_indice(out)
    assert [r['id'] for r in idx['validos']] == [ids[0]]
    # O pacote é aceito pelo validador do arquivamento (manifesto global presente).
    files = [out / 'manifesto-revisoes.jsonl', out / 'checkpoints' / (ids[0] + '.zip')]
    assert validar([str(f) for f in files]) == 1
    lib.fechar()


def test_checkpoint_so_refaz_quando_analises_mudam(tmp_path):
    lib, ids = _lib(tmp_path, 1)
    ck = Checkpoints(lib, tmp_path / 'out')
    r1 = ck.atualizar(ids[0])
    z = tmp_path / 'out' / 'checkpoints' / r1['arquivo']
    m1 = z.stat().st_mtime_ns
    assert ck.atualizar(ids[0]) == r1 and z.stat().st_mtime_ns == m1
    h = lib.obter(ids[0])['sha256']
    lib.gravar_analise(h, 'documental:' + 'a' * 64, {'publicar': False, 'direitos_aprovados': False, 'x': 1}, origem='teste')
    r2 = ck.atualizar(ids[0])
    assert r2['sha256'] != r1['sha256']
    with zipfile.ZipFile(z) as w:
        side = json.loads(w.read('analises-privadas.json'))
    assert ('documental:' + 'a' * 64) in side['por_sha'][h]
    lib.fechar()


def test_indice_com_zip_adulterado_nao_e_recuperado(tmp_path):
    lib, ids = _lib(tmp_path, 1)
    out = tmp_path / 'out'
    r = Checkpoints(lib, out).atualizar(ids[0])
    (out / 'checkpoints' / r['arquivo']).write_bytes(b'broken')
    assert recuperar_indice(out)['validos'] == []
    lib.fechar()


def test_quarentena_registra_motivos_e_bloqueia_entrega(tmp_path):
    root = tmp_path / 'e254'
    root.mkdir()
    (root / 'filme.mp4').write_bytes(b'\x00' * 2048)
    (root / 'qa.json').write_text(json.dumps({'adherence_status': 'PASS', 'audio_status': 'MEASURED_PASS', 'pixel_review_status': 'FAIL'}))
    (root / 'qa-pixels-finais.json').write_text(json.dumps({'status': 'FAIL', 'scenes': [{'id': 'n3', 'status': 'FAIL'}, {'id': 'n4', 'status': 'PASS'}]}))
    rec = Q.registrar(root)
    assert rec['estado'] == 'QUARENTENA_REPROVADO' and rec['publish'] is False and rec['delivery_as_approved'] is False
    assert rec['cenas_afetadas'] == ['n3'] and 'PIXEL_REVIEW_STATUS_FAIL' in rec['motivos']
    assert Q.bloqueia(root, P.sha(root / 'filme.mp4'))
    from scripts import documentario_telegram as DT
    with pytest.raises(ValueError, match='E405-ENTREGA-QUARENTENA'):
        DT.validar(root, canonical=True)


def test_workflow_preserva_checkpoints_e_quarentena_sem_revisao():
    import yaml
    wf = yaml.safe_load(open('.github/workflows/qa-documentario-integral-e254.yml'))
    steps = {s['name']: s for s in wf['jobs']['documentary']['steps'] if 'name' in s}
    arch = steps['Preservar relatorio original no cofre antes do espelho']
    assert arch['if'].startswith('${{ always()') and 'manifesto-revisoes.jsonl' in arch['run']
    q = steps['Quarentena privada de filme reprovado']
    assert "verificado != 'true'" in q['if'] and 'review-quarentena-e254-' in q['run']
    assert 'documentario_telegram' not in q['run']  # quarentena nunca entrega
