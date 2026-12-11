"""E407: true context of the real subject replaces unnecessary literal
correspondence; observable actions of an agent still require a direct shot.
Responses modelled on the real estuary review of run 48346925426."""
import hashlib

from PIL import Image

from src.v4 import evidencia_contexto_e407 as CTX
from src.v4.formatos import asset_first_e405 as A, direcao_eventos as DE, revisao_documental as R

SHA = 'ab' * 32


def _need(mostrar, ev='estatica', papel='contexto'):
    return {'id': 'n1', 'necessidade': 'registro', 'fatos': ['f1'], 'sujeito': 'estuário', 'mostrar': mostrar,
            'evidencia_visual': ev, 'papel_visual': papel, 'exigir_evidencia_direta': True}


def test_frase_de_estado_aceita_contexto_e_acao_de_agente_nao():
    assert CTX.aceita_contexto(_need('Encontro real das águas | Frase factual: Onde o rio chega ao litoral, água doce e água salgada podem formar um estuário. | Exigir evidência direta.'))
    assert CTX.aceita_contexto(_need('x | Frase factual: Das 32 maiores cidades do mundo, 22 ficam em estuários. | y'))
    assert not CTX.aceita_contexto(_need('x | Frase factual: Uma baleia-jubarte pode saltar para fora da água e bater suas nadadeiras na superfície. | y'))
    assert not CTX.aceita_contexto(_need('x | Frase factual: Algumas jubartes soltam bolhas para concentrar os peixes. | y'))
    assert not CTX.aceita_contexto({**_need('mapa'), 'necessidade': 'territorio'})


def _foto(n, resposta):
    im = Image.new('RGB', (900, 700), (20, 90, 140))
    rev = R.revisar_foto({'expected_sha256': SHA}, im, n, lambda prompt, imgs: resposta)
    c = {'aquisicao': {'sha256': SHA}}
    return rev, R.decidir(n, c, rev, tipo='foto')


CONTEXTO = {'veredito': 'contexto', 'natureza_visual': 'registro_compativel', 'sujeito_visivel': True,
            'inspecao': 'Vista aérea de uma foz de rio encontrando o mar, com bancos de areia e embarcações.',
            'contexto_editorial': {'classe':'especifico','ganho':'Mostra a região de encontro entre o canal e o mar.',
                                  'limite':'Não demonstra a salinidade.'}}


def test_foto_do_sujeito_real_vira_contexto_verdadeiro_com_a_pergunta_registrada():
    n = _need('Mostrar canais conectados ao mar | Frase factual: Não é apenas uma linha separando o rio do oceano: existe uma região inteira de transição. | Exigir evidência direta.')
    prompts = []
    im = Image.new('RGB', (900, 700))
    R.revisar_foto({'expected_sha256': SHA}, im, n, lambda p, i: prompts.append(p) or CONTEXTO)
    assert 'sujeito_visivel' in prompts[0]
    rev, d = _foto(n, CONTEXTO)
    assert rev['aceita_contexto'] is True
    assert d['estado'] == 'PERTINENTE_PRIVADO' and d['grau_evidencia'] == 'contexto' and d['recusa_literal'] == 'SEM_PERTINENCIA'
    assert d['publicar'] is False and d['direitos_aprovados'] is False


def test_paisagem_generica_ilustracao_e_revisao_antiga_nao_viram_contexto():
    n = _need('x | Frase factual: Plantas e animais do estuário precisam se adaptar a condições variáveis. | y')
    assert _foto(n, {**CONTEXTO, 'sujeito_visivel': False})[1]['estado'] == 'INSUFICIENTE'
    assert _foto(n, {**CONTEXTO, 'natureza_visual': 'ilustracao'})[1]['estado'] == 'INSUFICIENTE'
    rev, _ = _foto(n, CONTEXTO)
    antiga = {k: v for k, v in rev.items() if k != 'aceita_contexto'}   # review made before E407
    assert R.decidir(n, {'aquisicao': {'sha256': SHA}}, antiga, tipo='foto')['estado'] == 'INSUFICIENTE'


def test_acao_observavel_de_agente_continua_exigindo_evidencia_direta():
    n = _need('x | Frase factual: Uma baleia-jubarte pode saltar para fora da água. | y', ev='movimento', papel='acao')
    rev, d = _foto(n, {**CONTEXTO, 'sujeito_visivel': True})
    assert 'aceita_contexto' not in rev and d['estado'] == 'INSUFICIENTE'


def _janela(n, resposta):
    frames = [Image.new('RGB', (64, 64), (i * 40, 80, 120)) for i in range(3)]
    pk = DE.pacote_observacao({'expected_sha256': SHA, 'duration_s': 20.0}, 2.0, 3.8, frames, fato_id='f1',
                              necessidade=n['mostrar'], aceita_contexto=CTX.aceita_contexto(n))
    resp = {**resposta, 'pontos': [{'indice': i, 'observacao': 'Vista aérea da foz com bancos de areia.', 'elementos': []} for i in range(3)]}
    q = DE.revisar_janela_visao(pk, frames, lambda p, i: resp, permitir_chamada=True, evidencia_visual=n['evidencia_visual'], exigir_evidencia_direta=True)
    q = {**q, 'sha256_origem': SHA, 'necessidade_id': n['id']}
    pk['revisao_assistida'] = q
    return pk, q


def test_janela_de_video_do_sujeito_real_e_contexto_para_frase_de_estado():
    n = _need('Encontro real das águas em uma foz | Frase factual: Onde o rio chega ao litoral, água doce e água salgada podem formar um estuário. | Exigir evidência direta.',
              ev='movimento', papel='acao')
    resp = {**CONTEXTO, 'mudanca_observada': False, 'indices_mudanca': [], 'descricao_mudanca': 'Sem mudança do encontro das águas.'}
    pk, q = _janela(n, resp)
    assert pk['aceita_contexto'] is True and q['aceita_contexto'] is True
    d = R.decidir(n, {'aquisicao': {'sha256': SHA}}, q, tipo='video')
    assert d['estado'] == 'PERTINENTE_PRIVADO' and d['grau_evidencia'] == 'contexto'
    sel = DE.candidato_revisado(pk, {'expected_sha256': SHA, 'duration_s': 20.0}, fato_id='f1')
    assert sel['estado'] == 'CANDIDATO_PERTINENTE' and sel['grau_evidencia'] == 'contexto'


def test_planejador_exige_plano_direto_para_acao_indispensavel():
    ch = {'v': {'kind': 'video', 'cap': 3.8, 'min': 1.4, 'grau_evidencia': 'contexto', 'need': {'evidencia_visual': 'movimento'}},
          'w': {'kind': 'video', 'cap': 3.8, 'min': 1.4, 'grau_evidencia': 'direta', 'need': {'evidencia_visual': 'movimento'}}}
    assert A.combinations(['v'], ch, 9, acao=True) is not None          # state sentence: context footage suffices
    assert A.combinations(['v'], ch, 9, acao='direta') is None          # observable action: needs a direct shot
    assert 'w' in A.combinations(['v', 'w'], ch, 15, acao='direta')[3]

def test_e408_contexto_sem_recibo_editorial_exige_revisao():
    n=_need('Mostrar a foz real')
    old={k:v for k,v in CONTEXTO.items() if k!='contexto_editorial'}
    d=_foto(n,old)[1]
    assert d['estado']=='INSUFICIENTE' and d['revisao_editorial_pendente']
    assert _foto(n,{**CONTEXTO,'contexto_editorial':{**CONTEXTO['contexto_editorial'],'classe':'generico'}})[1]['estado']=='INSUFICIENTE'
