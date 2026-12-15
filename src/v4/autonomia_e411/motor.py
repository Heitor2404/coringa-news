"""Orquestração: ciclo dirigido por lacunas, com progresso medido e parada honesta."""
from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path

from src.v4.aquisicao_documental import Transporte

from . import aquisicao as AQ, capacidade as CP, editorial as ED, pesquisa as PQ

SCHEMA = 'coringa.e411.resultado.v1'


def escrever(p, x):
    Path(p).parent.mkdir(parents=True, exist_ok=True)
    Path(p).write_text(json.dumps(x, ensure_ascii=False, indent=1, default=lambda o: sorted(o) if isinstance(o, set) else str(o)), encoding='utf8')


def texto_gratuito(prompt, leve):
    """Cota gratuita já configurada (Gemini). Recusa qualquer provedor que cobre."""
    from src import caixa, gemini
    if caixa.faturamento('gemini') != 'cota':
        raise RuntimeError('E411-PROVEDOR-NAO-GRATUITO')
    if not gemini.CHAVES:
        raise RuntimeError('E411-SEM-CHAVE-GRATUITA')
    r = gemini._tentar(lambda m: _gemini_json(gemini, m, prompt), gemini.MODELOS_LEVES if leve else gemini.MODELOS_TEXTO)
    return r


def _gemini_json(gemini, modelo, prompt):
    from google.genai import types
    r = gemini.cliente().models.generate_content(model=modelo, contents=prompt, config=types.GenerateContentConfig(response_mime_type='application/json', temperature=0.4))
    return gemini.extrair_json(r.text, lambda o: isinstance(o, dict))


def descoberta_universal(assunto_en, pasta):
    from src.v4 import descoberta_universal_rotas_e407 as DU
    t = Transporte(max_http=90, max_bytes=40_000_000, max_wait=15, max_elapsed=240)
    return DU.descobrir(assunto_en, t, Path(pasta) / 'portfolio.json')


class Motor:
    def __init__(self, raiz, *, wiki=None, descobrir=descoberta_universal, pedir=texto_gratuito, visao=None, paginas=None, aquisidor=None, relogio=time.monotonic, prazo_s=1800, max_rodadas=9):
        self.raiz = Path(raiz)
        self.raiz.mkdir(parents=True, exist_ok=True)
        self.wiki, self.descobrir, self.pedir, self.visao, self.paginas, self.novo_aq = wiki, descobrir, pedir, visao, paginas, aquisidor
        self.relogio, self.t0, self.prazo, self.max_rodadas = relogio, relogio(), prazo_s, max_rodadas
        self.diario = []

    def log(self, etapa, **kw):
        self.diario.append({'t': round(self.relogio() - self.t0, 1), 'etapa': etapa, **kw})
        print('E411', etapa, json.dumps(kw, ensure_ascii=False, default=str)[:900], flush=True)

    def _tempo(self):
        return self.prazo - (self.relogio() - self.t0)

    def produzir(self, comando):
        assunto = PQ.interpretar(comando)
        caso_id = PQ.slug(assunto)
        self.log('ASSUNTO', comando=comando, assunto=assunto, caso=caso_id)
        wiki = self.wiki or PQ.Wikipedia(Transporte(max_http=60, max_bytes=40_000_000, max_wait=30, max_elapsed=400).get)
        try:
            res = PQ.resolver(assunto, wiki)
        except ValueError as e:
            return self._fim(caso_id, assunto, 'BLOQUEADO', [{'causa': 'INSUFICIENCIA_NARRATIVA', 'motivo': str(e)}])
        self.log('DOCUMENTOS', assunto_en=res['assunto_en'], artigos=[a['url'] for a in res['principais'] + res['relacionados']])
        try:
            leads, rd = self.descobrir(res['assunto_en'], self.raiz)
        except Exception as e:
            leads, rd = [], {'erros': [type(e).__name__ + ':' + str(e)[:120]]}
        self.log('DESCOBERTA', pistas=len(leads), dominios=rd.get('domains'), tipos=rd.get('kinds'), provedores=rd.get('provedores'), erros=[f"{e.get('provider')}:{e.get('reason')}"[:80] if isinstance(e, dict) else e for e in rd.get('erros') or []])
        paginas = self.paginas
        if paginas is None:
            from src.v4.paginas_publicas_e410 import PublicPages
            paginas = PublicPages(max_http=40, max_bytes=16_000_000)
        ext, erros = PQ.documentos_web(leads, res['assunto_en'], paginas, vocab=PQ.vocabulario([a for a in res['principais'] if a['lang'] == 'en'] or res['principais'])) if leads else ([], [])
        ps = PQ.passagens(res, ext)
        self.log('PASSAGENS', total=len(ps), documentos=len({p['url'] for p in ps}), independentes=[d['url'] for d in ext], falhas=len(erros))
        if self.visao is None:
            from . import visao_local as V
            self.visao, vinfo = V.carregar()
        else:
            vinfo = 'INJETADA'
            self.visao = self.visao or None
        self.log('VISAO_LOCAL', modelo=vinfo)
        aq = self.novo_aq(self.raiz, res['assunto_en'], self.visao) if self.novo_aq else AQ.Aquisidor(self.raiz, res['assunto_en'], visao=self.visao)
        rotas = aq.receber_pistas(leads)
        aq.buscar([res['assunto_en']], ('video', 'foto'))
        self.log('ROTAS', rotas=rotas, candidatos=len(aq.pool))
        # o roteiro nasce vendo o acervo: vídeos primeiro
        inv = [f"{'VIDEO' if p['c']['tipo'] == 'video' else 'FOTO'}: {str(p['c'].get('titulo') or p['c'].get('source_title'))[:90]}"
               for _, p in sorted(aq.pool.items(), key=lambda kv: (kv[1]['c']['tipo'] != 'video', kv[0])) if aq.afinidade(p['termos'], [res['assunto_en']]) >= .5]
        nv = sum(x.startswith('VIDEO') for x in inv)
        red = ED.Redator(self.pedir, max_chamadas=16)
        roteiro = red.escrever(res, ps, inv[:min(nv, 40)] + inv[nv:nv + 35])
        self.log('ROTEIRO', origem=roteiro['origem'], titulo=roteiro['titulo'], frases=len(roteiro['frases']), palavras=ED.palavras(roteiro['frases']),
                 centrais=sum(f['central'] for f in roteiro['frases']), chamadas_texto=red.n, recusas=[r for x in red.log for r in x.get('recusadas', [])][:6], avisos=[x for x in red.log if x['acao'] != 'VALIDACAO'])
        if roteiro['origem'] == 'EXTRATIVO_SEM_MODELO':
            # para aqui: buscar e baixar mídia para um texto que não será usado só gasta rede
            return self._fim(caso_id, assunto, 'BLOQUEADO', [{'causa': 'INSUFICIENCIA_NARRATIVA', 'acao': 'REPETIR_QUANDO_A_COTA_GRATUITA_VOLTAR', 'motivo': 'redação indisponível'}], res=res, roteiro=roteiro, aq=aq, red=red, rd=rd)
        if len(roteiro['frases']) < 4:
            return self._fim(caso_id, assunto, 'BLOQUEADO', [{'causa': 'INSUFICIENCIA_NARRATIVA', 'motivo': 'documentos sem frases verificáveis suficientes'}], res=res, roteiro=roteiro, aq=aq, red=red, rd=rd)
        lugares = self._lugares(roteiro, wiki)
        fs = roteiro['frases']
        antes, hist, reformulou, sem_ganho = None, [], 0, 0
        for rodada in range(1, self.max_rodadas + 1):
            deps = self._deps(caso_id, res, ps, roteiro, lugares)
            al = CP.alocar(aq, fs, deps, lugares)
            sel = CP.selecionar(aq, fs, deps, al)
            diag = CP.diagnosticar(aq, fs, al, sel, None)
            est = {'rodada': rodada, 'fala_s': sel['fala_s'], 'real_s': sel['real_s'], 'direto_s': sel['direto_s'], 'bruto_s': sel['bruto_s'], 'frases': len(sel['sequencia']), 'originais': len(aq.ativos), 'abertura_filmada': sel['abertura_filmada'],
                   'centrais_sem_imagem': len(sel['centrais_sem_imagem']), 'causas': {c: sum(d['causa'] == c for d in diag) for c in CP.CAUSAS if any(d['causa'] == c for d in diag)}}
            hist.append(est)
            self.log('CAPACIDADE', **est)
            antes = antes or est
            if self._pronto(sel):
                break
            if self._tempo() < 60:
                self.log('PARADA', motivo='PRAZO')
                break
            fez = self._recuperar(aq, fs, al, sel, diag, rodada)
            chave = lambda e: (-e['centrais_sem_imagem'], e['abertura_filmada'], e['direto_s'], e['real_s'], e['fala_s'])
            sem_ganho = 0 if len(hist) < 2 or chave(hist[-1]) > chave(hist[-2]) else sem_ganho + 1
            sem_abertura = rodada >= 2 and reformulou < 1 and not sel['abertura_filmada'] and any(a['candidato']['tipo'] == 'video' and any(j['movimento'] for j in a['janelas']) for a in aq.ativos)
            # texto e acervo convergem juntos: a partir da 3ª rodada o roteiro também se ajusta ao
            # que já foi adquirido, em vez de só procurar mais (runs 49561009086 e 49569085479)
            ajustar = rodada >= 3 and len(aq.ativos) >= 8
            if not fez or sem_ganho >= 2 or sem_abertura or ajustar:
                faltam = [0] if sem_abertura and fez else [d['frase'] for d in diag if d['frase'] is not None and (d['central'] or not d['reserva'])]
                if not sel['abertura_filmada'] and 0 not in faltam:
                    faltam.insert(0, 0)
                if reformulou < 4 and (faltam or sel['fala_s'] < CP.ALVO_S[0]) and aq.ativos and self._tempo() > 120:
                    reformulou += 1
                    sem_ganho = 0
                    livres = [f"{'VIDEO' if a['candidato']['tipo'] == 'video' else 'FOTO'}: {str(a['candidato'].get('titulo') or a['candidato'].get('source_title'))[:110]}" for a in sorted(aq.ativos, key=lambda a: a['candidato']['tipo'] != 'video')]
                    novas = red.substituir(res, ps, roteiro, faltam, livres, curtas={d['frase'] for d in diag if d['causa'] == 'LIMITACAO_TEMPORAL'}) if faltam else {}
                    for i, f in novas.items():
                        fs[i] = f
                    ED.garantir_centrais(roteiro) if 0 in novas else None
                    self.log('REFORMULACAO', pedidas=len(faltam), aceitas=len(novas), textos=[f['texto'] for f in novas.values()][:6])
                    mais = 0
                    if not (sem_abertura and fez) and sel['fala_s'] < CP.ALVO_S[0]:
                        usados = {a for v in al['escolha'].values() for _, a, _, _ in v}
                        sobra = [f"{'VIDEO' if a['candidato']['tipo'] == 'video' else 'FOTO'}: {str(a['candidato'].get('titulo') or a['candidato'].get('source_title'))[:110]}" for k, a in enumerate(aq.ativos) if k not in usados]
                        mais = red.ampliar(res, ps, roteiro, sobra) if len(sobra) >= 2 else 0
                        self.log('AMPLIACAO', arquivos_livres=len(sobra), frases_novas=mais)
                    if novas or fez or mais:
                        continue
                if not fez:
                    self.log('PARADA', motivo='ALTERNATIVAS_ESGOTADAS')
                    break
        deps = self._deps(caso_id, res, ps, roteiro, lugares)
        al = CP.alocar(aq, fs, deps, lugares)
        sel = CP.selecionar(aq, fs, deps, al)
        diag = CP.diagnosticar(aq, fs, al, sel, None)
        plano = CP.plano_compositor(caso_id, res, roteiro, aq, al, sel, lugares)
        # sem redação verificada não há plano, mesmo com segundos sobrando (run 49577902503, vaga-lumes)
        literal = roteiro['origem'] == 'EXTRATIVO_SEM_MODELO'
        estado = 'PLANO_EXECUTAVEL' if self._pronto(sel) and not literal else 'BLOQUEADO'
        blo = [] if estado == 'PLANO_EXECUTAVEL' else ([{'causa': 'INSUFICIENCIA_NARRATIVA', 'motivo': 'redação indisponível (cota gratuita); só havia frases literais do artigo'}] if literal else []) + ([] if literal and self._pronto(sel) else self._motivos(sel, diag))
        return self._fim(caso_id, assunto, estado, blo, res=res, roteiro=roteiro, aq=aq, red=red, rd=rd, plano=plano, sel=sel, diag=diag, hist=hist, ps=ps, lugares=lugares, al=al, visao=vinfo)

    # ── regras de pronto ──
    @staticmethod
    def _pronto(sel):
        return sel['fala_s'] >= CP.ALVO_S[0] and not sel['centrais_sem_imagem'] and sel['abertura_filmada'] and sel['real_s'] >= .65 * sel['fala_s'] and sel['direto_s'] >= CP.MIN_FRACAO_DIRETA * sel['fala_s']

    @staticmethod
    def _motivos(sel, diag):
        m = []
        if not sel['abertura_filmada']:
            m.append({'causa': 'INCOMPATIBILIDADE_VISUAL', 'motivo': 'nenhuma abertura filmada compatível'})
        m += [{**d, 'motivo': 'frase central sem imagem'} for d in diag if d.get('central')]
        if sel['fala_s'] < CP.ALVO_S[0]:
            m.append({'causa': 'LIMITACAO_TEMPORAL', 'motivo': f"fala com imagem soma {sel['fala_s']} s de {CP.ALVO_S[0]} s"})
        if sel['direto_s'] < CP.MIN_FRACAO_DIRETA * sel['fala_s']:
            m.append({'causa': 'INCOMPATIBILIDADE_VISUAL', 'motivo': f"imagem específica em {sel['direto_s']} s de {sel['fala_s']} s; o resto só contextualiza"})
        return m or [{'causa': 'LIMITACAO_TEMPORAL', 'motivo': 'registro real abaixo de 65% da duração'}]

    def _deps(self, caso_id, res, ps, roteiro, lugares):
        c = ED.compilar(caso_id, res, ps, roteiro, lugares)
        from src.v4.formatos import asset_first_e405 as AF
        d = AF.dependencias(c)
        return {int(k[1:-2]) - 1: [int(x[1:-2]) - 1 for x in v] for k, v in d.items() if v}

    def _lugares(self, roteiro, wiki):
        out = {}
        for f in roteiro['frases']:
            t = f.get('lugar_en')
            if f['rota_nativa'] == 'mapa' and t and t not in out:
                try:
                    out[t] = wiki.coordenada(t)
                except Exception:
                    out[t] = None
        return {k: v for k, v in out.items() if v}

    def _recuperar(self, aq, fs, al, sel, diag, rodada):
        """Uma ação por causa; devolve quantas ações NOVAS aconteceram (0 = nada mais a tentar)."""
        novos_c = novos_a = tent = 0
        aq.reabrir_fontes()
        alvos = [d for d in diag if d['frase'] is not None]
        falta_tempo = sel['fala_s'] < CP.ALVO_S[0] or sel['real_s'] < .65 * sel['fala_s']
        # reservas só gastam rede quando a base não basta
        alvos = [d for d in alvos if d['central'] or not d['reserva'] or (falta_tempo and rodada > 1)]
        # frase apoiada só por mapa/esquema também procura registro real quando falta real
        if sel['real_s'] < .65 * max(sel['fala_s'], 1):
            alvos += [{'frase': i, 'acao': 'BUSCAR_ALTERNATIVAS', 'central': fs[i]['central'], 'causa': 'FALTA_DE_MATERIAL'} for i in al['nativos']]
        if sel['direto_s'] < CP.MIN_FRACAO_DIRETA * max(sel['fala_s'], 1):
            alvos += [{'frase': i, 'acao': 'PROXIMOS_CANDIDATOS', 'central': fs[i]['central'], 'causa': 'INCOMPATIBILIDADE_VISUAL'}
                      for i, o in al['escolha'].items() if all(x[3] == 'CONTEXTO' for x in o)]
        if not sel['abertura_filmada'] and not any(d['frase'] == 0 for d in alvos):
            alvos.insert(0, {'frase': 0, 'acao': 'PROXIMOS_CANDIDATOS', 'central': True, 'causa': 'INCOMPATIBILIDADE_VISUAL'})
        alvos.sort(key=lambda d: (not d['central'], d['frase']))
        for d in alvos:
            if self._tempo() < 60:
                break
            i, f = d['frase'], fs[d['frase']]
            mov = i == 0 and not sel['abertura_filmada']
            # rodada 1: consultas da frase; depois alternativas; depois sujeito amplo
            if mov and rodada > 1:
                # a abertura pode ser outra frase: procura filme do assunto, não só desta frase
                aq.buscar([aq.assunto_en, f'{aq.assunto_en} film', f'{aq.assunto_en} footage', *f['consultas_en']], ('video',))
            qs = f['consultas_en'][:2] if rodada == 1 else f['consultas_en'][2:] + f['alternativas_en'] if rodada == 2 else [f"{aq.assunto_en} {w}" for w in f['mostrar_en'].split()[:4] if len(w) > 4][:2]
            tipos = ('video', 'foto')
            alvo_q = f['consultas_en'] + f['alternativas_en'] + ([aq.assunto_en] if mov else [])
            if len(aq.fila(alvo_q, mov)) < (2 if rodada == 1 else 4) or rodada == 1:
                n = aq.buscar(qs, tipos)
                novos_c += n
            fila = aq.fila(alvo_q, mov)
            q = 3 if d['central'] else 2
            need = {'id': f'n{i + 1}_1', 'necessidade': 'registro', 'evidencia_visual': 'movimento' if mov else f['evidencia'], 'mostrar': f['mostrar_en'], 'sujeito': f['sujeito'], 'fatos': [f'f{i + 1}'],
                    'abertura': mov, 'consultas_en': f['consultas_en'], 'pesquisa': {'consultas_en': f['consultas_en']}}
            tent += len(fila[:q])
            novos_a += len(aq.adquirir(fila[:q], need))
        self.log('RECUPERACAO', rodada=rodada, filmes=sum(a['candidato']['tipo'] == 'video' for a in aq.ativos), frases=len(alvos), novos_candidatos=novos_c, downloads_tentados=tent, novos_originais=novos_a)
        return novos_c + tent

    def _fim(self, caso_id, assunto, estado, bloqueios, *, res=None, roteiro=None, aq=None, red=None, rd=None, plano=None, sel=None, diag=None, hist=None, ps=None, lugares=None, al=None, visao=None):
        out = {'schema': SCHEMA, 'publicar': False, 'caso': caso_id, 'assunto': assunto, 'estado': estado, 'bloqueios': bloqueios, 'tempo_s': round(self.relogio() - self.t0, 1), 'custo_usd': 0,
               'credito_cobertura_canonica': False, 'visao_local': visao,
               'limites': 'Capacidade medida em bytes adquiridos e triagem local. Revisão visual canônica, direitos e aprovação humana continuam pendentes.'}
        if aq:
            out['aquisicao'] = aq.resumo()
            escrever(self.raiz / 'aquisicao.json', {'publicar': False, 'resumo': aq.resumo(), 'tentativas': aq.tentados, 'referencias_somente': aq.referencias[:400],
                                                    'originais': [{'pagina': a['chave'], 'fonte': a['candidato']['fonte'], 'titulo': a['candidato'].get('titulo'), 'licenca': a['candidato'].get('licenca'), 'sha256': a['candidato']['aquisicao']['sha256'],
                                                                   'janelas': [{k: v for k, v in j.items() if not k.startswith('_')} for j in a['janelas']]} for a in aq.ativos]})
        if red:
            out['texto'] = {'chamadas': red.n, 'origem': roteiro['origem']}
            escrever(self.raiz / 'redacao.json', {'publicar': False, 'log': red.log, 'roteiro': roteiro})
        if hist:
            out['historico'] = hist
        if sel:
            out['plano'] = {'duracao_s': plano['duracao_s'], 'cenas': len(plano['cenas']), 'planos': sum(len(c['planos']) for c in plano['cenas']), 'real_s': sel['real_s'], 'direto_s': sel['direto_s'], 'nativo_planejado_s': sel['nativo_planejado_s'],
                            'bruto_s': sel['bruto_s'], 'originais_usados': len({p['sha256'] for c in plano['cenas'] for p in c['planos'] if 'sha256' in p}), 'titulo': plano['titulo']}
            plano['estado'] = estado
            # meta (65 s) e mínimo (60 s) são coisas diferentes: o estado segue a meta; este campo diz se só falta margem
            so_margem = bool(bloqueios) and all(b.get('causa') == 'LIMITACAO_TEMPORAL' and not b.get('central') for b in bloqueios)
            out['minimo_60s'] = {'atingido': plano['duracao_s'] >= 60 and (estado == 'PLANO_EXECUTAVEL' or so_margem), 'falta_so_margem': so_margem and plano['duracao_s'] >= 60}
            plano['minimo_60s'] = out['minimo_60s']
            if not str(visao).startswith(('Xenova', 'INJETADA')):
                plano['pendencias'].insert(0, 'TRIAGEM_DE_PIXELS_AUSENTE')
            escrever(self.raiz / 'plano-compositor.json', plano)
            escrever(self.raiz / 'diagnostico.json', {'publicar': False, 'frases': diag, 'bloqueios': bloqueios, 'historico': hist})
            caso = ED.compilar(caso_id, res, ps, roteiro, lugares, sequencia=sel['sequencia']) if sel['sequencia'] else None
            try:
                if caso is None:
                    raise ValueError('SEM_FRASE_COM_IMAGEM')
                v = ED.validar_caso(caso)
                out['brief_canonico'] = {'valido': True, 'unidades': len(v['unidades']), 'arco': v['arco']['cobertura'], 'faltam_no_arco': v['arco']['faltam']}
            except Exception as e:
                out['brief_canonico'] = {'valido': False, 'motivo': type(e).__name__ + ':' + str(e)[:160]}
            escrever(self.raiz / 'brief.json', {'schema': 'coringa.e411.brief_autonomo.v1', 'publicar': False, 'registrado_no_portao': False, 'caso': caso})
            escrever(self.raiz / 'revisao-dirigida-candidatos.json', self._pacote_revisao(caso_id, aq, al, sel))
            for c in plano['cenas']:
                print(f"E411 CENA {c['ordem']:02d} {c['unidade']} {c['de_q'] / 30:5.1f}-{c['ate_q'] / 30:5.1f}s {'*' if c['central'] else ' '} {c['texto']}", flush=True)
                for p in c['planos']:
                    print(f"E411    {p['tipo']:10s} {(p['ate_q'] - p['de_q']) / 30:4.1f}s {p.get('fonte', p.get('estado'))} {p.get('licenca', '')} | {str(p.get('titulo') or (p.get('lugar') or {}).get('titulo') or '')[:80]} | {p.get('nivel_triagem', '')} {p.get('nota_triagem', '')}", flush=True)
        escrever(self.raiz / 'resultado.json', out)
        escrever(self.raiz / 'diario.json', self.diario)
        print('E411 RESULTADO ' + json.dumps({k: v for k, v in out.items() if k not in ('historico', 'limites', 'schema')}, ensure_ascii=False, default=str), flush=True)
        return out

    @staticmethod
    def _pacote_revisao(caso_id, aq, al, sel):
        """Candidatos escolhidos, no formato canônico, prontos para a revisão visual autorizada."""
        out = {}
        for i in sel['sequencia']:
            for k, (_, a, b, _) in enumerate(al['escolha'].get(i, [])):
                at = aq.ativos[a]
                out.setdefault(f'n{i + 1}_1', {'candidatos': []})['candidatos'].append({'candidato': at['candidato'], 'inicios': [at['janelas'][b]['inicio_s'] or 0.0]})
        return {'publicar': False, 'cobertura_por_metadado': False, 'caso': caso_id, 'necessidades': out}


def executar(comando, saida, **kw):
    return Motor(saida, **kw).produzir(comando)
