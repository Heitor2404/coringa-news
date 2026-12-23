"""Servidor local do revisor E426 (llama.cpp fixado, sem chave herdada, só localhost)."""
import base64,hashlib,json,os,subprocess,time,urllib.request
from pathlib import Path
PORTA=18766

def camadas_gpu():
    valor = int(os.environ.get('CORINGA_GPU_LAYERS', '0'))
    if valor < 0:
        raise ValueError('CORINGA_GPU_LAYERS deve ser >= 0')
    return str(valor)

class Local:
    def __init__(self,pasta,log,*,ctx=8192,timeout=600):
        self.p=Path(pasta).resolve();self.log=Path(log);self.ctx=ctx;self.timeout=timeout;self.tempos=[]
        self.op=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    def comando(self,b):return [str(b),'-m',str(self.p/'model.gguf'),'--mmproj',str(self.p/'mmproj.gguf'),'--host','127.0.0.1','--port',str(PORTA),'-ngl',camadas_gpu(),'-c',str(self.ctx),'-np','1','-t',str(os.cpu_count() or 4)]
    extra={};espera=240
    def __enter__(self):
        b=self.p/'llama-b12015'/'llama-server';self.log.parent.mkdir(parents=True,exist_ok=True);self.f=self.log.open('wb')
        env={k:os.environ[k] for k in('PATH','HOME','LANG','TMPDIR','CUDA_VISIBLE_DEVICES') if k in os.environ};env['LD_LIBRARY_PATH']=str(b.parent)
        self.proc=subprocess.Popen(self.comando(b),env=env,stdout=self.f,stderr=subprocess.STDOUT)
        fim=time.monotonic()+self.espera
        while time.monotonic()<fim:
            if self.proc.poll() is not None:raise RuntimeError('E426-LOCAL-SAIU')
            try:
                if self.op.open(f'http://127.0.0.1:{PORTA}/health',timeout=2).status==200:return self
            except OSError:pass
            time.sleep(1)
        raise TimeoutError('E426-LOCAL-INICIO')
    def __exit__(self,*a):
        self.proc.terminate()
        try:self.proc.wait(10)
        except subprocess.TimeoutExpired:self.proc.kill()
        self.f.close()
    def __call__(self,imagens,texto,schema,*,max_tokens=420):
        # imagens primeiro: a segunda pergunta reaproveita o prefixo já processado
        c=[{'type':'image_url','image_url':{'url':'data:image/jpeg;base64,'+base64.b64encode(i).decode()}} for i in imagens]+[{'type':'text','text':texto}]
        b={'messages':[{'role':'user','content':c}],'temperature':0,'seed':42,'max_tokens':max_tokens,'cache_prompt':True,'response_format':{'type':'json_object','schema':schema},**self.extra}
        t=time.monotonic();r=self.op.open(urllib.request.Request(f'http://127.0.0.1:{PORTA}/v1/chat/completions',json.dumps(b).encode(),{'Content-Type':'application/json'}),timeout=self.timeout);d=json.loads(r.read())
        self.tempos.append(round(time.monotonic()-t,1))
        if d['choices'][0].get('finish_reason')=='length':raise ValueError('E426-LOCAL-TRUNCADO')
        return json.loads(d['choices'][0]['message']['content'])
class Texto(Local):
    """Redator local (E451): Qwen3.6-35B-A3B (Apache 2.0), 2 bits, só texto e sem raciocínio longo. Mesmo binário, mesma porta: nunca os dois modelos juntos."""
    extra={'chat_template_kwargs':{'enable_thinking':False}};espera=900
    def comando(self,b):return [str(b),'-m',str(self.p/'texto.gguf'),'--host','127.0.0.1','--port',str(PORTA),'-ngl',camadas_gpu(),'-c',str(self.ctx),'-np','1','-t',str(os.cpu_count() or 4),'--jinja','--cache-ram','1024']
def reduzir(imagens,lado=560):
    """Quadros para caber no contexto: o conjunto inteiro precisa entrar, sem perder a proporção."""
    import cv2,numpy as np
    out=[]
    for b in imagens:
        m=cv2.imdecode(np.frombuffer(b,np.uint8),cv2.IMREAD_COLOR);k=min(1,lado/max(m.shape[:2]))
        out.append(cv2.imencode('.jpg',cv2.resize(m,None,fx=k,fy=k,interpolation=cv2.INTER_AREA),[cv2.IMWRITE_JPEG_QUALITY,92])[1].tobytes())
    return out
def identidade(pasta):
    h=lambda p:hashlib.file_digest(open(p,'rb'),'sha256').hexdigest()
    return h(Path(pasta)/'model.gguf')[:16]+'/'+h(Path(pasta)/'mmproj.gguf')[:16]
