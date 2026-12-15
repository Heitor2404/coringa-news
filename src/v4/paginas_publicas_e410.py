"""Bounded public HTML exploration across independent domains.

DNS pinning, TLS host verification, robots policy, no credentials, no scripts,
no media-byte downloads; every discovered URL remains a reference.
"""
import http.client,ipaddress,socket,ssl
from urllib.parse import urlsplit,urljoin
from urllib.robotparser import RobotFileParser
from src.v4 import descoberta_universal_e407 as U

UA='CoringaExplica/4.0'
def public_address(host):
    addresses={r[4][0] for r in socket.getaddrinfo(host,443,type=socket.SOCK_STREAM)}
    if not addresses or any(not ipaddress.ip_address(a).is_global for a in addresses):raise ValueError('E410-PRIVATE-DNS')
    return sorted(addresses,key=lambda x:(':' in x,x))[0]

class PinnedHTTPS(http.client.HTTPSConnection):
    def connect(self):
        ip=public_address(self.host)
        self.sock=self._context.wrap_socket(socket.create_connection((ip,443),self.timeout),server_hostname=self.host)

class PublicPages:
    def __init__(self,max_http=30,max_bytes=12_000_000):
        self.max_http=max_http;self.max_bytes=max_bytes;self.http=0;self.bytes=0;self.robots={};self.audit=[]
    def request(self,page,*,robots=False):
        if not U.url(page):raise ValueError('E410-URL')
        p=urlsplit(page)
        if self.http>=self.max_http or self.bytes>=self.max_bytes:raise ValueError('E410-PAGE-BUDGET')
        self.http+=1;c=PinnedHTTPS(p.hostname,timeout=7,context=ssl.create_default_context())
        try:
            c.request('GET',p.path+('?' + p.query if p.query else ''),headers={'User-Agent':UA,'Accept':'text/plain' if robots else 'text/html,application/xhtml+xml','Accept-Encoding':'identity'})
            r=c.getresponse();self.audit.append({'host':p.hostname,'status':r.status,'robots':robots})
            if r.status in (301,302,303,307,308):return r.status,r.getheader('Location'),b''
            if r.status!=200:return r.status,None,b''
            kind=(r.getheader('Content-Type') or '').lower()
            if not robots and not any(x in kind for x in ('text/html','application/xhtml+xml')):raise ValueError('E410-NOT-HTML')
            if robots and 'text/' not in kind:raise ValueError('E410-ROBOTS-TYPE')
            limit=min(256_000 if robots else 2_000_000,self.max_bytes-self.bytes)
            raw=r.read(limit+1);self.bytes+=len(raw)
            if len(raw)>limit:raise ValueError('E410-PAGE-SIZE')
            return 200,None,raw
        finally:c.close()
    def allowed(self,page):
        host=urlsplit(page).hostname
        if host not in self.robots:
            status,_,raw=self.request('https://'+host+'/robots.txt',robots=True)
            if status in (404,410):self.robots[host]=True
            elif status==200:
                p=RobotFileParser();p.parse(raw.decode('utf-8','replace').splitlines());self.robots[host]=p
            else:self.robots[host]=False
        p=self.robots[host]
        return p if isinstance(p,bool) else p.can_fetch(UA,page)
    def inspect(self,page):
        for _ in range(3):
            if not self.allowed(page):raise ValueError('E410-ROBOTS-BLOCKED')
            status,location,raw=self.request(page)
            if status==200:return U.page_media(page,raw)
            if status in (301,302,303,307,308) and location:
                page=urljoin(page,location)
                if not U.url(page):raise ValueError('E410-REDIRECT')
                continue
            raise ValueError('E410-PAGE-HTTP '+str(status))
        raise ValueError('E410-REDIRECT-LIMIT')
