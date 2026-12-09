"""E407: real public discovery routes, metadata only (no media bytes, no AI, no secrets).
Prints per-provider raw counts and normalized leads for 3 subjects."""
import json,sys,time
from pathlib import Path
from src.v4.aquisicao_documental import Transporte
from src.v4 import descoberta_universal_rotas_e407 as DU

class Espiao:
    def __init__(self,t):self.t=t;self.log=[]
    def get(self,url,hosts,lim,**kw):
        try:
            raw=self.t.get(url,hosts,lim,**kw);self.log.append({'url':url[:160],'bytes':len(raw),'inicio':raw[:160].decode('utf8','replace')});return raw
        except Exception as e:
            self.log.append({'url':url[:160],'erro':type(e).__name__+':'+str(e)[:120]});raise

def main():
    t=Espiao(Transporte(max_http=200,max_bytes=60_000_000,max_wait=15,max_elapsed=300))
    out={}
    for s in sys.argv[1:] or ['estuary river mouth','pumped storage hydropower','humpback whale']:
        t0=time.monotonic()
        leads,res=DU.descobrir(s,t,Path('/tmp/e407-rotas-'+s.replace(' ','_')+'.json'))
        res['segundos']=round(time.monotonic()-t0,2);res['exemplos']=[{k:x[k] for k in ('provider','kind','title','page','license_hint')} for x in leads[:8]]
        out[s]=res
    print('E407 ROTAS '+json.dumps(out,ensure_ascii=False),flush=True)
    for row in t.log[:40]:print('E407 HTTP '+json.dumps(row,ensure_ascii=False),flush=True)

if __name__=='__main__':main()
