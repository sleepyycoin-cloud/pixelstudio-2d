"""Lokale Text-KI. Startet das eingerichtete Modell selbst oder nutzt einen lokalen, OpenAI-kompatiblen Server (z. B. Atomic Chat)."""
import json,os,re,socket,subprocess,threading,time,uuid,urllib.request as http,urllib.error
from pathlib import Path
from produktion import HOME,HIDDEN
import comfy_lokal as cl
class Wichtig(ValueError):
    """Etwas, das wirklich nur der Nutzer lösen kann."""
class Abbruch(Exception):pass
def pruefe(stop):
    if stop is not None and stop.is_set():raise Abbruch()
DATEN=[Path(os.environ.get('APPDATA',Path.home()/'AppData/Roaming'))/'Atomic Chat/data',Path(os.environ.get('LOCALAPPDATA',Path.home()/'AppData/Local'))/'Atomic Chat/resources']
KEINTEXT=re.compile(r'mmproj|image|lora|tts|whisper|embed|rerank|draft|audio|diffusion|flux|sdxl|wan2',re.I)
EIGENE=HOME/'Modelle'/'Text'      # hier liegt das Textmodell, das der Nutzer gewählt hat (einrichten.py)
ENGINE=HOME/'engine-text'          # llama.cpp, geladen von einrichten.py
def textmodell(name):return bool(name) and not KEINTEXT.search(name)
def modelle():
    """Alle lokal vorhandenen Textmodelle, eigenes zuerst, dann das größte."""
    treffer=[]
    for wurzel in (EIGENE,DATEN[0]/'llamacpp/models',DATEN[0]/'llamacpp-upstream/models'):
        if not wurzel.is_dir():continue
        for p in wurzel.rglob('*.gguf'):
            rel=p.relative_to(wurzel).as_posix()
            if not textmodell(rel) or re.search(r'-0000[2-9]-of-|-000[1-9]\d-of-',p.name):continue
            groesse=sum(t.stat().st_size for t in p.parent.glob('*.gguf') if textmodell(t.name))
            treffer.append((p.parent.name if p.name=='model.gguf' or '-of-' in p.name else p.stem,p,groesse))
    treffer.sort(key=lambda t:(t[1].is_relative_to(EIGENE),t[2]),reverse=True)
    return treffer
def programme():
    gefunden=[]
    for wurzel in (ENGINE,DATEN[0]/'llamacpp-upstream/backends',DATEN[0]/'llamacpp/backends',DATEN[1]):
        if wurzel.is_dir():gefunden+=[p for p in wurzel.rglob('llama-server.exe')]
    rang=lambda p:(2 if 'cuda' in str(p).lower() else 1 if 'vulkan' in str(p).lower() else 0,p.stat().st_mtime)
    return sorted(gefunden,key=rang,reverse=True)
class Lokal(http.HTTPRedirectHandler):
    def redirect_request(self,*a):raise ValueError('Umleitung abgelehnt')
def anfrage(port,key,pfad,daten=None,timeout=4):
    req=http.Request(f'http://127.0.0.1:{int(port)}/{pfad}',json.dumps(daten).encode() if daten is not None else None,{'Content-Type':'application/json','Authorization':'Bearer '+(key or 'lokal')})
    return http.build_opener(http.ProxyHandler({}),Lokal()).open(req,timeout=timeout)
class KI:
    def __init__(self,einstellungen):
        self.e=einstellungen;self.proc=None;self.gruppe=None;self.port=0;self.key='';self.name='';self.sperre=threading.RLock();self.log=None
        self.atomic_kaputt=0;self.sieht=self.will_sehen=False;self.gedanken=''
    # ---- Verbindung
    def _liste(self,port,key):
        with anfrage(port,key,'v1/models') as r:
            return [v['id'] for v in json.load(r).get('data',[]) if textmodell(v.get('id',''))]
    def atomic(self):
        try:
            ids=self._liste(self.e.get('port') or 1337,self.e.get('key',''))
            return ids[0] if ids else ''
        except (OSError,ValueError,KeyError,TypeError):return ''
    platz=staticmethod(lambda update:None)      # räumt vor dem Start Speicher frei, setzt bilder.Bildwerk
    def laeuft(self):return bool(self.proc and self.proc.poll() is None)
    def zustand(self):
        if self.laeuft():return 'Studio-Engine · '+self.name
        m=self.wahl()
        if m and m[1].is_relative_to(EIGENE) and programme():return 'Startet bei Bedarf · '+m[0]
        a=self.atomic()
        if a:return 'Atomic Chat · '+a.split('/')[-1]
        m=self.wahl()
        return 'Startet bei Bedarf · '+m[0] if m and programme() else ''
    def wahl(self):
        alle=modelle();w=self.e.get('modell','')
        return next((m for m in alle if m[0]==w),alle[0] if alle else None)
    def verbinden(self,update,stop):
        with self.sperre:
            if self.laeuft():return self.port,self.key,self.name
            m=self.wahl();eigenes=bool(m and m[1].is_relative_to(EIGENE) and programme())
            if eigenes:
                self.platz(update)
                try:return self.starten(update,stop)
                except Wichtig:pass          # klappt es nicht, übernimmt Atomic
                self.beenden()
            if eigenes or time.monotonic()>self.atomic_kaputt:
                name=self.atomic()
                if name:return self.e.get('port') or 1337,self.e.get('key',''),name
            return self.starten(update,stop)
    def starten(self,update,stop):
        m=self.wahl();exen=programme()
        if not m or not exen:
            raise Wichtig('Es ist noch keine Text-KI eingerichtet. Sag deinem KI-Assistenten „Richte das Studio ein“ oder starte einrichten.py. Danach auf „Nochmal“ klicken.')
        letzter=''
        eigenes=m[1].is_relative_to(EIGENE)      # knapp für 16 GB: ohne mmap (sonst wandert die ganze Datei erst in den RAM), zur Not ein paar Schichten auf den Prozessor
        stufen=[(8192,['--load-mode','none','-ngl','99'],240),(8192,['--load-mode','none','-ngl','40','-ub','256'],300),(8192,[],600)] if eigenes else [(12288,[],900),(8192,[],900)]
        for exe in exen[:3]:
            for kontext,extra,grenze in stufen:
                pruefe(stop)
                try:return self._start(exe,m,kontext,update,stop,extra,grenze)
                except ValueError as ex:letzter=str(ex);self.beenden()
        raise Wichtig('Die Text-KI ließ sich nicht starten, auch nicht mit weniger Speicher. Schließe große Programme oder starte den PC neu. Details: '+letzter[-260:])
    def _start(self,exe,m,kontext,update,stop,extra=(),grenze=900):
        with socket.socket() as s:s.bind(('127.0.0.1',0));self.port=s.getsockname()[1]
        self.key=uuid.uuid4().hex;self.name=m[0]
        pfad=HOME/'Protokoll';pfad.mkdir(exist_ok=True)
        self.log=pfad/'Text-KI.log'
        auge=next((p for p in m[1].parent.glob('*mmproj*.gguf')),None) if self.will_sehen else None;self.sieht=bool(auge)
        with self.log.open('wb') as aus:
            self.proc=subprocess.Popen([str(exe),'-m',str(m[1]),'-c',str(kontext),'-np','1','--host','127.0.0.1','--port',str(self.port),*(['--mmproj',str(auge)] if auge else []),*extra],
                cwd=exe.parent,stdin=subprocess.DEVNULL,stdout=aus,stderr=subprocess.STDOUT,creationflags=HIDDEN,env={**os.environ,'LLAMA_API_KEY':self.key})
        try:self.gruppe=cl.process_group(self.proc)
        except OSError:self.gruppe=None
        t=time.monotonic()
        while True:
            pruefe(stop)
            if self.proc.poll() is not None:raise ValueError('Engine beendet. '+self.log.read_text(encoding='utf8',errors='replace')[-300:])
            if time.monotonic()-t>grenze:raise ValueError('Laden dauert zu lange.')
            try:
                with anfrage(self.port,self.key,'health',timeout=3) as r:
                    if r.status==200:return self.port,self.key,self.name
            except (OSError,ValueError):pass
            update(f'Text-KI wird geladen · {int(time.monotonic()-t)} s')
            time.sleep(1)
    def beenden(self):
        """Gibt den Speicher der eigenen Engine frei."""
        with self.sperre:
            p,g=self.proc,self.gruppe;self.proc=self.gruppe=None
            if g:g()
            if p and p.poll() is None:
                p.terminate()
                try:p.wait(10)
                except subprocess.TimeoutExpired:p.kill();p.wait()
    # ---- Fragen
    def frage(self,system,text,update=lambda s:None,stop=None,schema=None,tokens=3600,temp=.8,verlauf=(),live=None,denken=False,fotos=()):
        fehler='';mit_schema=bool(schema);pech=0
        for versuch in range(6):
            pruefe(stop)
            if fotos and self.laeuft() and not self.sieht:self.beenden()
            self.will_sehen=bool(fotos)
            port,key,name=self.verbinden(update,stop)
            daten=dict(model=name,messages=[dict(role='system',content=system),*verlauf,dict(role='user',content=[dict(type='text',text=text),*[dict(type='image_url',image_url=dict(url=f)) for f in fotos]] if fotos else text)],stream=True,max_tokens=tokens,temperature=temp,
                chat_template_kwargs={'enable_thinking':denken})
            if denken:daten['thinking_budget_tokens']=max(400,tokens*2//3)      # kennt der Server das Feld nicht, ignoriert er es
            if mit_schema:daten['response_format']={'type':'json_schema','json_schema':{'name':'antwort','strict':True,'schema':schema}}
            try:
                aus=self._strom(port,key,daten,update,stop,live)
                if aus.strip():return aus
                fehler='leere Antwort';tokens=min(6000,tokens+1500)
            except urllib.error.HTTPError as ex:
                fehler=f'HTTP {ex.code} '+ex.read(200).decode(errors='replace')
                if fotos and ex.code<600 and ex.code not in(401,403):fotos=();continue               # Modell ohne Bildverständnis
                if mit_schema and ex.code in (400,422,500,501):mit_schema=False;continue      # Server kann kein JSON-Schema: ohne weiter
                if ex.code in (401,403):raise Wichtig('Atomic Chat verlangt einen Schlüssel. Trag ihn unter Einstellungen ein oder schalte ihn in Atomic aus.') from ex
            except (OSError,ValueError) as ex:fehler=str(ex)
            pech+=1
            if denken:break
            if pech==4:break
            if not self.laeuft() and pech>=2 and self.wahl() and programme():self.atomic_kaputt=time.monotonic()+600   # Atomic hakt: eigene Engine übernimmt
            elif self.proc and not self.laeuft():self.beenden()
            update('Text-KI antwortet nicht, nächster Versuch …');time.sleep(1.2)
        raise ValueError('Die Text-KI hat mehrmals nicht brauchbar geantwortet ('+fehler[:160]+').')
    def _strom(self,port,key,daten,update,stop,live):
        teile=[];n=0;gedacht=[];self.gedanken=''
        with anfrage(port,key,'v1/chat/completions',daten,timeout=900) as r:
            if r.headers.get_content_type()=='application/json':
                return (json.load(r)['choices'][0]['message'].get('content') or '').split('</think>')[-1]
            for zeile in r:
                pruefe(stop)
                if not zeile.startswith(b'data:'):continue
                roh=zeile[5:].strip()
                if roh==b'[DONE]':break
                if not roh:continue
                ev=json.loads(roh)
                if ev.get('error'):raise ValueError(str(ev['error'])[:200])
                if not ev.get('choices'):continue
                d=ev['choices'][0].get('delta') or {}
                teile.append(d.get('content') or '');n+=1
                if g:=d.get('reasoning_content') or d.get('reasoning'):gedacht.append(g);self.gedanken=''.join(gedacht)[-3000:]
                if n%12==0:
                    if live:live(''.join(teile).split('</think>')[-1])
                    elif n%24==0:update(f'Die KI schreibt · {n} Wörter' if d.get('content') else 'Die KI überlegt …')
        text=''.join(teile)
        return text.split('</think>')[-1] if '</think>' in text else re.sub(r'<think>.*','',text,flags=re.S)
def lies_json(s):
    """Liest JSON auch dann, wenn die Antwort abgeschnitten ist oder Text drumherum steht."""
    a=s.find('{')
    if a<0:raise ValueError('Kein JSON.')
    s=s[a:]
    try:return json.JSONDecoder().raw_decode(s)[0]
    except ValueError:pass
    stapel=[];im=False;esc=False;gut=None
    for i,c in enumerate(s):
        if im:
            if esc:esc=False
            elif c=='\\':esc=True
            elif c=='"':im=False
            continue
        if c=='"':im=True
        elif c in '{[':stapel.append('}' if c=='{' else ']')
        elif c in '}]' and stapel:
            stapel.pop();gut=(i+1,''.join(reversed(stapel)))
            if not stapel:break
    if not gut:raise ValueError('JSON unvollständig.')
    kern=re.sub(r',\s*([}\]])',r'\1',s[:gut[0]]+gut[1])
    return json.loads(kern)
