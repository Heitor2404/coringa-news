"""Autorização persistente de visão (E284): saldo lógico e de operações externas que sobrevive a workflows,
retomadas e falhas.

Regras:
- O livro é criado UMA vez por autorização e nunca reiniciado (abrir() sobre um livro existente só lê).
- Cada chamada lógica é RESERVADA e gravada antes de chamar o provedor; reserva não liquidada (execução morta)
  conta como consumida, no pior caso de operações.
- Operações externas efetivas (tentativas no provedor, inclusive inválidas e retries) são liquidadas a partir da
  telemetria; antes de reservar exige-se saldo para o pior caso de tentativas de uma chamada.
- Armazéns: 'cofre' (arquivo JSON no repositório privado, gravação com compare-and-swap pelo sha do GitHub) ou
  'local' (arquivo com trava, para testes e execução local).
Teto financeiro do motor continua USD 0: este livro só controla cota gratuita autorizada.
"""
from __future__ import annotations

import base64
import copy
import fcntl
import json
import os
import time
import uuid
from pathlib import Path


class SaldoEsgotado(RuntimeError):
    pass


class ArmazemLocal:
    def __init__(self, caminho):
        self.caminho = Path(caminho)

    def aplicar(self, fn):
        """fn(livro|None) -> (novo_livro|None, resultado). Grava só se mudou."""
        self.caminho.parent.mkdir(parents=True, exist_ok=True)
        with open(str(self.caminho) + '.lock', 'w') as trava:
            fcntl.flock(trava, fcntl.LOCK_EX)
            atual = json.loads(self.caminho.read_text(encoding='utf8')) if self.caminho.is_file() else None
            novo, res = fn(copy.deepcopy(atual))
            if novo is not None and novo != atual:
                tmp = self.caminho.with_suffix('.tmp')
                tmp.write_text(json.dumps(novo, ensure_ascii=False, indent=1), encoding='utf8')
                tmp.replace(self.caminho)
            return res


class ArmazemCofre:
    """Arquivo no ramo privado do cofre; PUT com o sha lido (CAS). Conflito → relê e refaz a decisão."""
    REPO_ID = 1454059520
    _confirmados = set()

    def __init__(self, caminho, token, repo='Heitor2404/coringa-cofre', ramo='revisao-privada'):
        import requests
        self.url = f'https://api.github.com/repos/{repo}/contents/{caminho}'
        self.ramo = ramo
        self.s = requests.Session()
        self.s.headers.update({'Authorization': 'Bearer ' + token, 'Accept': 'application/vnd.github+json'})
        # E407: one confirmation per process and repository (run 48538991533:
        # a transient API refusal on this per-call check left a vision
        # reservation unsettled and stopped every later review).
        if repo not in ArmazemCofre._confirmados:
            for espera in (0, 2, 5, 12):
                time.sleep(espera)
                try:
                    r = self.s.get(f'https://api.github.com/repos/{repo}', timeout=30)
                except Exception:
                    continue
                if r.status_code == 200:
                    break
                if r.status_code not in (403, 429, 500, 502, 503, 504):
                    break
            else:
                raise RuntimeError('ORCAMENTO-COFRE-NAO-CONFIRMADO')
            if r.status_code != 200 or r.json().get('id') != self.REPO_ID or r.json().get('private') is not True:
                raise RuntimeError('ORCAMENTO-COFRE-NAO-CONFIRMADO')
            ArmazemCofre._confirmados.add(repo)

    def aplicar(self, fn):
        for _ in range(6):
            r = None
            for espera in (0, 2, 5, 12):
                time.sleep(espera)
                try:
                    r = self.s.get(self.url, params={'ref': self.ramo}, timeout=30)
                except Exception:
                    r = None; continue
                if r.status_code not in (403, 429, 500, 502, 503, 504):
                    break
            if r is None:
                raise RuntimeError('ORCAMENTO-COFRE-HTTP-REDE')
            if r.status_code == 404:
                atual, sha = None, None
            elif r.status_code == 200:
                j = r.json()
                atual, sha = json.loads(base64.b64decode(j['content'])), j['sha']
            else:
                raise RuntimeError(f'ORCAMENTO-COFRE-HTTP-{r.status_code}')
            novo, res = fn(copy.deepcopy(atual))
            if novo is None or novo == atual:
                return res
            corpo = {'message': 'orcamento visao: ' + novo['autorizacao'], 'branch': self.ramo,
                     'content': base64.b64encode(json.dumps(novo, ensure_ascii=False, indent=1).encode()).decode()}
            if sha:
                corpo['sha'] = sha
            w = self.s.put(self.url, json=corpo, timeout=30)
            if w.status_code in (200, 201):
                return res
            if w.status_code not in (409, 422):
                raise RuntimeError(f'ORCAMENTO-COFRE-HTTP-{w.status_code}')
            time.sleep(2)
        raise RuntimeError('ORCAMENTO-COFRE-CONFLITO')


def armazem_padrao(autorizacao):
    token = os.getenv('CORINGA_ORCAMENTO_TOKEN')
    if token:
        return ArmazemCofre(f'orcamento/{autorizacao}.json', token)
    if os.getenv('GITHUB_ACTIONS') == 'true':
        raise RuntimeError('ORCAMENTO-COFRE-TOKEN-AUSENTE')
    return ArmazemLocal(Path(os.getenv('CORINGA_ORCAMENTO_DIR') or '.orcamento') / f'{autorizacao}.json')


def _resumo(lv):
    reservadas = [e for e in lv['eventos'] if e['estado'] == 'RESERVADA']
    liquidadas = [e for e in lv['eventos'] if e['estado'] == 'LIQUIDADA']
    logicas = len(reservadas) + len(liquidadas)
    ops = sum(e.get('operacoes', 0) for e in liquidadas) + lv['max_operacoes_por_chamada'] * len(reservadas)
    livre=lv.get('politica')=='CONTABILIZACAO_SEM_COTA'
    return {'politica':'CONTABILIZACAO_SEM_COTA' if livre else 'COTA_LEGADA','autorizacao': lv['autorizacao'], 'limite_logico': lv['limite_logico'], 'limite_operacoes': lv['limite_operacoes'], 'max_operacoes_por_chamada': lv['max_operacoes_por_chamada'],
            'logicas_consumidas': logicas, 'operacoes_consumidas': ops,
            'saldo_logico': None if livre else lv['limite_logico'] - logicas, 'saldo_operacoes': None if livre else lv['limite_operacoes'] - ops,
            'reservas_nao_liquidadas': len(reservadas),
            'tokens': sum((e.get('tokens') or 0) for e in liquidadas), 'custo_usd': 0.0,
            'por_finalidade': {f: sum(1 for e in lv['eventos'] if e.get('finalidade') == f)
                               for f in sorted({e.get('finalidade') for e in lv['eventos']})}}


def abrir(autorizacao, *, limite_logico, limite_operacoes, max_operacoes_por_chamada=2, armazem=None):
    """Cria o livro só se não existir. Limites divergentes de um livro existente são recusados (não reinicia)."""
    def fn(lv):
        if lv is None:
            lv = {'autorizacao': autorizacao, 'limite_logico': limite_logico, 'limite_operacoes': limite_operacoes,
                  'max_operacoes_por_chamada': max_operacoes_por_chamada, 'teto_usd': 0.0,
                  'criado_em': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), 'eventos': []}
        if (lv['limite_logico'], lv['limite_operacoes'],lv['max_operacoes_por_chamada']) != (limite_logico, limite_operacoes,max_operacoes_por_chamada):
            raise RuntimeError('ORCAMENTO-LIMITES-DIVERGENTES: autorização não pode ser ampliada nem reiniciada')
        return lv, _resumo(lv)
    return (armazem or armazem_padrao(autorizacao)).aplicar(fn)


def saldo(autorizacao, armazem=None):
    def fn(lv):
        if lv is None:
            raise RuntimeError('ORCAMENTO-INEXISTENTE')
        return None, _resumo(lv)
    return (armazem or armazem_padrao(autorizacao)).aplicar(fn)


def reservar(autorizacao, finalidade, *, execucao=None, limite_finalidade=None, armazem=None):
    def fn(lv):
        if lv is None:
            raise SaldoEsgotado('ORCAMENTO-INEXISTENTE')
        r = _resumo(lv)
        livre=r['politica']=='CONTABILIZACAO_SEM_COTA'
        if lv.get('teto_usd')!=0:raise SaldoEsgotado('ORCAMENTO-TETO-FINANCEIRO')
        if livre and r['reservas_nao_liquidadas']:raise SaldoEsgotado('ORCAMENTO-RESERVA-NAO-LIQUIDADA')
        if not livre and (r['saldo_logico'] < 1 or r['saldo_operacoes'] < lv['max_operacoes_por_chamada']):
            raise SaldoEsgotado(f'ORCAMENTO-ESGOTADO {r}')
        if not livre and limite_finalidade is not None and r['por_finalidade'].get(finalidade, 0) >= limite_finalidade:
            raise SaldoEsgotado(f'ORCAMENTO-FINALIDADE-ESGOTADA {finalidade}')
        ticket = {'id': uuid.uuid4().hex, 'estado': 'RESERVADA', 'finalidade': finalidade,
                  'execucao': execucao or execucao_atual(),
                  'reservado_em': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}
        lv['eventos'].append(ticket)
        return lv, dict(ticket)
    return (armazem or armazem_padrao(autorizacao)).aplicar(fn)


def liquidar(autorizacao, ticket_id, *, operacoes, tokens=None, ok=True, motivo=None, armazem=None):
    def fn(lv):
        e = next((x for x in (lv or {}).get('eventos', []) if x['id'] == ticket_id), None)
        if e is None or e['estado'] != 'RESERVADA':
            raise RuntimeError('ORCAMENTO-TICKET-INVALIDO')
        e.update(estado='LIQUIDADA', operacoes=int(max(1, operacoes)), tokens=tokens, ok=bool(ok), motivo=motivo,
                 liquidado_em=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()))
        return lv, _resumo(lv)
    return (armazem or armazem_padrao(autorizacao)).aplicar(fn)


def execucao_atual():
    """run-attempt identity (a re-run attempt is a different owner)."""
    run = os.getenv('GITHUB_RUN_ID')
    return f"{run}-{os.getenv('GITHUB_RUN_ATTEMPT', '1')}" if run else 'local'


def status_execucao_github(execucao, repo='Heitor2404/coringa-news'):
    """ATIVA | CONCLUIDA | CANCELADA | DESCONHECIDA from the real Actions API."""
    import re as _re
    import subprocess
    m = _re.fullmatch(r'([0-9]+)(?:-([0-9]+))?', str(execucao))
    if not m:
        return 'DESCONHECIDA'
    path = f'repos/{repo}/actions/runs/{m[1]}' + (f'/attempts/{m[2]}' if m[2] else '')
    try:
        r = subprocess.run(['gh', 'api', path], capture_output=True, text=True, timeout=30)
        if r.returncode != 0:
            return 'DESCONHECIDA'
        j = json.loads(r.stdout)
    except Exception:
        return 'DESCONHECIDA'
    if j.get('status') != 'completed':
        return 'ATIVA' if j.get('status') in ('queued', 'in_progress', 'waiting', 'requested', 'pending') else 'DESCONHECIDA'
    return 'CANCELADA' if j.get('conclusion') == 'cancelled' else 'CONCLUIDA'


def reconciliar_orfas(autorizacao, *, execucao_atual, status=None, armazem=None, agora=None):
    """R08: a reservation left RESERVADA by an execution that is PROVEN finished
    (completed or cancelled, per the real run/attempt status) is closed as an
    orphan with worst-case accounting (max operations per call, exactly what the
    balance already charged), ok=None, without deleting history. Reservations of
    the current execution, of active executions or of executions whose state
    cannot be proven are preserved and reported.
    """
    status = status or status_execucao_github
    arm = armazem or armazem_padrao(autorizacao)
    atual = str(execucao_atual)
    pendentes = arm.aplicar(lambda lv: (None, [dict(e) for e in (lv or {}).get('eventos', []) if e['estado'] == 'RESERVADA']))
    veredito = {}
    for e in pendentes:
        ex = str(e.get('execucao'))
        if ex == atual or ex in veredito:
            continue
        veredito[ex] = status(ex)
    now = time.time() if agora is None else agora

    def fn(lv):
        if lv is None:
            raise RuntimeError('ORCAMENTO-INEXISTENTE')
        fechadas, preservadas = [], []
        for e in lv['eventos']:
            if e['estado'] != 'RESERVADA' or str(e.get('execucao')) == atual:
                continue
            v = veredito.get(str(e.get('execucao')), 'DESCONHECIDA')
            if v not in ('CANCELADA', 'CONCLUIDA'):
                preservadas.append({'id': e['id'], 'execucao': e.get('execucao'), 'estado_execucao': v}); continue
            e.update(estado='LIQUIDADA', operacoes=int(lv['max_operacoes_por_chamada']), tokens=None, ok=None, orfa=True,
                     estado_execucao_dona=v, motivo='RESERVA_ORFA_RECONCILIADA_PIOR_CASO', reconciliado_por=atual,
                     liquidado_em=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(now)))
            fechadas.append(e['id'])
        return (lv if fechadas else None), {**_resumo(lv), 'reservas_orfas_reconciliadas': fechadas, 'reservas_preservadas': preservadas}
    return arm.aplicar(fn)
