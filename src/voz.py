"""Narração com Edge TTS (grátis) + tempo de cada palavra para as legendas.

Cada cena é narrada separadamente; as falas são unidas com uma pausa curta.
Palavras marcadas com *asteriscos* no roteiro ficam amarelas na legenda.
"""
import time, asyncio, difflib, json, os, re, subprocess, unicodedata, wave
from pathlib import Path

VOZ = os.getenv('VOZ', 'pt-BR-AntonioNeural')
VELOCIDADE = os.getenv('VOZ_VELOCIDADE', '+10%')
TOM = os.getenv('VOZ_TOM', '+0Hz')          # ex.: -6Hz deixa a voz mais grave

# siglas que em português se LEEM como palavra (as outras a voz soletra, o que já está certo)
SIGLAS = {'PEC': 'péqui', 'PIX': 'píquis', 'ONU': 'ônu', 'OTAN': 'ótan', 'FIFA': 'fífa', 'NASA': 'nása',
          'IBAMA': 'ibâma', 'ENEM': 'enêm', 'SUS': 'sús', 'MEC': 'méqui', 'COP': 'cópi', 'BRICS': 'bríquis',
          'FUNAI': 'funái', 'PETROBRAS': 'petrobrás', 'ANVISA': 'anvísa', 'DETRAN': 'detrân', 'UNICEF': 'unicéfi',
          'OPEP': 'opépi', 'MERCOSUL': 'mercossúl', 'FIESP': 'fiéspi', 'SENAI': 'senái', 'SESC': 'séssi'}


def pronuncia(texto: str) -> str:
    texto = texto.replace('*', '')
    for sig, fala in SIGLAS.items():
        texto = re.sub(rf'\b{sig}s?\b', fala, texto)
    return texto
PAUSA = 0.28   # entre cenas
INICIO = 0.05  # a voz começa já no 1º quadro


def _norm(w: str) -> str:
    w = unicodedata.normalize('NFKD', w.lower())
    return re.sub(r'[^a-z0-9%]', '', ''.join(c for c in w if not unicodedata.combining(c)))


ESTILO_PADRAO = 'tom sério e confiante de apresentador de telejornal brasileiro, ritmo ágil, sem pausas longas'


def _rest_tts(modelo: str, texto: str, voz: str, formato: str, chave: str = '', sistema: str | None = None) -> bytes:
    """Chamada direta à API (sem a biblioteca), em dois formatos de configuração de voz: o antigo e o novo.
    sistema: instrução de tom FORA do texto falado (systemInstruction) — o que está em 'contents' é só o roteiro."""
    import base64, requests
    vc = {'prebuiltVoiceConfig': {'voiceName': voz}} if formato == 'antigo' else {'voice': voz}
    corpo = {'contents': [{'role': 'user', 'parts': [{'text': texto}]}],
             'generationConfig': {'responseModalities': ['AUDIO'], 'speechConfig': {'voiceConfig': vc}}}
    if sistema:
        corpo['systemInstruction'] = {'parts': [{'text': sistema}]}
    from . import caixa                          # trava (Plano Mestre §5)
    r = caixa.operar('gemini', 'tts', lambda: requests.post(
        f'https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent',
        headers={'x-goog-api-key': chave or os.getenv('GEMINI_API_KEY', '')}, json=corpo, timeout=300))
    if r.status_code >= 400:
        raise RuntimeError(f'{r.status_code} {r.text[:160]}')
    return base64.b64decode(r.json()['candidates'][0]['content']['parts'][0]['inlineData']['data'])


def pedido_tts(texto: str, estilo: str, separado: bool) -> tuple[str, str | None]:
    """(texto falado, instrução de sistema). separado=True (Coringa, 13/11): o texto falado é SÓ o roteiro e o tom vai
    como instrução de sistema — a voz não tem instrução nenhuma para ler em voz alta (no Panamá leu 13 palavras dela e
    8,9 s foram cortados). separado=False: o pedido antigo (instrução + linha + roteiro), mantido para o NTC."""
    if separado:
        return pronuncia(texto), f'Narração em português do Brasil: {_estilo(estilo)}.'
    return f'Narre em português do Brasil ({_estilo(estilo)}). Leia SOMENTE o texto abaixo da linha.\n---\n{pronuncia(texto)}', None


def gemini_tts(texto: str, wav: Path, voz: str = 'Charon', estilo: str = ESTILO_PADRAO, estilo_separado: bool = False):
    """Voz do Gemini. Tenta vários modelos e dois jeitos de chamar (a API muda de formato de vez em quando);
    em sobrecarga, espera e tenta de novo. Só desiste depois de tudo isso (aí entra a voz do Edge).
    estilo_separado: o tom vai como instrução de sistema; se o modelo recusar instrução de sistema (400), a mesma chamada
    é refeita só com o roteiro (sem tom) — nunca com a instrução dentro do texto falado."""
    from google.genai import types
    from .gemini import cliente
    pedido, sistema = pedido_tts(texto, estilo, estilo_separado)
    if os.getenv('CORINGA_TTS_AUTORIZACAO'):
        return _tts_autorizada(pedido,sistema,wav,voz)
    erros = []
    from . import gemini as _g
    for ch in range(max(1, len(_g.CHAVES))):          # 2ª chave do Gemini, se a cota da 1ª acabar
        _g._chave = ch
        for modelo in ('gemini-3.8-flash-tts', 'gemini-3.8-flash-lite-tts', 'gemini-3.1-flash-tts-preview', 'gemini-2.5-flash-preview-tts'):
            jeitos = [('sdk', None), ('rest', 'antigo'), ('rest', 'novo')]
            for jeito, formato in jeitos:
                sis = sistema
                for tentativa in range(3):
                    try:
                        if jeito == 'sdk':
                            r = cliente().models.generate_content(
                                model=modelo, contents=pedido,
                                config=types.GenerateContentConfig(
                                    response_modalities=['AUDIO'], system_instruction=sis,
                                    speech_config=types.SpeechConfig(voice_config=types.VoiceConfig(
                                        prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=voz)))))
                            pcm = r.candidates[0].content.parts[0].inline_data.data
                        else:
                            pcm = _rest_tts(modelo, pedido, voz, formato, _g.CHAVES[ch] if _g.CHAVES else '', sistema=sis)
                        with wave.open(str(wav), 'wb') as w:
                            w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(pcm)
                        print(f'  [voz] Gemini ok ({modelo}, {jeito}{"/" + formato if formato else ""})')
                        return wav
                    except Exception as e:
                        msg = str(e)
                        erros.append(f'{modelo}/{jeito}: {msg[:90]}')
                        if sis and ('400' in msg or 'INVALID_ARGUMENT' in msg) and tentativa < 2:
                            sis = None                           # modelo não aceita instrução de sistema: só o roteiro
                            continue
                        if ('503' in msg or 'UNAVAILABLE' in msg or '500' in msg) and tentativa < 2:
                            time.sleep(20 * (tentativa + 1))
                            continue
                        break
    print('  [voz] tentativas do Gemini:\n     ' + '\n     '.join(erros[-6:]))
    raise RuntimeError(erros[-1] if erros else 'sem resposta')


MODELO_TTS_AUTORIZADO='gemini-3.8-flash-tts'
MAX_TENTATIVAS_TTS_POR_CHAVE=2


def _tts_autorizada(pedido,sistema,wav,voz,*,dormir=None):
    """Bounded private free voice, using the existing persistent reservation
    mechanism with a separate namespace from every vision authorization.
    One HTTP operation per reservation (each attempt is accounted).

    P18: the approved identity is fixed — same model, same prebuilt voice,
    same request; only the *authorized key* and the moment of the attempt may
    change. Transient failures (overload, network, per-minute limit) retry
    with bounded backoff; daily limit or invalid credential moves to the next
    already-configured key; a format/request error stops immediately.
    """
    from . import caixa
    from .v4 import orcamento_visao as O
    from .v4 import provedores_e405 as PV
    import time
    dormir=dormir or time.sleep
    autorizacao=os.environ['CORINGA_TTS_AUTORIZACAO']
    if not re.fullmatch(r'tts-[a-z0-9-]{1,60}',autorizacao):
        raise ValueError('TTS-AUTORIZACAO')
    chaves=[(i,k) for i,k in enumerate((os.getenv('GEMINI_API_KEY'),os.getenv('GEMINI_API_KEY_2'))) if k]
    if caixa.faturamento('gemini')!='cota' or not os.getenv('GEMINI_API_KEY') or not os.getenv('CORINGA_ORCAMENTO_TOKEN'):
        raise RuntimeError('TTS-COTA-GRATUITA-OU-LIVRO-NAO-CONFIRMADOS')
    livre=os.getenv('CORINGA_SEM_COTA_DOCUMENTAL')=='1'
    if livre:
        if O.saldo(autorizacao).get('politica')!='CONTABILIZACAO_SEM_COTA':raise ValueError('TTS-POLITICA-LIVRO')
    else:
        O.abrir(autorizacao,limite_logico=2,limite_operacoes=2,max_operacoes_por_chamada=1)
        chaves=chaves[:1]  # legacy capped books keep their single-attempt contract
    tentativas=[];ultimo=None
    for indice,chave in chaves:
        for tentativa in range(MAX_TENTATIVAS_TTS_POR_CHAVE if livre else 1):
            ticket=O.reservar(autorizacao,'sintese-voz',limite_finalidade=None if livre else 2)
            ok=False;motivo=None
            try:
                # This REST model has already rejected systemInstruction (400).
                # Preserve the established legacy fallback: only the actual spoken script.
                # Never inject the style prompt into contents, nor spend a trial on it.
                pcm=_rest_tts(MODELO_TTS_AUTORIZADO,pedido,voz,'antigo',sistema=None,**({'chave':chave} if indice else {}))
                if not isinstance(pcm,bytes) or len(pcm)<48000 or len(pcm)%2:
                    raise ValueError('TTS-PCM-INVALIDO')
                with wave.open(str(wav),'wb') as f:
                    f.setnchannels(1);f.setsampwidth(2);f.setframerate(24000);f.writeframes(pcm)
                ok=True
                import hashlib
                # Bind the raw recording before transcription or rendering can fail.
                receipt={'publicar':False,'modelo':MODELO_TTS_AUTORIZADO,'voz':voz,
                         'pedido_sha256':hashlib.sha256(pedido.encode()).hexdigest(),
                         'audio_sha256':hashlib.sha256(Path(wav).read_bytes()).hexdigest(),
                         'autorizacao':autorizacao,'estilo_externo':False,
                         'chave_indice':indice,'tentativas_anteriores':tentativas}
                Path(wav).with_suffix('.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2),encoding='utf8')
                print('TTS autorizada: uma operação na cota configurada',flush=True)
                return wav
            except Exception as ex:
                ultimo=ex
                motivo=type(ex).__name__+': '+str(ex)[:160] if isinstance(ex,(ValueError,RuntimeError)) else type(ex).__name__
                cat=PV.classificar(ex)
                tentativas.append({'chave_indice':indice,'tentativa':tentativa,'categoria':cat})
                if cat in (PV.FORMATO,PV.BLOQUEIO_POLITICA,PV.INTERNA):raise
                if cat in PV.ESGOTA_CHAVE or cat==PV.MODELO_INDISPONIVEL:break
                if tentativa+1<(MAX_TENTATIVAS_TTS_POR_CHAVE if livre else 1):dormir(PV.espera_s(tentativa,cat,PV.espera_sugerida(ex)))
            finally:
                print('TTS saldo',O.liquidar(autorizacao,ticket['id'],operacoes=1,ok=ok,motivo=motivo),flush=True)
    raise RuntimeError('TTS-INDISPONIVEL '+json.dumps(tentativas)) from ultimo


def _estilo(e: str) -> str:
    """Aceita tanto o estilo curto quanto o antigo 'Leia em português...:' do config.json."""
    e = re.sub(r'^\s*(leia|diga|fale)\s+em\s+portugu[eê]s\s+do\s+brasil,?\s*(com\s+)?', '', e.strip(), flags=re.I)
    return e.rstrip(': ').strip() or ESTILO_PADRAO


def destaques(texto: str) -> set[str]:
    out = set()
    for trecho in re.findall(r'\*(.+?)\*', texto):
        out |= {_norm(w) for w in trecho.split() if _norm(w)}
    return out


async def _edge(texto: str, mp3: Path, voz: str | None = None, tom: str | None = None, vel: str | None = None):
    import edge_tts
    com = edge_tts.Communicate(texto, voz or VOZ, rate=vel or VELOCIDADE, pitch=tom or TOM, boundary='WordBoundary')
    palavras = []
    with open(mp3, 'wb') as f:
        async for ch in com.stream():
            if ch['type'] == 'audio':
                f.write(ch['data'])
            elif ch['type'] == 'WordBoundary':
                ini = ch['offset'] / 1e7
                palavras.append({'w': ch['text'], 'start': ini, 'end': ini + ch['duration'] / 1e7})
    return palavras


def _duracao(arq: Path) -> float:
    r = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(arq)],
                       capture_output=True, text=True, check=True)
    return float(r.stdout.strip())


def _estimar(texto: str, dur: float):
    """Usado só no modo de teste offline: espalha as palavras pela duração do áudio."""
    ws = texto.split()
    pesos = [len(w) + 2 + (6 if re.search(r'[.!?:]$', w) else 3 if w.endswith(',') else 0) for w in ws]
    tot, acc, out = sum(pesos), 0, []
    for w, p in zip(ws, pesos):
        a = 0.05 + (dur - 0.2) * acc / tot; acc += p
        out.append({'w': w.strip('.,:;!?'), 'start': a, 'end': 0.05 + (dur - 0.2) * acc / tot - 0.05})
    return out


def _piper(texto: str, wav: Path):
    import sys
    subprocess.run([sys.executable, '-m', 'piper', '-m', os.environ['PIPER_MODEL'], '-f', str(wav), '--length-scale', '0.85'],
                   input=texto.encode(), check=True, capture_output=True)


_ESP = '[ \u00a0\u202f\u2009]'


def numeros_juntos(t: str) -> str:
    """Número nunca se parte na legenda: '3 000' → '3.000' (o modelo às vezes escreve milhar com espaço, padrão francês)
    e '20 %' / '50 °C' → '20%' / '50°C' (antes saía 'CERCA DE 3' numa legenda e '000 HABITANTES' na outra)."""
    t = re.sub(rf'(?<![\d.,])(\d{{1,3}}){_ESP}(\d{{3}})(?![\d])', r'\1.\2', t)
    t = re.sub(rf'(?<![\d.,])(\d{{1,3}}\.\d{{3}}){_ESP}(\d{{3}})(?![\d])', r'\1.\2', t)    # 1 000 000
    return re.sub(rf'(\d){_ESP}+(%|°)', r'\1\2', t)


def alinhar(pal: list[dict], texto: str) -> list[dict]:
    """A voz pode ler uma versão 'falada' (ex.: 'Píquéquis'). Aqui trocamos pelas palavras do texto
    escrito, mantendo os tempos da voz, para a legenda mostrar a grafia certa."""
    exib = [w for w in numeros_juntos(texto.replace('*', '')).split() if _norm(w)]
    if not pal:
        return []
    A, B = [_norm(p['w']) for p in pal], [_norm(w) for w in exib]
    out = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, A, B, autojunk=False).get_opcodes():
        if j1 == j2:
            continue                                   # palavra só da versão falada
        if i1 == i2:                                   # palavra só do texto escrito: encaixa no tempo vizinho
            ref = pal[min(i1, len(pal) - 1)]
            t = out[-1]['end'] if out else ref['start']
            for w in exib[j1:j2]:
                out.append({'w': w, 'start': t, 'end': t + 0.05})
            continue
        a, b = pal[i1]['start'], pal[i2 - 1]['end']
        pesos = [len(w) + 1 for w in exib[j1:j2]]
        tot, acc = sum(pesos), 0
        for w, pw in zip(exib[j1:j2], pesos):
            ini = a + (b - a) * acc / tot; acc += pw
            out.append({'w': w, 'start': ini, 'end': a + (b - a) * acc / tot})
    for o in out:
        o['raw'] = o['w']
        o['w'] = o['w'].strip('.,:;"“”()')
    return out


# palavras que não podem terminar um bloco de legenda ("ATÉ", "DO WADI EL", "OS" sozinhos)
FRACAS = set('''a o as os um uma uns umas de da do das dos em no na nos nas num numa por pelo pela pelos pelas pra pro
para com sem sob sobre entre e ou mas que se ao aos à às como até mais muito muita seu sua seus suas meu minha
este esta esse essa isso isto aquele aquela cada outro outra quase tão já não nem quando onde qual quem'''.split())
MAX_PAL, MAX_CAR = 4, 24
_FRACAS_N = {_norm(x) for x in FRACAS}


def _fraca(p) -> bool:
    return _norm(p['w']) in _FRACAS_N



def legendas(palavras, hl: set[str]):
    """Blocos de 2 a 4 palavras, cortando onde a fala respira (pontuação ou pausa).
    Nunca termina em artigo/preposição e evita bloco de 1 palavra só."""
    if not palavras:
        return []
    # 1) trechos: corte duro em pontuação ou pausa longa
    trechos, cur = [], []
    for i, p in enumerate(palavras):
        cur.append(p)
        prox = palavras[i + 1] if i + 1 < len(palavras) else None
        raw = p.get('raw', p['w'])
        if prox is None or re.search(r'[.!?:;,]$', raw) or prox['start'] - p['end'] > 0.35:
            trechos.append(cur); cur = []
    # 2) dentro de cada trecho, blocos equilibrados de até 4 palavras / 24 letras
    car = lambda x: sum(len(y['w']) + 1 for y in x)
    grupos = []
    for t in trechos:
        n = len(t)
        k = max(1, -(-n // MAX_PAL), -(-car(t) // (MAX_CAR + 1)))
        alvo = n / k
        g = []

        def fecha(g):
            leva = []
            while len(g) > 1 and _fraca(g[-1]):         # palavra fraca vai para o começo do próximo bloco
                leva.insert(0, g.pop())
            grupos.append(g)
            return leva
        for j, p in enumerate(t):
            if g and (len(g) >= MAX_PAL or car(g + [p]) > MAX_CAR + 2):   # não cabe: fecha antes de pôr a palavra
                g = fecha(g)
            g.append(p)
            resta = n - j - 1
            if resta >= 2 and len(g) >= alvo - 0.01:
                g = fecha(g)
        if g:
            grupos.append(g)
    # 3) bloco de 1 palavra junta com o vizinho do mesmo trecho, se couber
    fim_trecho = {id(t[-1]) for t in trechos if re.search(r'[.!?:;]$', t[-1].get('raw', t[-1]['w']))}   # fim de frase
    i = 0
    while i < len(grupos):
        g = grupos[i]
        if len(g) == 1 and len(grupos) > 1:
            ant = grupos[i - 1] if i > 0 and id(grupos[i - 1][-1]) not in fim_trecho else None
            pos = grupos[i + 1] if i + 1 < len(grupos) and id(g[-1]) not in fim_trecho else None
            if pos and car(g + pos) <= MAX_CAR + 6:
                grupos[i:i + 2] = [g + pos]; continue
            if ant and car(ant + g) <= MAX_CAR + 6:
                grupos[i - 1:i + 1] = [ant + g]; i -= 1; continue
        i += 1
    i = 0
    while i < len(grupos) - 1:                              # "UM CHIP" + "DE SUPERCOMPUTADOR" = um bloco só
        a, b = grupos[i], grupos[i + 1]
        if (len(a) <= 2 or len(b) <= 2) and len(a) + len(b) <= 5 and car(a + b) <= MAX_CAR + 6 \
                and id(a[-1]) not in fim_trecho and b[0]['start'] - a[-1]['end'] <= 0.35:
            grupos[i:i + 2] = [a + b]; continue
        i += 1
    blocos = []
    for k, g in enumerate(grupos):
        prox = grupos[k + 1][0] if k + 1 < len(grupos) else None
        colado = prox is not None and prox['start'] - g[-1]['end'] <= 0.35
        blocos.append({'start': round(g[0]['start'], 3),
                       'end': round(prox['start'] if colado else g[-1]['end'] + 0.15, 3),
                       'words': [{'w': x['w'].upper(), 'hl': _norm(x['w']) in hl, 's': round(x['start'], 3), 'e': round(x['end'], 3)} for x in g]})
    return blocos


def config() -> dict:
    p = Path(__file__).resolve().parents[1] / 'config.json'
    try:
        return json.loads(p.read_text(encoding='utf-8'))
    except Exception:
        return {}


# E407: tempos medidos por subfase da voz (síntese, carga do Whisper,
# transcrição) — a etapa agregada de 30–39 min não é atribuída ao Gemini.
TEMPOS: dict = {}
_MODELOS: dict = {}


def _marcar(nome: str, inicio: float):
    import time
    TEMPOS[nome] = round(TEMPOS.get(nome, 0.0) + time.monotonic() - inicio, 3)


_FIXADO: dict = {}


def _modelo_fixado():
    """E407: o modelo 'base' FIXADO (manifesto: procedência, revisão, conjunto
    exato de arquivos e SHA-256) instalado nesta máquina.
    - cópia presente e válida → usada;
    - cópia presente e corrompida/divergente → ERRO explícito (nunca o hub);
    - sem cópia: ``CORINGA_WHISPER_FIXADO=exigir`` → erro; senão hub (legado).
    ``CORINGA_WHISPER_FIXADO=0`` desliga."""
    if 'r' in _FIXADO:
        return _FIXADO['r']
    modo = os.getenv('CORINGA_WHISPER_FIXADO', '1')
    r = None
    if modo != '0' and os.getenv('WHISPER_MODELO', 'base') == 'base':
        from scripts import modelo_whisper_e407 as MW
        r = MW.local(os.getenv('CORINGA_WHISPER_REVISAO') or None)  # ModeloInvalido propaga
        if r is None and modo == 'exigir':
            raise MW.ModeloInvalido('E407-WHISPER-FIXADO-AUSENTE')
    _FIXADO['r'] = r
    return r


def _modelo_whisper():
    """Um modelo por processo (somente leitura; mesma configuração)."""
    import time
    nome = os.getenv('WHISPER_MODELO', 'base')
    if nome not in _MODELOS:
        t0 = time.monotonic()
        from faster_whisper import WhisperModel
        fix = _modelo_fixado()
        _MODELOS[nome] = WhisperModel(str(fix[0]) if fix else nome, device='cpu', compute_type='int8')
        _marcar('whisper_carga_s', t0)
    return _MODELOS[nome]


def identidade_medicao() -> dict:
    """O que torna uma medição de palavras reutilizável: mesmo áudio e mesmo medidor."""
    try:
        from importlib.metadata import version
        fw = version('faster-whisper')
    except Exception:
        fw = None
    try:
        from importlib.metadata import version as _v
        ct2 = _v('ctranslate2')
    except Exception:
        ct2 = None
    fix = _modelo_fixado()
    if fix:
        from scripts import modelo_whisper_e407 as MW
    return {'modelo': os.getenv('WHISPER_MODELO', 'base'), 'faster_whisper': fw, 'ctranslate2': ct2, 'idioma': 'pt',
            'beam_size': 1, 'compute_type': 'int8', 'revisao': fix[1]['revisao'] if fix else None,
            'manifesto_sha256': MW.hash_manifesto(fix[1]) if fix else None}


def gravar_medicao(destino: Path, wav: Path, palavras: list[dict], origem: str):
    import hashlib
    destino = Path(destino)
    destino.write_text(json.dumps({'schema': 'coringa.e407.palavras_medidas.v1', 'publicar': False, 'origem': origem,
                                   'audio_sha256': hashlib.sha256(Path(wav).read_bytes()).hexdigest(),
                                   'medidor': identidade_medicao(), 'palavras': palavras}, ensure_ascii=False))
    return destino


def _medidor_aceito(med: dict) -> bool:
    """The same measurer as this machine's, or the APPROVED pinned measurer
    (revision + manifest hash): a measurement it recorded is a fact about that
    exact audio and is reused even where the model is not installed."""
    if med == identidade_medicao():
        return True
    try:
        from scripts import modelo_whisper_e407 as MW
    except Exception:
        return False
    return (med.get('modelo') == 'base' and med.get('revisao') == MW.REVISAO_APROVADA
            and med.get('manifesto_sha256') == MW.MANIFESTO_APROVADO)


def ler_medicao(cache: Path, wav: Path):
    """Palavras já medidas para ESTE áudio (sha256) pelo MESMO medidor, ou None."""
    import hashlib
    cache = Path(cache)
    if not cache.is_file() or not Path(wav).is_file():
        return None
    try:
        d = json.loads(cache.read_text())
    except ValueError:
        return None
    if (d.get('schema') != 'coringa.e407.palavras_medidas.v1' or d.get('audio_sha256') != hashlib.sha256(Path(wav).read_bytes()).hexdigest()
            or not _medidor_aceito(d.get('medidor') or {})):
        return None
    pal = d.get('palavras')
    if not isinstance(pal, list) or not all(isinstance(p, dict) and {'w', 'start', 'end'} <= set(p) for p in pal):
        return None
    return pal


def _palavras_do_audio(wav: Path) -> list[dict]:
    """'Escuta' o áudio e devolve cada palavra com o tempo em que foi falada (Whisper, roda no próprio GitHub)."""
    import time
    modelo = _modelo_whisper()
    t0 = time.monotonic()
    # decodifica com o ffmpeg e entrega o áudio pronto (evita o leitor de áudio interno, que quebra em versões novas)
    import numpy as np
    pcm = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(wav), '-f', 's16le', '-ac', '1', '-ar', '16000', '-'],
                         capture_output=True, check=True).stdout
    audio = np.frombuffer(pcm, dtype=np.int16).astype(np.float32) / 32768.0
    segs, _ = modelo.transcribe(audio, language='pt', word_timestamps=True, beam_size=1)
    out = []
    for sg in segs:
        for w in (sg.words or []):
            if w.word.strip():
                out.append({'w': w.word.strip(), 'start': float(w.start), 'end': float(w.end)})
    _marcar('whisper_transcricao_s', t0)
    return out


def _tempos_por_cena(pal: list[dict], falas: list[str], dur: float):
    """Alinha as palavras ouvidas com o roteiro inteiro e descobre onde começa cada cena."""
    alinhadas = alinhar(pal, ' '.join(falas))
    cont = [len([w for w in f.replace('*', '').split() if _norm(w)]) for f in falas]
    por_cena, k = [], 0
    for n in cont:
        por_cena.append(alinhadas[k:k + n]); k += n
    inicios = []
    for i, ws in enumerate(por_cena):
        t = ws[0]['start'] if ws else (inicios[-1] + 1.0 if inicios else 0.0)
        inicios.append(max(0.0, t - 0.12) if i else 0.0)
    tempos = [(inicios[i], inicios[i + 1] if i + 1 < len(inicios) else dur) for i in range(len(inicios))]
    return tempos, por_cena


def _conferir_fala(pal: list[dict], falas: list[str], dur: float) -> str:
    """O que a voz falou bate com o roteiro? Devolve '' se sim, ou o motivo do problema.
    Pega a voz lendo a instrução de tom ("voz séria..."), pulando ou repetindo trecho, ou falando devagar demais."""
    roteiro = [_norm(w) for f in falas for w in f.replace('*', '').split() if _norm(w)]
    ouvido = [_norm(p['w']) for p in pal if _norm(p['w'])]
    if not roteiro or not ouvido:
        return 'não ouvi nada'
    sm = difflib.SequenceMatcher(None, ouvido, roteiro, autojunk=False)
    certas = sum(b.size for b in sm.get_matching_blocks())
    faltou = 1 - certas / len(roteiro)
    # o que foi FALADO A MAIS: trechos do áudio entre pontos firmes (2+ palavras iguais seguidas) maiores que o trecho
    # correspondente do roteiro. Palavra ouvida trocada por outra (erro normal do "ouvido") não conta.
    firmes = [b for b in sm.get_matching_blocks() if b.size >= 2] + [difflib.Match(len(ouvido), len(roteiro), 0)]
    extras, a0, b0 = [], 0, 0
    for b in firmes:
        extras.append(max(0, (b.a - a0) - (b.b - b0)))
        a0, b0 = b.a + b.size, b.b + b.size
    if faltou > 0.3:
        return f'faltou {faltou:.0%} do roteiro na fala'
    if extras and max(extras) >= 6:                     # um trecho inteiro fora do roteiro (ex.: leu a instrução de tom)
        return f'a voz leu um trecho de {max(extras)} palavras fora do roteiro'
    if sum(extras) > 6 + 0.08 * len(roteiro):
        return f'a voz falou {sum(extras)} palavras fora do roteiro'
    if dur > len(roteiro) / 1.9 + 6:                  # ~2,6 palavras/s é o normal; 1,9 já é arrastado
        return f'fala lenta demais ({len(roteiro)} palavras em {dur:.0f}s)'
    pausas = [b['start'] - a['end'] for a, b in zip(pal, pal[1:])]
    if pausas and max(pausas) > 2.2:
        return f'pausa de {max(pausas):.1f}s no meio da fala'
    return ''


def diagnostico_extra(antes: list[str], estilo: str) -> str:
    """13/11 (polvo: 16 s cortados do começo). Diz O QUE foi falado antes do roteiro e se é a instrução de tom lida em
    voz alta (as palavras batem com o pedido mandado ao TTS). Só registro: não muda a gravação."""
    instrucao = {_norm(w) for w in f'Narre em português do Brasil {estilo} Leia SOMENTE o texto abaixo da linha'.split()
                 if len(_norm(w)) >= 3}
    ouvidas = [_norm(w) for w in antes if len(_norm(w)) >= 3]          # "o", "de", "e" não identificam nada
    if not ouvidas:
        return 'antes do roteiro: só ruído/silêncio'
    da_instrucao = sum(1 for w in ouvidas if w in instrucao) / len(ouvidas)
    causa = 'leu a INSTRUÇÃO de tom em voz alta' if da_instrucao >= 0.5 else 'falou algo que não é instrução nem roteiro'
    return f'antes do roteiro a voz disse ({len(ouvidas)} palavras, {da_instrucao:.0%} da instrução): {causa} — "{" ".join(antes)[:120]}"'


def recuperar_gravacao_gemini(caminho, destino, pedido, voz):
    """Reuse only an explicitly selected recording with the exact request and voice.
    No provider fallback. Verify bytes and PCM before copying into the normal pipeline.
    """
    import hashlib, shutil
    origem=Path(caminho)
    recibo=json.loads(origem.with_suffix('.json').read_text(encoding='utf8'))
    if (recibo.get('publicar') is not False or recibo.get('modelo')!='gemini-3.8-flash-tts'
            or recibo.get('voz')!=voz or recibo.get('estilo_externo') is not False
            or recibo.get('pedido_sha256')!=hashlib.sha256(pedido.encode()).hexdigest()
            or recibo.get('audio_sha256')!=hashlib.sha256(origem.read_bytes()).hexdigest()):
        raise ValueError('TTS-RECUPERACAO-VINCULO')
    with wave.open(str(origem),'rb') as f:
        if (f.getnchannels(),f.getsampwidth(),f.getframerate())!=(1,2,24000) or f.getnframes()<24000:
            raise ValueError('TTS-RECUPERACAO-PCM')
    destino=Path(destino)
    if origem.resolve()!=destino.resolve():
        shutil.copyfile(origem,destino)
        shutil.copyfile(origem.with_suffix('.json'),destino.with_suffix('.json'))
    print('TTS recuperada: zero operações externas, gravação vinculada ao roteiro',flush=True)
    return destino


def _narrar_gemini(cenas: list[dict], pasta: Path, cfg: dict):
    falas = [c['fala'] for c in cenas]
    # pedaços da mesma frase (planos da mesma ideia) seguem juntos, sem a pausa de parágrafo no meio da frase
    texto = ''
    for k, c in enumerate(cenas):
        sep = '' if k == 0 else (' ' if c.get('sub') else '\n\n')
        texto += sep + pronuncia(c.get('fala_tts') or c['fala'])
    motivo = ''
    recuperada=os.getenv('CORINGA_TTS_RECUPERAR')
    for tentativa in range(1 if recuperada else 2):
        bruto = pasta / f'gemini{tentativa}.wav'
        if recuperada:
            pedido,_=pedido_tts(texto,cfg.get('estilo_gemini',ESTILO_PADRAO),bool(cfg.get('_estilo_separado')))
            recuperar_gravacao_gemini(recuperada,bruto,pedido,cfg.get('voz_gemini','Charon'))
        else:
            import time
            t0 = time.monotonic()
            gemini_tts(texto, bruto, cfg.get('voz_gemini', 'Charon'), cfg.get('estilo_gemini', ESTILO_PADRAO),
                       estilo_separado=bool(cfg.get('_estilo_separado')))
            _marcar('sintese_gemini_s', t0)
        vel = float(cfg.get('velocidade_gemini', 1.1))
        rapido = pasta / f'gemini_rapido{tentativa}.wav'
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(bruto), '-af', f'atempo={vel}', '-ac', '1', str(rapido)], check=True)
        pal = _palavras_do_audio(rapido)
        if len(pal) < 0.6 * sum(len(f.split()) for f in falas):
            motivo = 'não consegui ouvir as palavras direito'
            print(f'  [voz] gravação {tentativa + 1}: {motivo}')
            continue
        # se a voz leu alguma instrução antes do roteiro, corta tudo o que vem antes da 1ª palavra do roteiro
        roteiro = [_norm(w) for f in falas for w in f.replace('*', '').split() if _norm(w)]
        ouvido = [_norm(p['w']) for p in pal]
        blocos = [b for b in difflib.SequenceMatcher(None, ouvido, roteiro, autojunk=False).get_matching_blocks() if b.size >= 2]
        i0 = blocos[0].a if blocos and blocos[0].b <= 2 else 0
        corte = max(0.0, pal[i0]['start'] - 0.08) if i0 > 0 else 0.0
        antes = [p['w'] for p in pal[:i0]]               # o que a voz disse ANTES do roteiro (diagnóstico)
        pal = [dict(p, start=p['start'] - corte + INICIO, end=p['end'] - corte + INICIO) for p in pal[i0:]]
        wav = pasta / 'voz.wav'
        ms = int(INICIO * 1000)
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{corte:.3f}', '-i', str(rapido), '-af',
                        f'adelay={ms}|{ms},aresample=48000,apad=pad_dur=0.6', '-ac', '1', str(wav)], check=True)
        dur = _duracao(wav)
        motivo = _conferir_fala(pal, falas, dur)
        if motivo:
            print(f'  [voz] gravação {tentativa + 1} não bate com o roteiro: {motivo}')
            continue
        if corte:
            print(f'  [voz] cortei {corte:.1f}s do começo (a voz leu algo fora do roteiro)')
            print('  [voz] ' + diagnostico_extra(antes, cfg.get('estilo_gemini', ESTILO_PADRAO)))
        tempos, por_cena = _tempos_por_cena(pal, falas, dur)
        caps = []
        for f, ws in zip(falas, por_cena):
            caps += legendas(ws, destaques(f))
        # E407: the words measured here belong to voz.wav's timeline; kept so
        # a later run reuses them without a second transcription.
        gravar_medicao(pasta / 'palavras-medidas.json', wav, pal, 'NARRACAO_GEMINI_MEDIDA')
        return wav, tempos, caps, round(dur, 3)
    raise RuntimeError(f'voz do Gemini reprovada ({motivo})')


def _narrar_voxcpm(cenas, pasta, cfg):
    """Explicitly selected, original synthetic voice. Existing recordings never replaced."""
    from .voz_voxcpm_e412 import synthesize,import_verified_gpu_voice
    imported=cfg.get('voxcpm_verified_gpu_dir')
    if os.getenv('CORINGA_TTS_RECUPERAR') and not imported:
        raise ValueError('VOXCPM_EXISTING_RECORDING_MUST_BE_REUSED')
    texto=' '.join(pronuncia(c.get('fala_tts') or c['fala']) for c in cenas)
    wav=pasta/'voz.wav'
    if imported:
        if cfg.get('voxcpm_gpu_import_authorized') is not True:raise ValueError('VOXCPM_GPU_IMPORT_NOT_AUTHORIZED')
        import_verified_gpu_voice(texto,imported,wav)
    else:
        ref=cfg.get('voxcpm_reference') or os.getenv('CORINGA_VOXCPM_REFERENCE')
        if not ref:raise ValueError('VOXCPM_REFERENCE_REQUIRED')
        synthesize(texto,wav,ref,device=cfg.get("voxcpm_device","cpu"),chunk_cache=cfg.get("voxcpm_chunk_cache") or os.getenv("CORINGA_VOXCPM_CHUNK_CACHE"))
    result=medir_gravacao(wav,cenas,cache=pasta/'palavras-medidas.json')
    if result is None:raise RuntimeError('VOXCPM_TRANSCRIPTION_REJECTED')
    return result


def narrar(cenas: list[dict], pasta: Path, teste: bool = False, cfg: dict | None = None, exigir_gemini: bool = False):
    """cfg configura o canal; exigir_gemini=True bloqueia troca silenciosa para Edge (uso ATLAS)."""
    pasta.mkdir(parents=True, exist_ok=True)
    coringa = cfg is None                          # Coringa (sem cfg): tom fora do texto falado; NTC (cfg próprio): como antes
    cfg = {**config(), **(cfg or {})}
    cfg.setdefault('_estilo_separado', coringa)
    if exigir_gemini:
        if teste:
            raise ValueError('ATLAS: modo de teste não comprova a voz Gemini configurada')
        if cfg.get('voz_motor', 'gemini') != 'gemini':
            raise ValueError('ATLAS: o motor de voz configurado não é Gemini')
        if not (os.getenv('GEMINI_API_KEY') or os.getenv('CORINGA_TTS_RECUPERAR')):
            raise RuntimeError('ATLAS: chave Gemini ausente; voz Edge não autorizada como fallback')
    if not teste and cfg.get('voz_motor') == 'voxcpm2':
        return _narrar_voxcpm(cenas,pasta,cfg)
    if not teste and cfg.get('voz_motor', 'gemini') == 'gemini' and (os.getenv('GEMINI_API_KEY') or os.getenv('CORINGA_TTS_RECUPERAR')):
        try:
            r = _narrar_gemini(cenas, pasta, cfg)
            print(f"  [voz] Gemini ({cfg.get('voz_gemini', 'Charon')})")
            return r
        except Exception as e:
            if exigir_gemini or os.getenv('CORINGA_TTS_RECUPERAR'):
                raise RuntimeError('ATLAS: Gemini TTS indisponível; não substituo a voz pelo Edge sem aprovação') from e
            print(f'  [voz] Gemini indisponível ({str(e)[:120]}); usando a voz do Edge')
    if exigir_gemini:
        raise RuntimeError('ATLAS: narração Gemini não foi gerada; fallback Edge bloqueado')
    return _narrar_edge(cenas, pasta, teste)


def _narrar_edge(cenas: list[dict], pasta: Path, teste: bool = False):
    """Recebe as cenas (com 'fala'); devolve (audio_wav, tempos_das_cenas, legendas, duracao)."""
    pasta.mkdir(parents=True, exist_ok=True)
    t, tempos, caps, faixas = INICIO, [], [], []
    for i, c in enumerate(cenas):
        fala = c['fala']
        limpo = fala.replace('*', '')
        falada = pronuncia(c.get('fala_tts') or limpo)   # sem asterisco e com siglas faladas como palavra
        if teste:
            arq = pasta / f'c{i}.wav'; _piper(falada, arq); dur = _duracao(arq)
            pal = _estimar(limpo, dur)
        else:
            arq = pasta / f'c{i}.mp3'
            pal = asyncio.run(_edge(falada, arq))
            dur = _duracao(arq)
        pal = alinhar(pal, fala)
        for p in pal:
            p['start'] += t; p['end'] += t
        caps += legendas(pal, destaques(fala))
        faixas.append((arq, t))
        pausa = 0.04 if i + 1 < len(cenas) and cenas[i + 1].get('sub') else PAUSA
        tempos.append((t, t + dur + pausa))
        t += dur + pausa
    total = t + 0.5
    tempos[-1] = (tempos[-1][0], total)
    ent, fil = [], []
    for k, (arq, ini) in enumerate(faixas):
        ent += ['-i', str(arq)]
        ms = int(ini * 1000)
        fil.append(f'[{k}:a]aresample=48000,aformat=channel_layouts=mono,adelay={ms}|{ms}[a{k}]')
    fil.append(''.join(f'[a{k}]' for k in range(len(faixas))) + f'amix=inputs={len(faixas)}:normalize=0,apad=whole_dur={total}[s]')
    wav = pasta / 'voz.wav'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', *ent, '-filter_complex', ';'.join(fil), '-map', '[s]', str(wav)], check=True)
    return wav, tempos, caps, round(total, 3)


def medir_gravacao(wav: Path, cenas: list[dict], cache: Path | None = None):
    """E406: re-mede uma narração JÁ gravada para o roteiro atual (sem nova voz).
    Devolve (wav, tempos, legendas, duração) como ``narrar`` ou None quando a
    gravação não corresponde ao roteiro (então uma nova voz é necessária).
    E407: com ``cache``, palavras já medidas para o MESMO áudio (sha256) e o
    mesmo medidor são reutilizadas sem nova transcrição; o roteiro é sempre
    conferido de novo contra elas (cache nunca dispensa a conferência)."""
    falas = [c['fala'] for c in cenas]
    pal = ler_medicao(cache, wav) if cache else None
    if pal is None:
        pal = _palavras_do_audio(wav)
        if cache:
            gravar_medicao(cache, wav, pal, 'MEDICAO_WHISPER')
    else:
        TEMPOS['palavras_reutilizadas'] = True
    if len(pal) < 0.6 * sum(len(f.split()) for f in falas):
        return None
    dur = _duracao(wav)
    if _conferir_fala(pal, falas, dur):
        return None
    tempos, por_cena = _tempos_por_cena(pal, falas, dur)
    caps = []
    for f, ws in zip(falas, por_cena):
        caps += legendas(ws, destaques(f))
    return wav, tempos, caps, round(dur, 3)


def envelope_medido(wav: Path, cenas: list[dict], fronteiras_quadros: list[int], fps: int = 30):
    """E407 (auditoria D): ensaio OFFLINE sem medidor de palavras disponível.

    As fronteiras de capítulo vêm da medição REAL da mesma gravação (relatório
    da execução); dentro de cada capítulo as palavras são distribuídas pelo
    comprimento (envelope). Serve só para testar robustez do planejamento:
    nunca autoriza vídeo, legenda ou sincronia final (marcado ENVELOPE)."""
    falas = [c['fala'] for c in cenas]
    dur = _duracao(wav)
    if len(fronteiras_quadros) != len(falas):
        return None
    pal = []
    for k, f in enumerate(falas):
        a = 0.15 if k == 0 else fronteiras_quadros[k - 1] / fps + 0.12
        b = (fronteiras_quadros[k] / fps + 0.12 - 0.35) if k + 1 < len(falas) else dur - 0.6
        toks = [w for w in f.replace('*', '').split() if _norm(w)]
        if not toks or b <= a:
            return None
        tot = sum(len(w) + 1 for w in toks)
        t = a
        for w in toks:
            d = (b - a) * (len(w) + 1) / tot
            pal.append({'w': w, 'start': round(t, 3), 'end': round(t + d * 0.9, 3)})
            t += d
    # chapter intervals exactly as measured in the original run
    inicios = [0.0] + [x / fps for x in fronteiras_quadros[:-1]]
    tempos = [(inicios[i], inicios[i + 1] if i + 1 < len(inicios) else dur) for i in range(len(inicios))]
    caps, k = [], 0
    for f in falas:
        n = len([w for w in f.replace('*', '').split() if _norm(w)])
        caps += legendas(pal[k:k + n], destaques(f)); k += n
    return wav, tempos, caps, round(dur, 3)
