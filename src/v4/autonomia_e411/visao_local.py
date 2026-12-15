"""Pré-verificação semântica LOCAL por pixels (CLIP ViT-B/32, licença MIT, CPU).

Sem API, sem cota, sem chave. Compara o quadro com o que a frase pede e com
distratores genéricos. É TRIAGEM: reprova o que claramente não é o pedido e
separa texto/mapa/logotipo; nunca substitui a revisão canônica nem dá crédito.
Ausência do modelo = `None` (desconhecido), nunca aprovação.
"""
from __future__ import annotations

import os
import time
from pathlib import Path

import numpy as np

REPO = 'Xenova/clip-vit-base-patch32'
ARQS = ('onnx/text_model_quantized.onnx', 'onnx/vision_model_quantized.onnx', 'tokenizer.json')
DISTRATORES = {
    'texto': 'a page of printed text', 'mapa': 'a map', 'logo': 'a logo or emblem', 'grafico': 'a chart or graph with numbers', 'diagrama': 'a labelled technical diagram',
    'pessoa_falando': 'a person talking to the camera in an interview', 'plateia': 'people sitting in a conference room', 'tela_vazia': 'a blank or black screen',
    'rua': 'an ordinary city street with cars', 'paisagem': 'a generic green landscape', 'interior': 'an empty office room', 'comida': 'a plate of food', 'animal': 'a domestic animal',
    'retrato': 'a formal portrait of a person'}
NAO_REGISTRO = {'texto', 'mapa', 'logo', 'grafico', 'diagrama', 'tela_vazia'}


def _baixar(fn, f, pasta):
    for k in range(4):
        try:
            return fn(REPO, f, cache_dir=pasta)
        except Exception:
            if k == 3:
                raise
            time.sleep(8 * (k + 1))


class ClipLocal:
    def __init__(self, pasta=None):
        import onnxruntime as ort
        from huggingface_hub import hf_hub_download
        from tokenizers import Tokenizer
        a = [_baixar(hf_hub_download, f, pasta) for f in ARQS]
        so = ort.SessionOptions()
        so.intra_op_num_threads = max(1, (os.cpu_count() or 2))
        self.t = ort.InferenceSession(a[0], so, providers=['CPUExecutionProvider'])
        self.v = ort.InferenceSession(a[1], so, providers=['CPUExecutionProvider'])
        self.tok = Tokenizer.from_file(a[2])
        self.tok.enable_truncation(77)
        self.revisao = Path(a[0]).parts[-3]
        self._txt = {}

    def texto(self, s):
        if s not in self._txt:
            ids = np.array([self.tok.encode(s).ids], np.int64)
            feed = {i.name: ids if i.name == 'input_ids' else np.ones_like(ids) for i in self.t.get_inputs()}
            self._txt[s] = self._n(self.t.run(['text_embeds'], feed)[0][0])
        return self._txt[s]

    def imagem(self, im):
        """PIL -> vetor. Recorte central no formato vertical que o espectador verá."""
        im = im.convert('RGB')
        w, h = im.size
        k = 224 / min(w, h)
        im = im.resize((max(224, round(w * k)), max(224, round(h * k))), 3)
        w, h = im.size
        im = im.crop(((w - 224) // 2, (h - 224) // 2, (w - 224) // 2 + 224, (h - 224) // 2 + 224))
        x = (np.asarray(im, np.float32) / 255 - np.array([.48145466, .4578275, .40821073], np.float32)) / np.array([.26862954, .26130258, .27577711], np.float32)
        return self._n(self.v.run(['image_embeds'], {self.v.get_inputs()[0].name: x.transpose(2, 0, 1)[None]})[0][0])

    @staticmethod
    def _n(v):
        return v / (np.linalg.norm(v) + 1e-9)


def probabilidade(modelo, vetor, descricao):
    """P(descrição) contra os distratores, e a natureza dominante do quadro."""
    nomes = list(DISTRATORES)
    m = np.stack([modelo.texto('a photo of ' + descricao)] + [modelo.texto(DISTRATORES[k]) for k in nomes])
    s = 100 * (m @ vetor)
    p = np.exp(s - s.max())
    p /= p.sum()
    k = int(p[1:].argmax())
    nat = nomes[k] if p[1 + k] > p[0] else 'registro'
    return round(float(p[0]), 4), nat


def carregar():
    if os.getenv('CORINGA_E411_VISAO_LOCAL', '1') == '0':
        return None, 'DESLIGADA'
    try:
        m = ClipLocal(os.getenv('CORINGA_E411_MODELOS') or None)
        return m, REPO + '@' + m.revisao
    except Exception as e:
        return None, 'INDISPONIVEL:' + type(e).__name__ + ':' + str(e)[:100]
