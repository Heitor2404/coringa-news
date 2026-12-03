"""P05 — memória persistente de observações de pixels (identidade estável, nunca aprovação)."""
from PIL import Image

from src.v3 import pacote_biblioteca as P
from src.v3.biblioteca import Biblioteca
from src.v4 import memoria_observacoes_e405 as M

SHA = 'a' * 64
ARGS = (SHA, [0.1, 2.0, 3.9], 3.8, (0, .5, .9))


def test_chave_estavel_e_independente_de_descricao_da_ia():
    k1 = M.chave(*ARGS, 'prompt do brief', ['m1'])
    assert k1 == M.chave(*ARGS, 'prompt do brief', ['m1'])
    assert k1 != M.chave(*ARGS, 'outro escopo factual', ['m1'])
    assert k1 != M.chave(*ARGS, 'prompt do brief', ['m2'])
    assert k1 != M.chave(SHA, [0.1, 2.0, 4.0], 3.8, (0, .5, .9), 'prompt do brief', ['m1'])
    assert k1.startswith('documental:') and len(k1) == len('documental:') + 64


def test_registro_reutilizavel_so_com_mesmos_bytes_e_janelas():
    r = M.registro(SHA, [0.1, 2.0, 3.9], 3.8, 10.0, 'p', ['m'], {'observations': []})
    assert r['aprovacao'] is False and r['credito_cobertura'] is False and r['publicar'] is False
    assert M.reutilizavel(r, SHA, [0.1, 2.0, 3.9], 10.0)
    assert not M.reutilizavel(r, 'b' * 64, [0.1, 2.0, 3.9], 10.0)
    assert not M.reutilizavel(r, SHA, [0.1, 2.0], 10.0)
    assert not M.reutilizavel({**r, 'aprovacao': True}, SHA, [0.1, 2.0, 3.9], 10.0)


def test_observacao_viaja_no_checkpoint_e_e_restaurada(tmp_path):
    b = Biblioteca(tmp_path / 'a.db', tmp_path / 'a')
    f = tmp_path / 'x.jpg'; Image.new('RGB', (20, 20)).save(f)
    rec = b.ingerir(f, {'titulo': 't'})
    k = M.chave(rec['sha256'], [0.0], 3.8, (0, .5, .9), 'p', ['m'])
    b.gravar_analise(rec['sha256'], k, M.registro(rec['sha256'], [0.0], 3.8, 10.0, 'p', ['m'], {'observations': []}), origem='teste')
    P.exportar(b, [rec['id']], tmp_path / 'pk', incluir_analises_privadas=True); b.fechar()
    c, rep = P.restaurar(tmp_path / 'pk', db=tmp_path / 'b.db', armazem=tmp_path / 'b', restaurar_analises_privadas=True)
    try:
        assert rep['analises_restauradas'] == 1
        assert M.reutilizavel(c.analise(rec['sha256'], k), rec['sha256'], [0.0], 10.0)
    finally:
        c.fechar()


def test_e247_consulta_memoria_antes_de_chamar_a_ia():
    src = open('scripts/qa_revisao_documental_e247.py', encoding='utf8').read()
    i, j = src.index('reutilizavel(old,meta'), src.index("response=ask(prompt,images)\n                lib.gravar_analise")
    assert i < j and 'if not PV.transitoria(exc):observation_failures.add(identity)' in src
