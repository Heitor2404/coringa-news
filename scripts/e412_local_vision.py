"""A free local multimodal inference adapter; not an approval policy.
No external inference endpoints, no key, no tool calls, no hidden retries.
"""
import base64,hashlib,json,os,subprocess,time,urllib.request
from pathlib import Path
from scripts.e411_source_checkpoint import sha

PROFILES={
    "2B":("Qwen/Qwen3-VL-2B-Instruct-GGUF:Q4_K_M","089d75c52f4b7ffc56ba998ffc50aae89fcafc755f9e7208aacca281dca6c2ae","f9a68fabba69c3b81e153367b2c7521030b0fa8bb0de400c9599c8e6725f9c82"),
    "4B":("Qwen/Qwen3-VL-4B-Instruct-GGUF:Q4_K_M","66358cb18bb6b3b1b6675aa412c7a88ef01d228f481184d13668e5201c730a0a","30ba2c7dd3127a4561b6cba9d13d0f711c91bdb38742e2f56d73c8cb596bd06d"),
}
PROFILE=os.getenv("CORINGA_E412_LOCAL_PROFILE","2B")
MODEL,MODEL_SHA,VISION_SHA=PROFILES[PROFILE]
PORT=18765
BASE=f"http://127.0.0.1:{PORT}"

def request_body(prompt,images):
    if not isinstance(prompt,str) or not 0<len(prompt)<=48000 or not isinstance(images,(list,tuple)) or not 1<=len(images)<=3:
        raise ValueError("E412-LOCAL-REQUEST-SCOPE")
    content=[]
    for k,im in enumerate(images):
        if not isinstance(im,bytes) or not 0<len(im)<=3_000_000 or not im.startswith(b"\xff\xd8"):raise ValueError("E412-LOCAL-JPEG")
        content.append({"type":"text","text":f"Imagem {k}:"})
        content.append({"type":"image_url","image_url":{"url":"data:image/jpeg;base64,"+base64.b64encode(im).decode("ascii")}})
    from scripts.e412_local_schema import response_schema
    schema=response_schema(prompt,len(images))
    content.append({"type":"text","text":prompt+'\nResponda exclusivamente no formato JSON imposto. Frases curtas, concretas, sem repetir texto. Sem campos opcionais de ancoragem, sem inventar caixas: use inteiros 0 a 1000 nas caixas, null ou elementos vazios se incerto.'})
    return {"model":"coringa-local-qwen3-vl","messages":[{"role":"user","content":content}],
            "temperature":0.1,"seed":42,"repeat_penalty":1.08,"max_tokens":1600,"stream":False,"response_format":{"type":"json_object","schema":schema}}

class LocalVision:
    def __init__(self,folder,output,max_calls=12,timeout=330):
        self.folder=Path(folder).resolve();self.output=Path(output);self.output.mkdir(parents=True,exist_ok=True)
        self.max_calls=max_calls;self.timeout=timeout;self.calls=0;self.records=[];self.proc=None;self.log=None
        self.opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    def start(self):
        model=self.folder/"model.gguf";proj=self.folder/"mmproj.gguf";binary=self.folder/"llama-b12015"/"llama-server"
        if sha(model)!=MODEL_SHA or sha(proj)!=VISION_SHA:raise ValueError("E412-LOCAL-WEIGHTS-SHA")
        self.log=(self.output/"runtime.log").open("wb")
        # No provider/cofre credentials inherited by the model process.
        env={k:os.environ[k] for k in ("PATH","HOME","LANG","LC_ALL","TMPDIR") if k in os.environ}
        env["LD_LIBRARY_PATH"]=str(binary.parent)
        self.proc=subprocess.Popen([str(binary),"-m",str(model),"--mmproj",str(proj),"--host","127.0.0.1","--port",str(PORT),
            "--alias","coringa-local-qwen3-vl","-ngl","0","-c","8192","-np","1","-t",str(min(4,os.cpu_count() or 2))],
            env=env,stdout=self.log,stderr=subprocess.STDOUT)
        deadline=time.monotonic()+120
        while time.monotonic()<deadline:
            if self.proc.poll() is not None:raise RuntimeError("E412-LOCAL-RUNTIME-EXIT")
            try:
                with self.opener.open(BASE+"/health",timeout=2) as response:
                    if response.status==200:return self
            except (OSError,ValueError):pass
            time.sleep(1)
        raise TimeoutError("E412-LOCAL-START-TIMEOUT")
    def close(self):
        if self.proc is not None:
            self.proc.terminate()
            try:self.proc.wait(timeout=8)
            except subprocess.TimeoutExpired:self.proc.kill();self.proc.wait()
        if self.log is not None:self.log.close()
    def __call__(self,prompt,images):
        if self.proc is None or self.proc.poll() is not None:raise RuntimeError("E412-LOCAL-NOT-RUNNING")
        if self.calls>=self.max_calls:raise RuntimeError("E412-LOCAL-CALL-LIMIT")
        body=request_body(prompt,images);self.calls+=1;t=time.monotonic()
        row={"id":self.calls,"prompt_sha256":hashlib.sha256(prompt.encode()).hexdigest(),"image_sha256":[hashlib.sha256(im).hexdigest() for im in images]}
        try:
            req=urllib.request.Request(BASE+"/v1/chat/completions",json.dumps(body).encode(),{"Content-Type":"application/json"})
            with self.opener.open(req,timeout=self.timeout) as response:
                raw=json.loads(response.read(2_000_001))
            choice=raw["choices"][0]
            row.update(finish_reason=choice.get("finish_reason"),usage=raw.get("usage"),timings=raw.get("timings"))
            if choice.get("finish_reason")=="length":
                row["truncated_tail"]=str(choice["message"].get("content",""))[-700:]
                raise ValueError("E412-LOCAL-TRUNCATED")
            value=json.loads(choice["message"]["content"])
            if not prompt.startswith("E412_OBJECTIVE"):
                from src.v4.revisor_canonico_e451 import converter
                value=converter(value)      # E451: caixas pedidas na escala nativa 0..1000, entregues na do contrato
            if not isinstance(value,dict):raise ValueError("E412-LOCAL-NOT-OBJECT")
            from jsonschema import validate
            validate(value,body["response_format"]["schema"])
            row.update(status="RESPONSE",response=value,usage=raw.get("usage"),timings=raw.get("timings"))
            return value
        except Exception as exc:
            row.update(status="FAILED",reason=type(exc).__name__+":"+str(exc)[:120]);raise
        finally:
            row["elapsed_s"]=round(time.monotonic()-t,3);self.records.append(row)
            tmp=self.output/"requests.tmp"
            tmp.write_text(json.dumps({"publish":False,"model":MODEL,"model_sha256":MODEL_SHA,"vision_sha256":VISION_SHA,"runtime":"b12015","requests":self.records},ensure_ascii=False,indent=2))
            os.replace(tmp,self.output/"requests.json")
            print("E412 LOCAL REQUEST",json.dumps({k:v for k,v in row.items() if k not in ("response","timings","truncated_tail")}),flush=True)

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None
