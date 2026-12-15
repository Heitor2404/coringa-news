"""Exact multimodal request cache. No semantic inference from similarity.
Archive actual provider responses, and replay only through canonical validators.
"""
import hashlib,json,os
from pathlib import Path
SCHEMA="coringa.e412.visual-request-cache.v1"

def digest(prompt,images):
    if not isinstance(prompt,str) or not isinstance(images,(list,tuple)) or not images or any(not isinstance(im,(bytes,bytearray,memoryview)) for im in images):
        raise ValueError("E412-CACHE-INPUT")
    body={"schema":SCHEMA,"prompt_sha256":hashlib.sha256(prompt.encode()).hexdigest(),
          "images_sha256":[hashlib.sha256(im).hexdigest() for im in images]}
    return hashlib.sha256(json.dumps(body,sort_keys=True,separators=(",",":")).encode()).hexdigest(),body

class ExactReviewCache:
    def __init__(self,path,ask,previous=None):
        self.path=Path(path);self.ask=ask;self.rows={};self.hits=0;self.misses=0
        if previous is not None:
            if previous.get("schema")!=SCHEMA or previous.get("publish") is not False:raise ValueError("E412-CACHE-SCOPE")
            for k,v in previous["rows"].items():
                d=hashlib.sha256(json.dumps(v["binding"],sort_keys=True,separators=(",",":")).encode()).hexdigest()
                if d!=k or v["binding"].get("schema")!=SCHEMA or not isinstance(v["response"],dict):raise ValueError("E412-CACHE-BINDING")
                self.rows[k]=v
        self.persist()
    def persist(self):
        self.path.parent.mkdir(parents=True,exist_ok=True)
        tmp=self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps({"schema":SCHEMA,"publish":False,"rows":self.rows,"hits":self.hits,"misses":self.misses},ensure_ascii=False))
        os.replace(tmp,self.path)
    def __call__(self,prompt,images):
        k,b=digest(prompt,images)
        if k in self.rows:
            self.hits+=1;self.persist()
            return json.loads(json.dumps(self.rows[k]["response"]))
        self.misses+=1
        response=self.ask(prompt,images)
        if not isinstance(response,dict):raise ValueError("E412-CACHE-RESPONSE")
        self.rows[k]={"binding":b,"response":response};self.persist()
        return json.loads(json.dumps(response))
