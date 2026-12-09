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


def main():
    root=Path(sys.argv[1]);report=json.loads((root/'revisao.json').read_text())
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
            write(root/'integral.json',{'motivo':'E405-VERIFICACAO-FACTUAL-AUSENTE','pronto_para_tts':False,'pronto_para_render_privado':False,'publicar':False});return
        from src.v4 import verificacao_factual_e405 as VF
        report,case,factual=VF.restringir_relatorio(report,json.loads(vf_path.read_text()))
        write(root/'roteiro-factual-e405.json',factual)
        if factual['roteiro_vazio']:
            write(root/'integral.json',{'motivo':'E405-SEM-AFIRMACOES-VERIFICADAS','roteiro_factual':factual,'pronto_para_tts':False,'pronto_para_render_privado':False,'publicar':False})
            print('E254 SEM AFIRMACOES VERIFICADAS',json.dumps(factual['capitulos_removidos'],ensure_ascii=False)[:600],flush=True);return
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
    from src.v4.formatos.plano_adaptativo_e405 import choose
    def bridge(r,c):
        return P.preparar_cobertura(r,c,atlas=entregas.get('atlas'),progressao=entregas.get('progressao'),animacoes=entregas.get('animacoes'),complementos_revisados=candidates)
    # The chosen cut is deliberately a subset of the evidence portfolio.
    # Recovery must consult the full fact-verified brief, not the reduced cut.
    recovery_case,recovery_tri=case,report['triagem']
    report,case,chosen,gate,editorial=choose(report,case,bridge)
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
            write(root/'integral.json',{**gate,'motivo':'E405-FALA-NAO-VERIFICADA','pronto_para_tts':False,'pronto_para_render_privado':False,'publicar':False});return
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
        print('E254 COBERTURA INSUFICIENTE',gate,flush=True);return
    # Test the existing structural gate before spending TTS.
    try:
        predicted=prever_tempos(case,chosen)
        pre=P.plano(case,chosen,predicted)
    except ValueError as e:
        write(root/'integral.json',{**gate,'pronto_para_tts':False,'motivo':str(e)});return
    check=F.avaliar(pre)
    write(root/'preflight.json',check)
    if pre['duracao']<60 or not check['pronto']:
        write(root/'integral.json',{**gate,'pronto_para_tts':False,'motivo':'PREFLIGHT_FILME','bloqueios':check['bloqueios']})
        return
    if not gate_direcao_short(root,gate,pre,phase='preflight'):return
    if '--somente-preflight' in sys.argv[2:]:
        write(root/'integral.json',{**gate,'somente_preflight':True,
            'tempo_provisorio_s':pre['duracao'],'pronto_para_render_privado':False,
            'voz_gerada':False,'publicar':False})
        return
    import os
    # E406: a narration already recorded for THIS exact script is re-measured
    # (word timestamps) instead of spending a new voice on a visual correction.
    from src import voz
    preservada=root/'voz-preservada'/'narracao48k-raw.wav'
    reaproveitada=voz.medir_gravacao(preservada,[{'fala':ch['speech']} for ch in case['chapters']]) if preservada.is_file() else None
    write(root/'voz-reaproveitamento-e406.json',{'publicar':False,'gravacao_preservada':preservada.is_file(),'reaproveitada':reaproveitada is not None})
    if reaproveitada is None and os.getenv('CORINGA_E406_SEM_NOVA_VOZ')=='1':
        write(root/'integral.json',{**gate,'motivo':'E406-ROTEIRO-MUDOU-NOVA-VOZ-NECESSARIA','pronto_para_render':False});return
    if reaproveitada is None and os.getenv('CORINGA_E405_CANONICAL')=='1':
        from src.v4 import orcamento_visao as OV
        tts=os.environ['CORINGA_TTS_AUTORIZACAO']
        t=OV.saldo(tts)
        livre=os.getenv('CORINGA_SEM_COTA_DOCUMENTAL')=='1'
        if not tts.startswith('tts-') or (livre and (t.get('politica')!='CONTABILIZACAO_SEM_COTA' or t['reservas_nao_liquidadas'])) or (not livre and ((t['limite_logico'],t['limite_operacoes'],t['max_operacoes_por_chamada'])!=(2,2,1) or min(t['saldo_logico'],t['saldo_operacoes'])<1)):
            raise ValueError('E405-TTS-LIVRO-INDISPONIVEL')
    if reaproveitada is not None:
        wav,tempos,caps,dur=reaproveitada
    else:
        from src.v3 import previa_telegram
        previa_telegram.chat_autorizado()
        wav,tempos,caps,dur=voz.narrar([{'fala':ch['speech']} for ch in case['chapters']],root/'voz',exigir_gemini=True,cfg=VOZ_DOCUMENTAL)
    raw_audio=root/'narracao48k-raw.wav'
    audio=root/'narracao48k.wav'
    subprocess.run(['ffmpeg','-v','error','-y','-i',str(wav),'-ar','48000','-ac','1',str(raw_audio)],check=True)
    from scripts.audio_integral_e405 import master
    master(raw_audio,audio,root/'audio-master.json')
    with wave.open(str(audio)) as f:duration=f.getnframes()/f.getframerate()
    total=math.ceil(duration*30)
    if duration<60 or len(tempos)!=len(case['chapters']):
        write(root/'integral.json',{**gate,'motivo':'TEMPO_REAL_INSUFICIENTE','duracao_voz':duration,'pronto_para_render':False});return
    ends=[round(b*30) for a,b in tempos[:-1]]+[total]
    # P12: replan image cut points against the MEASURED narration (J/L cut,
    # bounded, within reviewed capacity) instead of abandoning the film.
    # P13: bind each claim's evidence to its measured sentence interval.
    from src.v4.formatos import replanejamento_temporal_e405 as RT
    adjusted,temporal=RT.fronteiras_capitulos(case,chosen,ends)
    if adjusted is None:
        # Recovery step 2-3: reuse reviewed alternatives of the same claims and
        # re-run the canonical bridge (global plan) before giving up. The voice
        # is preserved; nothing is stretched.
        full=NE.aplicar_derivados(json.loads((root/'revisao.json').read_text()),NE.ler_derivados(root))
        if os.getenv('CORINGA_E405_CANONICAL')=='1':
            full,_,_=VF.restringir_relatorio(full,json.loads(vf_path.read_text()))
        # E406: the recovery sees the same shot slots as the chosen cut.
        full,_,_=NE.expandir_slots(full,full['case'])
        deficit=[k for k,c in enumerate(temporal['capitulos']) if c['deficit_quadros']>RT.MAX_DESVIO_CAPITULO]
        extras=RT.alternativas_revisadas(full,case,deficit)
        temporal['recuperacao']={'alternativas_revisadas':{str(k):[i for i,_ in v] for k,v in extras.items()}}
        if extras:
            from src.v4.formatos import asset_first_e405 as AF
            case2=RT.ampliar_capitulos(case,extras)
            r2,c2=AF.subset(full,case,case2['chapters'])
            chosen2,gate2=bridge(r2,c2)
            if set(chosen2)>={i for ch in c2['chapters'] for i in ch['needs']} and (os.getenv('CORINGA_E405_CANONICAL')!='1' or not VF.fala_verificada(c2,r2,json.loads(vf_path.read_text()))):
                adjusted,t2=RT.fronteiras_capitulos(c2,chosen2,ends)
                temporal['recuperacao'].update(status=t2['status'],fronteiras_imagem=t2.get('fronteiras_imagem'))
                if adjusted is not None:case,chosen,report=c2,chosen2,r2
    # Only after visual alternatives fail, attempt one reviewed textual variant.
    # Gemini regenerates the whole narration; the first take remains intact.
    if adjusted is None and os.getenv('CORINGA_E405_CANONICAL')=='1' and os.getenv('CORINGA_E406_SEM_NOVA_VOZ')!='1':
        alternativa,ajustes=RT.variante_real(case,report,chosen,tempos,duration,json.loads(vf_path.read_text()))
        if alternativa is not None:
            retry=root/'voz-recuperacao'
            retry.mkdir(exist_ok=True)
            diag={'ajustes':ajustes,'aceita':False,'publicar':False}
            try:
                saldo=OV.saldo(tts)
                if (livre and saldo.get('reservas_nao_liquidadas')) or (not livre and min(saldo['saldo_logico'],saldo['saldo_operacoes'])<1):
                    raise ValueError('AUTORIZACAO_TTS_INDISPONIVEL')
                wav2,tempos2,caps2,dur2=voz.narrar([{'fala':ch['speech']} for ch in alternativa['chapters']],retry,exigir_gemini=True,cfg=VOZ_DOCUMENTAL)
                raw2=retry/'narracao48k-raw.wav';audio2=retry/'narracao48k.wav'
                subprocess.run(['ffmpeg','-v','error','-y','-i',str(wav2),'-ar','48000','-ac','1',str(raw2)],check=True)
                master(raw2,audio2,retry/'audio-master.json')
                with wave.open(str(audio2)) as f:duration2=f.getnframes()/f.getframerate()
                if duration2<60 or len(tempos2)!=len(alternativa['chapters']):
                    raise ValueError('TEMPO_REAL_INSUFICIENTE')
                ends2=[round(b*30) for a,b in tempos2[:-1]]+[math.ceil(duration2*30)]
                adjusted2,temporal2=RT.fronteiras_capitulos(alternativa,chosen,ends2)
                if adjusted2 is None:raise ValueError('VARIANTE_AINDA_EXCEDE_CAPACIDADE')
                subs2,sync2=RT.subdivisoes_por_afirmacao(alternativa,chosen,ends2,D.palavras_de_caps(caps2),imagem_ends=adjusted2)
                if sync2['status']!='SINCRONIZADO':raise ValueError('VARIANTE_SEM_SINCRONIA')
                plano2=P.plano(alternativa,chosen,adjusted2,subdivisoes=subs2)
                if not F.avaliar(plano2)['pronto']:raise ValueError('VARIANTE_PREFLIGHT_REPROVADO')
                # Keep both takes and their master reports for audit.
                shutil.copyfile(audio,root/'narracao48k-original.wav')
                shutil.copyfile(raw_audio,root/'narracao48k-raw-original.wav')
                shutil.copyfile(root/'audio-master.json',root/'audio-master-original.json')
                shutil.copyfile(raw2,raw_audio)
                shutil.copyfile(audio2,audio)
                shutil.copyfile(retry/'audio-master.json',root/'audio-master.json')
                case,tempos,caps,duration,ends,adjusted=alternativa,tempos2,caps2,duration2,ends2,adjusted2
                temporal2.update(narracao_preservada=False,recuperacao_textual=ajustes,anterior=temporal)
                temporal=temporal2
                diag['aceita']=True
            except Exception as exc:
                diag['motivo']=type(exc).__name__+':'+str(exc)[:180]
            write(root/'recuperacao-pos-narracao.json',diag)
        else:
            write(root/'recuperacao-pos-narracao.json',{'publicar':False,'aceita':False,'motivo':'SEM_VARIANTE_VERIFICADA_COMPATIVEL_COM_TEMPO_E_60S'})
    write(root/'replanejamento-temporal.json',temporal)
    if adjusted is None:
        write(root/'integral.json',{**gate,'motivo':'FALA_EXCEDE_EVIDENCIA_REPLANEJAR','capitulos_a_corrigir':temporal['capitulos_a_corrigir'],'duracao_voz':duration,'voz_preservada':True,'proxima_acao':'COMPLEMENTO_OU_AJUSTE_SELETIVO_DA_FALA','pronto_para_render':False});return
    subdivisoes,claim_sync=RT.subdivisoes_por_afirmacao(case,chosen,ends,D.palavras_de_caps(caps),imagem_ends=adjusted)
    if claim_sync['status']!='SINCRONIZADO':
        # E406: one joint schedule for chapter AND claim boundaries (each with
        # its own tolerance); if still infeasible, use FEWER of the reviewed
        # shots of a claim (never stretch, freeze or retime; voice preserved).
        from src.v4.formatos import asset_first_e405 as AF
        palavras=D.palavras_de_caps(caps)
        tri_atual={n['id']:n for n in report['triagem']}
        case_r,reducao=RT.reduzir_planos_para_sincronia(case,chosen,ends,palavras,tri=tri_atual,max_fracao_reconstrucao=AF.MAX_FRACAO_RECONSTRUCAO,nucleo=case['editorial_asset_first']['core_units'])
        claim_sync={**claim_sync,'sincronia_conjunta':reducao}
        if case_r is not None:
            ends_r,subs_r,conj=RT.sincronia_conjunta(case_r,chosen,ends,palavras)
            r_r,_=AF.subset(report,case,case_r['chapters'])
            fiel=os.getenv('CORINGA_E405_CANONICAL')!='1' or not VF.fala_verificada(case_r,r_r,json.loads((root/'verificacao-factual.json').read_text()))
            if ends_r is not None and fiel:
                case,adjusted,subdivisoes=case_r,ends_r,subs_r
                claim_sync={**claim_sync,**conj,'status':'SINCRONIZADO','metodo':'SINCRONIA_CONJUNTA_E406'}
    write(root/'sincronia-afirmacoes.json',claim_sync)
    if claim_sync['status']!='SINCRONIZADO':
        # Never silently fall back to an even split disconnected from speech.
        write(root/'integral.json',{**gate,'motivo':'SINCRONIA_POR_AFIRMACAO_INCOMPLETA','capitulos':claim_sync['capitulos_sem_sincronia'],'duracao_voz':duration,'voz_preservada':True,'pronto_para_render':False});return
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
    if not gate_sincronia(root,gate,sync,duration):return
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
    write(root/'integral.json',{**gate,'pronto_para_render_privado':True,'duracao_voz':duration,'sincronia_medida_ok':True,'publicar':False})
if __name__=='__main__':main()
