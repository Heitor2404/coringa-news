"""Conservative source-bound ATLAS location resolver. No guessed coordinates."""
import hashlib,json,math,re
from pathlib import Path
from urllib.parse import urlsplit
from src.v4.contratos_editoriais_e405 import VERIFICADA

_COORD=r'([+-]?\d{1,3}\.\d{2,8})\s*°?\s*([NSEWLO])?'
_PAIR=re.compile(r'\b(?:latitude|lat)\s*[:=]?\s*'+_COORD+r'\s*[,;/|\s]+(?:longitude|lon|long)\s*[:=]?\s*'+_COORD+r'(?![\d.])',re.I)

def _sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def _coord(raw,hemi,axis):
    val=float(raw);h=(hemi or '').upper()
    if h and h not in ('NS' if axis=='lat' else 'EWLO'):raise ValueError('GEO-HEMISFERIO')
    if h:
        sign=-1 if h in 'SWO' else 1
        if val<0 and sign>0:raise ValueError('GEO-SINAL')
        val=abs(val)*sign
    if not math.isfinite(val) or abs(val)>=(84 if axis=='lat' else 180):raise ValueError('GEO-COORDENADA')
    return val

def resolve(n,case,root,verification):
    if (n.get('necessidade')!='territorio' or (n.get('solicitacao_atlas') or {}).get('objetivo')!='localizacao'
        or verification.get('publicar') is not False):return None
    name=str(n.get('sujeito') or '').strip()
    if not 4<=len(name)<=55 or not any(ch.isupper() for ch in name):return None
    if re.search(r'\b(?:outro|outros|qualquer|região|regiões|estuários|exemplo|comparar|trajeto|histórico)\b',name,re.I):return None
    if re.search(r'\b(?:comparar|trajeto|rota|históric[oa]|fronteira|limite|relevo|elevação|desnível)\b',n.get('mostrar',''),re.I):return None
    facts={x.get('id'):x for x in verification.get('afirmacoes') or []}
    if not n.get('fatos') or any(facts.get(f,{}).get('estado_verificacao')!=VERIFICADA for f in n['fatos']):return None
    root=Path(root);idx=root/'documentos-factuais'/'indice.json'
    if not idx.is_file():return None
    documents=json.loads(idx.read_text())
    if documents.get('publicar') is not False:return None
    name_rx=re.compile(r'(?<!\w)'+r'\s+'.join(re.escape(x) for x in name.split())+r'(?!\w)',re.I)
    matches=[]
    for fid in n['fatos']:
        for ev in facts[fid].get('evidencia_documental') or []:
            url=ev.get('url') or '';host=urlsplit(url)
            if (host.scheme!='https' or not host.hostname or host.username or host.password or host.port not in (None,443)
                or not host.hostname.endswith(('.gov','.edu','.gov.br','.gov.uk','.gc.ca','.europa.eu'))):continue
            doc=documents.get('documentos',{}).get(url) or {}
            if (ev.get('origem')!='REDE' or doc.get('origem')!='REDE' or doc.get('estado')!='OBTIDO'
                or ev.get('sha256')!=doc.get('texto_sha256') or ev.get('documento_original_sha256')!=doc.get('sha256')
                or ev.get('documento')!=doc.get('texto')):continue
            try:
                raw=root/doc['arquivo'];txt=root/doc['texto']
                if any(p.is_symlink() or not p.resolve().is_relative_to((root/'documentos-factuais').resolve()) for p in (raw,txt)):continue
                if _sha(raw)!=doc['sha256'] or _sha(txt)!=doc['texto_sha256']:continue
                document=txt.read_text()
            except (KeyError,OSError,ValueError):continue
            passage=ev.get('contexto') or ev.get('trecho') or ''
            if not isinstance(passage,str) or not ev.get('trecho') or passage not in document or ev['trecho'] not in passage:continue
            for hit in name_rx.finditer(passage):
                tail=passage[hit.end():hit.end()+160]
                p=re.match(r'\s*(?:[,:;–—(-]\s*)?',tail);coord=_PAIR.match(tail,p.end())
                if not coord:continue
                try:lat=_coord(coord[1],coord[2],'lat');lon=_coord(coord[3],coord[4],'lon')
                except ValueError:continue
                matches.append((lon,lat,url,doc['sha256'],doc['texto_sha256'],fid,passage[hit.start():hit.end()+coord.end()]))
    if not matches or len({(round(x[0],5),round(x[1],5)) for x in matches})!=1:return None
    lon,lat,url,raw_sha,text_sha,fid,excerpt=matches[0]
    # Camera viewport only; never a geographic boundary.
    dy=min(.5,(84-abs(lat))*.45);dx=min(.5/max(.2,math.cos(math.radians(lat))),(180-abs(lon))*.45)
    if min(dx,dy)<.05:return None
    token=hashlib.sha256((case['id']+'|'+n['id']).encode()).hexdigest()[:20]
    return {'id':'geo_'+token,'case_id':case['id'],'need_id':n['id'],'fatos':n['fatos'],'mostrar':n['mostrar'],
            'objective':'localizacao','publish':False,'origin':'COORDENADAS_DOCUMENTAIS_VERIFICADAS',
            'require_clean_editorial':True,'scope':'Marcador de localização da entidade nomeada em fonte documental; viewport editorial, não limite geográfico oficial.',
            'title':name,'fonte_localizacao':url,'fonte_regiao':url,'duration_s':5.0,
            'atlas':{'roi':[lon-dx,lat-dy,lon+dx,lat+dy],'lonlat':[lon,lat],'label':name},
            'coordinate_receipt':{'schema':'coringa.geo.coordinate.v1','fact':fid,'source':url,'original_sha256':raw_sha,'text_sha256':text_sha,'excerpt':excerpt,'publish':False}}
