import hashlib,json,wave
import pytest
from src import voz,caixa
from src.v4 import orcamento_visao as O

def test_tts_rest_preserves_last_reservation_and_never_sends_unsupported_system(monkeypatch,tmp_path):
    arm=O.ArmazemLocal(tmp_path/'livro.json')
    monkeypatch.setenv('CORINGA_TTS_AUTORIZACAO','tts-e289-havai')
    monkeypatch.setenv('GEMINI_API_KEY','fake')
    monkeypatch.setenv('CORINGA_ORCAMENTO_TOKEN','fake')
    monkeypatch.setattr(O,'armazem_padrao',lambda _:arm)
    monkeypatch.setattr(caixa,'faturamento',lambda _: 'cota')
    O.abrir('tts-e289-havai',limite_logico=2,limite_operacoes=2,max_operacoes_por_chamada=1)
    t=O.reservar('tts-e289-havai','sintese-voz')
    O.liquidar('tts-e289-havai',t['id'],operacoes=1,ok=False,motivo='HTTP400')
    calls=[]
    def fake(modelo,pedido,voice,formato,sistema=None):
        calls.append((modelo,pedido,voice,formato,sistema))
        return b'\x01\x00'*24000
    monkeypatch.setattr(voz,'_rest_tts',fake)
    p=tmp_path/'gemini0.wav'
    voz._tts_autorizada('Somente roteiro','instrução recusada',p,'Charon')
    assert calls==[('gemini-3.8-flash-tts','Somente roteiro','Charon','antigo',None)]
    receipt=json.loads(p.with_suffix('.json').read_text())
    assert receipt['audio_sha256']==hashlib.sha256(p.read_bytes()).hexdigest()
    assert receipt['pedido_sha256']==hashlib.sha256(b'Somente roteiro').hexdigest()
    assert O.saldo('tts-e289-havai')['saldo_logico']==0
    with pytest.raises(O.SaldoEsgotado):
        voz._tts_autorizada('Somente roteiro',None,p,'Charon')
    assert len(calls)==1

def test_invalid_pcm_consumes_operation_and_never_produces_receipt(monkeypatch,tmp_path):
    arm=O.ArmazemLocal(tmp_path/'livro.json')
    monkeypatch.setenv('CORINGA_TTS_AUTORIZACAO','tts-test')
    monkeypatch.setenv('GEMINI_API_KEY','fake')
    monkeypatch.setenv('CORINGA_ORCAMENTO_TOKEN','fake')
    monkeypatch.setattr(O,'armazem_padrao',lambda _:arm)
    monkeypatch.setattr(caixa,'faturamento',lambda _: 'cota')
    monkeypatch.setattr(voz,'_rest_tts',lambda *a,**k:b'x')
    p=tmp_path/'gemini0.wav'
    with pytest.raises(ValueError,match='PCM'):
        voz._tts_autorizada('roteiro',None,p,'Charon')
    assert not p.exists() and not p.with_suffix('.json').exists()
    assert O.saldo('tts-test')['operacoes_consumidas']==1


def test_recover_exact_raw_voice_without_provider(monkeypatch,tmp_path):
    raw=tmp_path/'raw.wav'
    with wave.open(str(raw),'wb') as f:
        f.setnchannels(1);f.setsampwidth(2);f.setframerate(24000);f.writeframes(b'\x01\x00'*24000)
    pedido='Somente roteiro'
    r={'publicar':False,'modelo':'gemini-3.8-flash-tts','voz':'Charon','estilo_externo':False,
       'pedido_sha256':hashlib.sha256(pedido.encode()).hexdigest(),'audio_sha256':hashlib.sha256(raw.read_bytes()).hexdigest()}
    raw.with_suffix('.json').write_text(json.dumps(r))
    dst=tmp_path/'restaurada.wav'
    assert voz.recuperar_gravacao_gemini(raw,dst,pedido,'Charon')==dst
    assert dst.read_bytes()==raw.read_bytes()
    for text,voice in [('outro roteiro','Charon'),(pedido,'Kore')]:
        with pytest.raises(ValueError,match='VINCULO'):
            voz.recuperar_gravacao_gemini(raw,dst,text,voice)
    raw.write_bytes(raw.read_bytes()+b'x')
    with pytest.raises(ValueError,match='VINCULO'):
        voz.recuperar_gravacao_gemini(raw,dst,pedido,'Charon')


# P18 — resiliência sem trocar identidade vocal ----------------------------------
def _livre(monkeypatch,tmp_path,nome='tts-e405-p18'):
    arm=O.ArmazemLocal(tmp_path/'livro.json')
    monkeypatch.setenv('CORINGA_TTS_AUTORIZACAO',nome)
    monkeypatch.setenv('GEMINI_API_KEY','k1');monkeypatch.setenv('GEMINI_API_KEY_2','k2')
    monkeypatch.setenv('CORINGA_ORCAMENTO_TOKEN','fake');monkeypatch.setenv('CORINGA_SEM_COTA_DOCUMENTAL','1')
    monkeypatch.setattr(O,'armazem_padrao',lambda _:arm)
    monkeypatch.setattr(caixa,'faturamento',lambda _: 'cota')
    monkeypatch.setattr(O,'saldo',lambda n:{'politica':'CONTABILIZACAO_SEM_COTA'})
    ops=[]
    monkeypatch.setattr(O,'reservar',lambda n,f,**k:(ops.append('r'),{'id':str(len(ops))})[1])
    monkeypatch.setattr(O,'liquidar',lambda n,i,**k:ops.append(('l',k['ok'])) or {})
    return ops

def test_p18_sobrecarga_tenta_de_novo_com_mesma_voz_e_modelo(monkeypatch,tmp_path):
    ops=_livre(monkeypatch,tmp_path);calls=[];sleeps=[]
    def fake(modelo,pedido,voice,formato,sistema=None,chave=''):
        calls.append((modelo,voice,chave))
        if len(calls)==1:raise RuntimeError('503 UNAVAILABLE model overloaded')
        return b'\x01\x00'*24000
    monkeypatch.setattr(voz,'_rest_tts',fake)
    p=tmp_path/'g.wav'
    voz._tts_autorizada('roteiro',None,p,'Charon',dormir=sleeps.append)
    assert calls==[('gemini-3.8-flash-tts','Charon',''),('gemini-3.8-flash-tts','Charon','')]
    assert len(sleeps)==1 and sleeps[0]>0
    assert ops==['r',('l',False),'r',('l',True)]  # cada tentativa contabilizada
    r=json.loads(p.with_suffix('.json').read_text())
    assert r['modelo']=='gemini-3.8-flash-tts' and r['voz']=='Charon' and r['tentativas_anteriores'][0]['categoria']=='SOBRECARGA'

def test_p18_limite_diario_passa_para_segunda_chave_sem_trocar_voz(monkeypatch,tmp_path):
    _livre(monkeypatch,tmp_path);calls=[]
    def fake(modelo,pedido,voice,formato,sistema=None,chave=''):
        calls.append((modelo,voice,chave))
        if not chave:raise RuntimeError('429 RESOURCE_EXHAUSTED quotaId GenerateRequestsPerDayPerProject limit: 0')
        return b'\x01\x00'*24000
    monkeypatch.setattr(voz,'_rest_tts',fake)
    p=tmp_path/'g.wav'
    voz._tts_autorizada('roteiro',None,p,'Charon',dormir=lambda s:pytest.fail('sem espera em limite diario'))
    assert calls==[('gemini-3.8-flash-tts','Charon',''),('gemini-3.8-flash-tts','Charon','k2')]
    assert json.loads(p.with_suffix('.json').read_text())['chave_indice']==1

def test_p18_erro_de_formato_nao_insiste(monkeypatch,tmp_path):
    _livre(monkeypatch,tmp_path);calls=[]
    def fake(*a,**k):
        calls.append(1);raise RuntimeError('400 INVALID_ARGUMENT bad request')
    monkeypatch.setattr(voz,'_rest_tts',fake)
    with pytest.raises(RuntimeError,match='400'):
        voz._tts_autorizada('roteiro',None,tmp_path/'g.wav','Charon',dormir=lambda s:None)
    assert calls==[1]

def test_p18_tudo_indisponivel_falha_explicita_e_limitada(monkeypatch,tmp_path):
    ops=_livre(monkeypatch,tmp_path);calls=[]
    def fake(*a,**k):
        calls.append(1);raise RuntimeError('503 UNAVAILABLE')
    monkeypatch.setattr(voz,'_rest_tts',fake)
    with pytest.raises(RuntimeError,match='TTS-INDISPONIVEL'):
        voz._tts_autorizada('roteiro',None,tmp_path/'g.wav','Charon',dormir=lambda s:None)
    assert len(calls)==2*voz.MAX_TENTATIVAS_TTS_POR_CHAVE and ops.count('r')==len(calls)
