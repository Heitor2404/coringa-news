"""E254: attempt a narrated >=60s private film only after real coverage."""
import json,math,shutil,subprocess,sys,wave
from pathlib import Path
from src.v4.formatos import ponte_cobertura_filme as P,filme_editorial as F,diretor_visual_e202 as D,legenda_sync as LS
from scripts.qa_documentario_curado_e218 import write,PUBLIC

def prever_tempos(case,chosen,*,minimo_s=60):
    """A feasible private preflight schedule, not a prediction of speech.
    Prefer ordinary cuts but never shorten reviewed evidence or reject a
    feasible duration simply because the provisional preferred cuts are short.
    """
    ids=[i for ch in case['chapters'] for i in ch['needs']]
    mins={i:math.ceil(chosen[i].get('min',1.4)*30-1e-6) for i in ids}
    caps={i:math.floor(chosen[i]['cap']*30+1e-6) for i in ids}
    if any(mins[i]>caps[i] for i in ids):raise ValueError('E254-TEMPO-PREFLIGHT')
    frames={i:max(mins[i],min(caps[i],108)) for i in ids}
    target=math.ceil(minimo_s*30-1e-6)
    if sum(caps.values())<target:raise ValueError('E254-CAPACIDADE-PREFLIGHT')
    # Use the remaining authenticated capacity where the draft speech is longer.
    # This is a scheduling heuristic, not measured narration or a new gate.
    by_id={i:ch for ch in case['chapters'] for i in ch['needs']}
    words={id(ch):len((ch.get('speech') or '').split()) for ch in case['chapters']}
    def rank(i):
        ch=by_id[i];w=words[id(ch)]
        return ((sum(frames[j] for j in ch['needs'])/w if w else float('inf')),frames[i])
    while sum(frames.values())<target:
        i=min((i for i in ids if frames[i]<caps[i]),key=rank)
        frames[i]+=1
    ends=[];total=0
    for ch in case['chapters']:
        total+=sum(frames[i] for i in ch['needs']);ends.append(total)
    return ends


# E406: documentary narration at NATURAL speed. The default Coringa voice is
# tuned for 45 s social spots (agile delivery + 1.1x tempo). For the >=60 s
# documentary format the measured voice ran 51.3 s for 141 words (run
# 48188664750): the acceleration, not the content, made it short. Same voice
# (Charon), same text; no pauses inserted, no text added, no picture stretched.
VOZ_DOCUMENTAL={'velocidade_gemini':1.0,'_estilo_separado':True,
    'estilo_gemini':'tom sério e envolvente de narrador de documentário de natureza brasileiro, ritmo natural e claro, sem pressa e sem pausas longas'}


def gate_sincronia(root,gate,sync,duration):
    """A failed or missing measured result cannot authorize any private render."""
    write(root/'sincronia-medida.json',sync)
    if sync.get('ok') is not True:
        (root/'props.json').unlink(missing_ok=True)
        write(root/'integral.json',{**gate,'motivo':'SINCRONIA_MEDIDA_REPROVADA',
            'duracao_voz':duration,'pronto_para_render_privado':False,'publicar':False})
        return False
    return True


def gate_direcao_short(root,gate,plan,*,phase):
    from src.v4.formatos.direcao_short_e306 import diagnosticar
    from src.v4.formatos.aderencia_motor_e405 import validar_plano
    policy=validar_plano(plan)
    write(root/('aderencia-plano-'+phase+'.json'),policy)
    if not policy['ok']:
        (root/'props.json').unlink(missing_ok=True)
        write(root/'integral.json',{**gate,'motivo':'E405-PLANO-NAO-CONFORME','pronto_para_tts':False,'pronto_para_render_privado':False,'publicar':False})
        return False
    diagnostic=diagnosticar(plan)
    write(root/('direcao-short-'+phase+'.json'),diagnostic)
    if not diagnostic['pronto_para_analise_visual']:
        (root/'props.json').unlink(missing_ok=True)
        write(root/'integral.json',{**gate,'motivo':'REPLANEJAR_DIRECAO_SHORT',
            'pronto_para_tts':False,'pronto_para_render_privado':False,'publicar':False})
        return False
    return True


def pre_voz(root):
    """Canonical pre-voice stages (coverage gate, verified script, preflight).
    Shared by the integral flow and the offline post-voice rehearsal; returns
    the context for the voice stage or None after writing the blocking reason."""
    report=json.loads((root/'revisao.json').read_text())
    # A retry cannot inherit a recovery request or renderable props from an earlier run.
    (root/'lacunas-recuperacao-e405.json').unlink(missing_ok=True)
    (root/'props.json').unlink(missing_ok=True)
    (root/'motion-alternative-props.json').unlink(missing_ok=True)
    (root/'motion-alternative-identity.json').unlink(missing_ok=True)
    (root/'motion-postvoice.json').unlink(missing_ok=True)
    (root/'motion-original-props.json').unlink(missing_ok=True)
    (root/'motion-original-identity.json').unlink(missing_ok=True)
    (root/'motion-supplements.json').unlink(missing_ok=True)
    (root/'autocorrecao-documental.json').unlink(missing_ok=True)
    for nome in ('recuperacao-pos-narracao.json','replanejamento-temporal.json','sincronia-afirmacoes.json','fala-verificada-e405.json','narracao48k-original.wav','narracao48k-raw-original.wav','audio-master-original.json'):
        (root/nome).unlink(missing_ok=True)
    # A new execution must not inherit stale audio from an earlier failed attempt.
    for nome in ('narracao48k-raw.wav','narracao48k.wav','audio-master.json','narracao.json','sincronia-medida.json','titulo-selecionado.json','plano-adaptativo-e405.json','roteiro-factual-e405.json'):
        (root/nome).unlink(missing_ok=True)
    shutil.rmtree(root/'voz-recuperacao',ignore_errors=True)
    shutil.rmtree(root/'voz-preservada-corte-e409',ignore_errors=True)  # E409: never a stale cut
    # E406: planner-derived explanatory obligations (validated against the brief).
    from src.v4.formatos import narrativa_evidencia_e406 as NE
    report=NE.aplicar_derivados(report,NE.ler_derivados(root))
    case=report['case']
    import os
    # E405 4ª rodada (Tarefa C): the canonical script may only voice VERIFIED
    # facts. Chapters with unverified facts leave the script (speech never
    # rewritten); the existing bridge/capacity/preflight gates decide the rest.
    if os.getenv('CORINGA_E405_CANONICAL')=='1':
        vf_path=root/'verificacao-factual.json'
        if not vf_path.is_file():
            write(root/'integral.json',{'motivo':'E405-VERIFICACAO-FACTUAL-AUSENTE','pronto_para_tts':False,'pronto_para_render_privado':False,'publicar':False});return None
        from src.v4 import verificacao_factual_e405 as VF
        report,case,factual=VF.restringir_relatorio(report,json.loads(vf_path.read_text()))
        write(root/'roteiro-factual-e405.json',factual)
        if factual['roteiro_vazio']:
            write(root/'integral.json',{'motivo':'E405-SEM-AFIRMACOES-VERIFICADAS','roteiro_factual':factual,'pronto_para_tts':False,'pronto_para_render_privado':False,'publicar':False})
            print('E254 SEM AFIRMACOES VERIFICADAS',json.dumps(factual['capitulos_removidos'],ensure_ascii=False)[:600],flush=True);return None
    evidence=root/'entregas_verificadas.json'
    entregas=json.loads(evidence.read_text()) if evidence.is_file() else {}
    candidates=entregas.get('complementos_revisados')
    if 'revisoes_complemento' in entregas or 'fontes_complemento' in entregas:
        from src.v4.formatos import complemento_integral_e314 as E
        if candidates is not None or entregas.get('animacoes'):
            raise ValueError('E403-ROTAS-CONCORRENTES')
        packets,audit=E.selecionar_registrados(report,entregas.get('revisoes_complemento') or {},entregas.get('fontes_complemento') or {})
        write(root/'roteamento-complementos.json',audit)
        candidates=list(packets.values())
    # E409: verified data-scene segments (run-local registration, byte checked).
    from src.v4.formatos import cena_dados_e409 as CD
    CD.RAIZ['raiz']=str(root)
    from src.v4.formatos.plano_adaptativo_e405 import choose
    # E413: finished expansions (content-addressed store) are optional inputs.
    indice=None
    if os.getenv('CORINGA_RECUPERACAO_STORE'):
        from src.v4.formatos.expansao_e413 import Indice
        indice=Indice(os.environ['CORINGA_RECUPERACAO_STORE'])
    def bridge(r,c,**kw):
        return P.preparar_cobertura(r,c,expansoes=indice,atlas=entregas.get('atlas'),progressao=entregas.get('progressao'),animacoes=entregas.get('animacoes'),complementos_revisados=candidates,**kw)
    # The chosen cut is deliberately a subset of the evidence portfolio.
    # Recovery must consult the full fact-verified brief, not the reduced cut.
    recovery_case,recovery_tri=case,report['triagem']
    original_report=report
    report,case,chosen,gate,editorial=choose(report,case,bridge)
    # E415: only the selected portfolio can spend generation capacity. Reuse
    # available masters first, then replan once before narration is frozen.
    # Post-voice exact-plan replay never starts a new Wan job.
    if os.getenv('CORINGA_E441_WAN_AUDIT')=='1':
        from scripts.e415_selected_wan import audit_only
        write(root/'wan-audit-e441.json',audit_only(chosen))
    if indice is not None and os.getenv('CORINGA_E415_WAN_PLAN','1')=='1' and os.getenv('CORINGA_E406_SEM_NOVA_VOZ')!='1':
        from scripts.e415_selected_wan import from_environment
        recovery=from_environment(chosen,index=indice,allow_new=gate.get('pronto_para_tts') is True)
        if recovery is not None:
            write(root/'wan-selecionado-e415.json',recovery)
            if any(r['status']=='MASTER_READY' for r in recovery['rows']):
                indice=Indice(os.environ['CORINGA_RECUPERACAO_STORE'])
                report,case,chosen,gate,editorial=choose(original_report,recovery_case,bridge)
    write(root/'plano-adaptativo-e405.json',editorial)
    (root/'lacunas-recuperacao-e405.json').unlink(missing_ok=True)
    if not gate.get('pronto_para_tts') and report.get('asset_first') is not None:
        # §737 C2: return the gap to the single director (needs, missing time,
        # rejected alternatives, decided action) for the next acquisition
        # session; nothing is re-run here and no coverage is credited.
        from src.v4.formatos import asset_first_e405 as AFR
        write(root/'lacunas-recuperacao-e405.json',AFR.decisao_recuperacao(editorial,recovery_case,recovery_tri,gate))
    if os.getenv('CORINGA_E405_CANONICAL')=='1' and gate.get('pronto_para_tts'):
        falhas=VF.fala_verificada(case,report,json.loads(vf_path.read_text()))
        write(root/'fala-verificada-e405.json',{'publicar':False,'falhas':falhas,'ok':not falhas})
        if falhas:
            write(root/'integral.json',{**gate,'motivo':'E405-FALA-NAO-VERIFICADA','pronto_para_tts':False,'pronto_para_render_privado':False,'publicar':False});return None
    # P03: shared visual inventory (states explicit; potential native capacity never credited).
    from src.v4.operacao_e405 import inventario,rendimento_fontes
    write(root/'inventario-visual.json',inventario(root))
    write(root/'rendimento-fontes.json',rendimento_fontes(root))  # P04
    if gate.get('pronto_para_tts'):
        write(root/'titulo-selecionado.json',{'title':case['tema'],'case_id':case['id'],'publish':False})
    else:(root/'titulo-selecionado.json').unlink(missing_ok=True)
    write(root/'integral.json',{**gate,'pronto_para_render_privado':False,'publicar':False})
    write(root/'direcao-cobertura.json',gate['diagnostico_direcao'])
    if not gate['pronto_para_tts']:
        print('E254 COBERTURA INSUFICIENTE',gate,flush=True);return None
    # Test the existing structural gate before spending TTS.
    try:
        predicted=prever_tempos(case,chosen)
        pre=P.plano(case,chosen,predicted)
    except ValueError as e:
        write(root/'integral.json',{**gate,'pronto_para_tts':False,'motivo':str(e)});return None
    from src.v4.formatos.direcao_visual_e422 import sequence_findings
    visual_issues=sequence_findings(pre['shots'])
    write(root/'direcao-visual-e422.json',{'publish':False,'issues':visual_issues,'art_approval':False})
    if visual_issues:
        write(root/'integral.json',{**gate,'pronto_para_tts':False,'pronto_para_render_privado':False,'motivo':'E422-DIRECAO-VISUAL-REPLANEJAR','bloqueios':visual_issues})
        return None
    check=F.avaliar(pre)
    write(root/'preflight.json',check)
    if pre['duracao']<60 or not check['pronto']:
        write(root/'integral.json',{**gate,'pronto_para_tts':False,'motivo':'PREFLIGHT_FILME','bloqueios':check['bloqueios']})
        return None
    if not gate_direcao_short(root,gate,pre,phase='preflight'):return None
    if '--somente-preflight' in sys.argv[2:] and '--ensaio-pos-voz' not in sys.argv[2:]:
        write(root/'integral.json',{**gate,'somente_preflight':True,
            'tempo_provisorio_s':pre['duracao'],'pronto_para_render_privado':False,
            'voz_gerada':False,'publicar':False})
        return None
    return {'report':report,'case':case,'chosen':chosen,'gate':gate,'bridge':bridge,'entregas':entregas,
            'vf_path':root/'verificacao-factual.json'}


def selecionar_preservando_voz(root):
    """E407: a narration already recorded for the script the generic planner
    selects is KEPT (its real timing is then judged by the post-voice joint
    solver, the authority). Measured sentence durations steer the selection
    only when that recording cannot be reused (changed script, new pauta)
    and always steer acquisition. Without this, the measurement itself
    changed the script of run 8 and forced a new voice (run 48622138653)."""
    import os
    from src.v4.formatos import duracoes_medidas_e407 as DM
    from src import voz
    preservada=root/'voz-preservada'/'narracao48k-raw.wav'
    dm=os.environ.get(DM.ENV)
    if not dm or not preservada.is_file():
        return pre_voz(root)
    os.environ.pop(DM.ENV)
    try:
        ctx=pre_voz(root)
    finally:
        os.environ[DM.ENV]=dm
    if ctx is not None:
        cenas=[{'fala':ch['speech']} for ch in ctx['case']['chapters']]
        try:
            ok=voz.medir_gravacao(preservada,cenas,cache=root/'voz-preservada'/'narracao-palavras-medidas.json') is not None
        except Exception:
            ok=False
        if ok:
            write(root/'selecao-voz-preservada-e407.json',{'publicar':False,'voz_preservada_reaproveitavel':True,'selecao':'GENERICA_COM_VOZ_EXISTENTE'})
            return ctx
    write(root/'selecao-voz-preservada-e407.json',{'publicar':False,'voz_preservada_reaproveitavel':False,'selecao':'DURACOES_MEDIDAS'})
    ctx=pre_voz(root)
    if ctx is not None:
        # E409: the measured-duration selection may differ from the recording
        # only by whole dropped sentences: cut them, never synthesize.
        cenas=[{'fala':ch['speech']} for ch in ctx['case']['chapters']]
        try:
            from src.v4.formatos import corte_voz_e409 as CV
            novo=CV.cortar(root,ctx['case'],[c['fala'] for c in cenas])
            if novo is not None and voz.medir_gravacao(novo,cenas,cache=novo.parent/'narracao-palavras-medidas.json') is not None:
                write(root/'selecao-voz-preservada-e407.json',{'publicar':False,'voz_preservada_reaproveitavel':True,'selecao':'DURACOES_MEDIDAS_COM_CORTE_E409',
                      'corte':json.loads((novo.parent/'corte-e409.json').read_text())})
        except Exception as exc:
            print('E409 CORTE DE VOZ NAO APLICADO',type(exc).__name__,str(exc)[:200],flush=True)
    return ctx


def main(*,root=None,ctx=None,preserved_audio=None):
    import os
    root=Path(sys.argv[1]) if root is None else Path(root)
    if preserved_audio is not None:
        if ctx is None or os.getenv('CORINGA_E406_SEM_NOVA_VOZ')!='1':
            raise ValueError('E412-EXTERNAL-VOICE-PRIVATE-REUSE-ONLY')
    if ctx is None:ctx=selecionar_preservando_voz(root)
    if ctx is None:return
    report,case,chosen,gate,bridge=ctx['report'],ctx['case'],ctx['chosen'],ctx['gate'],ctx['bridge']
    vf_path=ctx['vf_path']
    from src.v4.formatos import narrativa_evidencia_e406 as NE
    if os.getenv('CORINGA_E405_CANONICAL')=='1':
        from src.v4 import verificacao_factual_e405 as VF
    # E406: a narration already recorded for THIS exact script is re-measured
    # (word timestamps) instead of spending a new voice on a visual correction.
    # E407: the measured words of that recording are reused (same audio sha256,
    # same measurer) without a second transcription; the script is re-checked.
    import time
    from src import voz
    ensaio='--ensaio-pos-voz' in sys.argv[2:]
    sem_nova_voz=ensaio or os.getenv('CORINGA_E406_SEM_NOVA_VOZ')=='1'
    voz.TEMPOS.clear();t_voz=time.monotonic()
    cenas=[{'fala':ch['speech']} for ch in case['chapters']]
    preservada=root/'voz-preservada'/'narracao48k-raw.wav'
    cache_preservada=root/'voz-preservada'/'narracao-palavras-medidas.json'
    if preserved_audio is not None:
        preservada=Path(preserved_audio)
        cache_preservada=preservada.parent/'narracao-palavras-medidas.json'
    # E409: a sentence-only cut of the same recording (made at selection,
    # byte-identical to its manifest) replaces it; the script is re-checked.
    from src.v4.formatos import corte_voz_e409 as CV
    corte=root/CV.PASTA/'narracao48k-raw.wav'
    if preserved_audio is None and corte.is_file() and preservada.is_file():
        info=json.loads((root/CV.PASTA/'corte-e409.json').read_text())
        if info.get('origem_sha256')==CV._sha(preservada) and info.get('sha256')==CV._sha(corte) and info.get('tts') is False:
            preservada,cache_preservada=corte,root/CV.PASTA/'narracao-palavras-medidas.json'
    medicao='PALAVRAS_MEDIDAS'
    try:
        reaproveitada=voz.medir_gravacao(preservada,cenas,cache=cache_preservada) if preservada.is_file() else None
    except Exception as exc:
        # E407 ensaio: without the word measurer here, the chapter boundaries
        # MEASURED in the original run bound an envelope (robustness only;
        # never authorizes captions, sync or a film).
        fr=root/'voz-preservada'/'fronteiras-medidas.json'
        if not ensaio or not fr.is_file():raise
        reaproveitada=voz.envelope_medido(preservada,cenas,json.loads(fr.read_text())['fronteiras_fala'])
        medicao='ENVELOPE_FRONTEIRAS_MEDIDAS:'+type(exc).__name__
    write(root/'voz-reaproveitamento-e406.json',{'publicar':False,'gravacao_preservada':preservada.is_file(),'reaproveitada':reaproveitada is not None,
        'palavras_reutilizadas':bool(voz.TEMPOS.get('palavras_reutilizadas')),'medicao':medicao,'autoriza_filme':medicao=='PALAVRAS_MEDIDAS'})
    if reaproveitada is None and sem_nova_voz:
        write(root/'integral.json',{**gate,'motivo':'E406-ROTEIRO-MUDOU-NOVA-VOZ-NECESSARIA','pronto_para_render':False});return

    def autorizar_tts():
        """E407 (auditoria C): the TTS book is read only on the branch that
        really asks for a new voice, so a reused voice never leaves it unset."""
        if os.getenv('CORINGA_E405_CANONICAL')!='1':return None
        from src.v4 import orcamento_visao as OV
        tts=os.environ['CORINGA_TTS_AUTORIZACAO']
        t=OV.saldo(tts)
        livre=os.getenv('CORINGA_SEM_COTA_DOCUMENTAL')=='1'
        if not tts.startswith('tts-') or (livre and (t.get('politica')!='CONTABILIZACAO_SEM_COTA' or t['reservas_nao_liquidadas'])) or (not livre and ((t['limite_logico'],t['limite_operacoes'],t['max_operacoes_por_chamada'])!=(2,2,1) or min(t['saldo_logico'],t['saldo_operacoes'])<1)):
            raise ValueError('E405-TTS-LIVRO-INDISPONIVEL')
        return tts
    raw_audio=root/'narracao48k-raw.wav'
    audio=root/'narracao48k.wav'
    if reaproveitada is not None:
        wav,tempos,caps,dur=reaproveitada
    else:
        autorizar_tts()
        from src.v3 import previa_telegram
        previa_telegram.chat_autorizado()
        wav,tempos,caps,dur=voz.narrar(cenas,root/'voz',exigir_gemini=True,cfg=VOZ_DOCUMENTAL)
    subprocess.run(['ffmpeg','-v','error','-y','-i',str(wav),'-ar','48000','-ac','1',str(raw_audio)],check=True)
    medidas=voz.ler_medicao(cache_preservada,preservada) if reaproveitada is not None else voz.ler_medicao(root/'voz'/'palavras-medidas.json',wav)
    if medidas is not None:
        # same timeline (48 kHz mono resample of the measured file)
        voz.gravar_medicao(root/'narracao-palavras-medidas.json',raw_audio,medidas,'DERIVADA_DE_'+P.sha(wav)[:16])
    from scripts.audio_integral_e405 import master
    t_master=time.monotonic()
    master(raw_audio,audio,root/'audio-master.json')
    voz.TEMPOS['master_s']=round(time.monotonic()-t_master,3)
    with wave.open(str(audio)) as f:duration=f.getnframes()/f.getframerate()
    total=math.ceil(duration*30)
    if duration<60 or len(tempos)!=len(case['chapters']):
        write(root/'integral.json',{**gate,'motivo':'TEMPO_REAL_INSUFICIENTE','duracao_voz':duration,'pronto_para_render':False});return
    ends=[round(b*30) for a,b in tempos[:-1]]+[total]
    voz.TEMPOS['voz_total_s']=round(time.monotonic()-t_voz,3)
    # P12/P13 + E407 (auditoria A/B): ONE joint post-voice resolution (chapter
    # J/L cuts, per-claim sync, fewer reviewed shots, reviewed alternatives of
    # every chapter of a CUMULATIVE conflict) before any new voice.
    from src.v4.formatos import replanejamento_temporal_e405 as RT
    from src.v4.formatos import asset_first_e405 as AF
    t_solver=time.monotonic()
    vf=json.loads(vf_path.read_text()) if os.getenv('CORINGA_E405_CANONICAL')=='1' else None
    estado={'report':report}

    def fiel(c,r=None):
        if vf is None:return True
        sub,_=AF.subset(r or report,case,c['chapters'])
        return not VF.fala_verificada(c,sub,vf)

    def alternativas(indices):
        """Reviewed, unused alternatives of the claims of the conflicting
        chapters that ONE bridge cut admits together (no repeated window).
        Returns ({chapter: [(need, unit)]}, chosen with them, confirmar)
        where confirmar(case) re-runs the bridge on the final cut."""
        full=NE.aplicar_derivados(json.loads((root/'revisao.json').read_text()),NE.ler_derivados(root))
        if vf is not None:
            full,_,_=VF.restringir_relatorio(full,vf)
        # E406: the recovery sees the same shot slots as the chosen cut.
        full,_,_=NE.expandir_slots(full,full['case'])
        extras=RT.alternativas_revisadas(full,case,indices)
        if not extras:return None
        case2=RT.ampliar_capitulos(case,extras)
        r2,c2=AF.subset(full,case,case2['chapters'])
        # E407: the planner now targets the MEASURED duration of every spoken
        # claim (same lexicographic priorities; capacity is a later criterion).
        metas=RT.duracoes_faladas(case,estado['ends'],estado['words'])
        chosen2,_=bridge(r2,c2,metas_capitulos=metas)
        if not set(chosen2)>={i for ch in case['chapters'] for i in ch['needs']}:return None
        extras={k:[(i,u) for i,u in v if i in chosen2] for k,v in extras.items()}
        extras={k:v for k,v in extras.items() if v}
        if not extras:return None

        def confirmar(cf):
            rf,cff=AF.subset(full,case,cf['chapters'])
            chf,_=bridge(rf,cff,metas_capitulos=metas)
            needs={i for ch in cf['chapters'] for i in ch['needs']}
            if not set(chf)>=needs or any((chf[i]['min'],chf[i]['cap'])!=(chosen2[i]['min'],chosen2[i]['cap']) for i in needs if i in chosen2):
                return None
            estado['report_alt']=rf
            return chf
        estado['report_alt']=r2
        return extras,chosen2,confirmar

    def resolver(c,ch,e,words):
        estado['ends'],estado['words']=e,words
        return RT.recuperar_pos_voz(c,ch,e,words,tri={n['id']:n for n in report['triagem']},nucleo=c['editorial_asset_first']['core_units'],
                                    max_fracao_reconstrucao=AF.MAX_FRACAO_RECONSTRUCAO,alternativas=alternativas,
                                    fiel=lambda x:fiel(x,estado.get('report_alt') if {i for k in x['chapters'] for i in k['needs']}-ids_originais else None))
    ids_originais={n['id'] for n in report['triagem']}
    words_medidas=D.palavras_de_caps(caps)
    # E407: the MEASURED duration of every narrated sentence (real words only)
    # feeds the next planning/acquisition of this pauta (unchanged text only).
    from src.v4.formatos import duracoes_medidas_e407 as DM
    DM.gravar(root/DM.ARQUIVO,case,ends,words_medidas,audio_sha256=P.sha(raw_audio),medicao=medicao)
    res=resolver(case,chosen,ends,words_medidas)
    voz.TEMPOS['solver_pos_voz_s']=round(time.monotonic()-t_solver,3)
    temporal={**res['temporal'],'recuperacao':{'status':res['status'],'metodo':res.get('metodo'),'tentativas':res['tentativas']}}
    # Only after every reviewed visual combination fails, one reviewed textual
    # variant (new Gemini take; the first take stays intact). Never in the
    # offline rehearsal and never without an explicit TTS authorization.
    if res['status']!='SINCRONIZADO' and not sem_nova_voz and os.getenv('CORINGA_E405_CANONICAL')=='1':
        alternativa,ajustes=RT.variante_real(case,report,chosen,tempos,duration,vf)
        if alternativa is not None:
            retry=root/'voz-recuperacao'
            retry.mkdir(exist_ok=True)
            diag={'ajustes':ajustes,'aceita':False,'publicar':False}
            try:
                try:autorizar_tts()
                except ValueError:raise ValueError('AUTORIZACAO_TTS_INDISPONIVEL')
                wav2,tempos2,caps2,dur2=voz.narrar([{'fala':ch['speech']} for ch in alternativa['chapters']],retry,exigir_gemini=True,cfg=VOZ_DOCUMENTAL)
                raw2=retry/'narracao48k-raw.wav';audio2=retry/'narracao48k.wav'
                subprocess.run(['ffmpeg','-v','error','-y','-i',str(wav2),'-ar','48000','-ac','1',str(raw2)],check=True)
                master(raw2,audio2,retry/'audio-master.json')
                with wave.open(str(audio2)) as f:duration2=f.getnframes()/f.getframerate()
                if duration2<60 or len(tempos2)!=len(alternativa['chapters']):
                    raise ValueError('TEMPO_REAL_INSUFICIENTE')
                ends2=[round(b*30) for a,b in tempos2[:-1]]+[math.ceil(duration2*30)]
                res2=resolver(alternativa,chosen,ends2,D.palavras_de_caps(caps2))
                if res2['status']!='SINCRONIZADO':raise ValueError('VARIANTE_SEM_SINCRONIA')
                plano2=P.plano(res2['case'],res2['chosen'],res2['imagem_ends'],subdivisoes=res2['subdivisoes'])
                if not F.avaliar(plano2)['pronto']:raise ValueError('VARIANTE_PREFLIGHT_REPROVADO')
                # Keep both takes and their master reports for audit.
                shutil.copyfile(audio,root/'narracao48k-original.wav')
                shutil.copyfile(raw_audio,root/'narracao48k-raw-original.wav')
                shutil.copyfile(root/'audio-master.json',root/'audio-master-original.json')
                shutil.copyfile(raw2,raw_audio)
                shutil.copyfile(audio2,audio)
                shutil.copyfile(retry/'audio-master.json',root/'audio-master.json')
                med2=voz.ler_medicao(retry/'palavras-medidas.json',wav2)
                if med2 is not None:voz.gravar_medicao(root/'narracao-palavras-medidas.json',raw_audio,med2,'DERIVADA_DE_'+P.sha(wav2)[:16])
                tempos,caps,duration,ends,res=tempos2,caps2,duration2,ends2,res2
                temporal={**res2['temporal'],'narracao_preservada':False,'recuperacao_textual':ajustes,'anterior':temporal}
                diag['aceita']=True
            except Exception as exc:
                diag['motivo']=type(exc).__name__+':'+str(exc)[:180]
            write(root/'recuperacao-pos-narracao.json',diag)
        else:
            write(root/'recuperacao-pos-narracao.json',{'publicar':False,'aceita':False,'motivo':'SEM_VARIANTE_VERIFICADA_COMPATIVEL_COM_TEMPO_E_60S'})
    elif res['status']!='SINCRONIZADO':
        write(root/'recuperacao-pos-narracao.json',{'publicar':False,'aceita':False,'motivo':'NAO_AVALIAVEL_SEM_NOVA_VOZ' if sem_nova_voz else 'FLUXO_NAO_CANONICO'})
    write(root/'tempos-voz-e407.json',{'publicar':False,**voz.TEMPOS})
    write(root/'replanejamento-temporal.json',temporal)
    condicional=None
    if res['status']!='SINCRONIZADO':
        write(root/'sincronia-afirmacoes.json',{'status':'SINCRONIA_INCOMPLETA','tentativas':res['tentativas']})
        write(root/'integral.json',{**gate,'motivo':'FALA_EXCEDE_EVIDENCIA_REPLANEJAR','capitulos_a_corrigir':res['temporal'].get('capitulos_a_corrigir') or [],
            'conflitos_cumulativos':res['temporal'].get('conflitos_cumulativos') or [],'tentativas':res['tentativas'],
            'duracao_voz':duration,'voz_preservada':True,'proxima_acao':'COMPLEMENTO_OU_AJUSTE_SELETIVO_DA_FALA','pronto_para_render':False})
        # E407 ensaio: keep evaluating the LATER gates on the closest repaired
        # cut (claims that still do not fit keep chapter-level timing), so all
        # blockers surface in one offline pass. Conditional; never authorizes.
        dg=res.get('diagnostico') if ensaio else None
        a_dg=RT.fronteiras_capitulos(dg['case'],dg['chosen'],ends)[0] if dg else None
        if a_dg is None:return
        s_dg,_=RT.subdivisoes_por_afirmacao(dg['case'],dg['chosen'],ends,words_medidas,imagem_ends=a_dg)
        case,chosen,adjusted,subdivisoes=dg['case'],dg['chosen'],a_dg,s_dg
        condicional={'publicar':False,'autoriza':False,'bloqueio_anterior':'FALA_EXCEDE_EVIDENCIA_REPLANEJAR',
                     'conflitos_restantes':next((x.get('conflitos_restantes') for x in reversed(res['tentativas']) if x.get('conflitos_restantes')),None)}
        write(root/'ensaio-condicional-e407.json',condicional)
        res={**res,'metodo':'DIAGNOSTICO_CONDICIONAL'}
    else:
        case,chosen,adjusted,subdivisoes=res['case'],res['chosen'],res['imagem_ends'],res['subdivisoes']
    if 'report_alt' in estado and res['metodo'].startswith('ALTERNATIVAS'):report=estado['report_alt']
    claim_sync={'schema':'coringa.sincronia_afirmacao.v1','publish':False,'status':'SINCRONIZADO' if condicional is None else 'CONDICIONAL','metodo':res['metodo'],'tentativas':res['tentativas']}
    # Prefer a cut inside a real pause only when the same joint factual and
    # capacity constraints still pass. Do not change speech or retry TTS.
    from src.v4.formatos import ritmo_narrado_e407 as R407
    from src.v4.formatos.fiscal_progressao import revisar_ganho_semantico
    ritmo=R407.medir(LS.mascara_fala(LS.energia(audio)),D.palavras_de_caps(caps))
    ritmo['cut_selection']='ORIGINAL'
    if any(x['safe_cut'] for x in ritmo['intervals']):
        er,sr,rr=RT.sincronia_conjunta(case,chosen,ends,D.palavras_de_caps(caps),ritmo=ritmo)
        if er is not None and rr['preferencias_ritmo_quadros']!=rr['alvos_fala_quadros']:
            try:
                candidate=P.plano(case,chosen,er,subdivisoes=sr)
                if F.avaliar(candidate)['pronto']:
                    adjusted,subdivisoes=er,sr
                    claim_sync={**claim_sync,**rr,'metodo':'SINCRONIA_CONJUNTA_RITMO_E407'}
                    ritmo['cut_selection']='REVIEWED_PAUSE_PREFERENCE'
            except (ValueError,KeyError,TypeError):
                ritmo['cut_selection']='ORIGINAL_CANDIDATE_INVALID'
    write(root/'ritmo-narrado-e407.json',ritmo)
    write(root/'sincronia-afirmacoes.json',claim_sync)
    try:plan=P.plano(case,chosen,adjusted,subdivisoes=subdivisoes)
    except ValueError as e:
        write(root/'integral.json',{**gate,'motivo':str(e),'duracao_voz':duration,'pronto_para_render':False});return
    write(root/'plano.json',plan)
    write(root/'ganho-narrativo-e407.json',{'publish':False,'diagnostics':revisar_ganho_semantico(plan)})
    from src.v4.formatos.direcao_visual_e422 import sequence_findings
    real_issues=sequence_findings(plan['shots'])
    if real_issues:
        write(root/'integral.json',{**gate,'motivo':'E424-DIRECAO-REAL-REPLANEJAR','bloqueios':real_issues,'pronto_para_render':False});return
    check=F.avaliar(plan);write(root/'preflight-real.json',check)
    if not check['pronto']:
        write(root/'integral.json',{**gate,'motivo':'PREFLIGHT_REAL','bloqueios':check['bloqueios'],'pronto_para_render':False});return
    if not gate_direcao_short(root,gate,plan,phase='real'):return
    result=F.preparar(plan,root/'documental',PUBLIC)
    props=json.loads(Path(result['props']).read_text())
    props['private_review_only']=True
    props['documentary_text_probe']=True
    shutil.copyfile(root/'documental'/'identidade-documental.json',root/'identidade-documental.json')
    words=D.palavras_de_caps(caps);groups=[]
    contexto = {'titulo': case.get('tema'), 'narracao': {'fatos': case.get('fatos', [])}}
    words = LS.marcar_fronteiras(words,[ch['speech'] for ch in case['chapters']])
    words = LS.destacar_atlas(words, contexto, maximo=3)
    words,alignment=LS.alinhar_documental(words,audio,maximo=3)
    write(root/'realinhamento.json',alignment)
    h=P.sha(audio)
    write(root/'narracao.json',{'audio_sha256':h,'duration_s':duration,'words':words,'publish':False})
    sync=LS.conferir(root/'narracao.json',audio,maximo=3)
    if ensaio and medicao!='PALAVRAS_MEDIDAS':
        # envelope words cannot prove measured sync: recorded, not a blocker of the rehearsal
        write(root/'sincronia-medida.json',{**sync,'ok_ensaio':'NAO_AVALIAVEL_ENVELOPE'})
    elif not gate_sincronia(root,gate,sync,duration):return
    for g in LS.grupos(words,maximo=3):
        ws=words[g['i0']:g['i0']+g['n']]
        a=max(0,g['ini']);b=min(duration,g['fim'])
        if groups:a=max(a,groups[-1]['end'])
        # one highlighted word per caption group (adjacent keywords in the
        # same group would both be highlighted; the caption contract allows one)
        vistos=0;grupo=[]
        for w in ws:
            hl=bool(w['hl']) and not vistos;vistos+=hl;grupo.append({'w':w['w'],'hl':hl})
        if b>a:groups.append({'start':a,'end':b,'words':grupo})
    asset='e202/'+h+'.wav'
    (PUBLIC/'e202').mkdir(exist_ok=True);shutil.copyfile(audio,PUBLIC/asset)
    if medicao=='PALAVRAS_MEDIDAS':
        from src.v4.formatos.legenda_cinematografica_e409 import anexar_tempos
        groups=anexar_tempos(groups,words,duration,contexto)
    props=D.anexar_audio_documental(props,asset,groups,PUBLIC,'PALAVRAS_MEDIDAS')
    # Private integral selection after authenticated voice alignment.
    # Only the owner-approved anchored composition may enter the render;
    # retain original and candidate artifacts, without publication authority.
    if plan.get('motion_claims') and case.get('motion_private_alternatives') is not False:
        from src.v4.formatos.motion_postvoice_e3889 import preparar_alternativa,identidade_alternativa,selecionar_ancorados_aprovados
        alternative,motion_report=preparar_alternativa(case,plan,props,words,sync,PUBLIC)
        if alternative is not None:
            identity=json.loads((root/'identidade-documental.json').read_text())
            try:
                manifest=identidade_alternativa(props,alternative,identity,motion_report)
            except (ValueError,KeyError,TypeError) as e:
                motion_report.update(alternative_rejected=True,reason=str(e),render_authorized=False)
            else:
                write(root/'motion-alternative-identity.json',manifest)
                write(root/'motion-alternative-props.json',alternative)
                try:
                    selected,selected_manifest=selecionar_ancorados_aprovados(props,alternative,identity,motion_report)
                except (ValueError,KeyError,TypeError) as e:
                    motion_report.update(selection_rejected=True,selection_reason=str(e))
                else:
                    if selected is not None:
                        write(root/'motion-original-props.json',props)
                        write(root/'motion-original-identity.json',identity)
                        props=selected
                        write(root/'identidade-documental.json',selected_manifest)
                        motion_report['applied_private_scenes']=[r['id'] for r in selected_manifest['routes'] if r.get('route')=='NATIVE_CHART_ALTERNATIVE']
        write(root/'motion-postvoice.json',motion_report)
    if plan.get('motion_supplement_claims') and case.get('motion_private_alternatives') is not False:
        from src.v4.formatos.motion_postvoice_e3889 import preparar_suplementos
        identity=json.loads((root/'identidade-documental.json').read_text())
        candidate,manifest,supplement_report=preparar_suplementos(case,plan,props,identity,words,sync,PUBLIC)
        write(root/'motion-supplements.json',supplement_report)
        if supplement_report['applied_private_scenes']:
            if not (root/'motion-original-props.json').exists():
                write(root/'motion-original-props.json',props)
                write(root/'motion-original-identity.json',identity)
            props=candidate
            write(root/'identidade-documental.json',manifest)
    from src.v4.formatos.foco_postvoice_e407 import prepare as prepare_focus
    identity=json.loads((root/'identidade-documental.json').read_text())
    focused,focus_identity,focus_report=prepare_focus(plan,props,identity,words,sync,PUBLIC)
    write(root/'focus-postvoice.json',focus_report)
    if focus_report['applied']:
        write(root/'focus-original-props.json',props)
        write(root/'focus-original-identity.json',identity)
        props=focused
        write(root/'identidade-documental.json',focus_identity)
    write(root/'props.json',props)
    if ensaio:
        # offline rehearsal: structural composition only; render and approval stay with the owner
        write(root/'integral.json',{**gate,'pronto_para_render_privado':False,'ensaio_pos_voz':True,'condicional':condicional is not None,
            'medicao':medicao,'duracao_voz':duration,'publicar':False});return
    write(root/'integral.json',{**gate,'pronto_para_render_privado':True,'duracao_voz':duration,'sincronia_medida_ok':True,'publicar':False})
if __name__=='__main__':main()
