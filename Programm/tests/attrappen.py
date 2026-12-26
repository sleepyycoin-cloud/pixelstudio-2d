"""Attrappen für Tests ohne Modelle: Text-KI (echter HTTP-Server), ComfyUI und Stimme. Kein Ersatz für einen echten Lauf."""
import json,re,sys,threading,wave,array,math,random,time,contextlib
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from PIL import Image,ImageDraw
import comfy_lokal as cl,ton
SAETZE=['Warum klebt der Deckel plötzlich fest?','Du hast ihn doch gestern noch leicht aufgemacht.','Im Glas ist die Luft beim Abkühlen geschrumpft.','Von außen drückt jetzt mehr Luft auf den Deckel.','Das ist, als würde jemand oben draufstehen.','Halte den Deckel kurz unter heißes Wasser.','Das Metall dehnt sich schneller aus als das Glas.','Ein kleiner Spalt reicht, und Luft strömt nach.','Es macht einmal leise Klack.','Und schon geht der Deckel wieder leicht auf.','Bis das Glas im Kühlschrank steht.','Dann klebt der Deckel wieder fest.']
def baue(s,wunsch=''):
    """Kleinster gültiger Wert zu einem JSON-Schema."""
    if 'enum' in s:return s['enum'][baue.n%len(s['enum'])]
    if s['type']=='object':return {k:baue(v,k) for k,v in s['properties'].items() if k in s['required']}
    if s['type']=='array':
        n=max(s.get('minItems',1),1)+(2 if wunsch=='szenen' else 0);a=[]
        for _ in range(n):baue.n+=1;a.append(baue(s['items'],wunsch))
        return a
    if s['type']=='boolean':return baue.n%2==0
    if s['type']=='integer':return 1
    return {'text':SAETZE[baue.n%12],'bild':'Ein Glas auf dem Küchentisch','bild_en':'glass jar with a metal lid on a sunny kitchen table, close-up of a hand','titel':'Warum klebt der Deckel fest?','cover':'DECKEL KLEMMT','tiktok':'Kennst du das? #wissen #küche','youtube':'Warum Deckel klemmen. #wissen','idee':'Warum klemmt ein Schraubdeckel?','name':['Mia','Leo','Tom'][baue.n%3],'aussehen_en':'red dress, gold earrings','welt_en':'sunny kitchen','wert':'Text','warum':'Neugier','material':'','antwort':'Klar, hier ist was Gutes.'}.get(wunsch,'Text')
baue.n=0
class LLM(BaseHTTPRequestHandler):
    modus='gut';anfragen=[]
    def log_message(self,*a):pass
    def j(self,d,c=200):
        b=json.dumps(d).encode();self.send_response(c);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(b)));self.end_headers();self.wfile.write(b)
    def do_GET(self):self.j({'data':[{'id':'nomic-embed-text'},{'id':'test/lokales-modell'}]} if 'models' in self.path else {'status':'ok'})
    def do_POST(self):
        d=json.loads(self.rfile.read(int(self.headers['Content-Length'])));LLM.anfragen.append(d);m=LLM.modus
        if m=='schemafehler' and 'response_format' in d:return self.j({'error':'grammar'},400)
        frage=d['messages'][-1]['content'];frage=frage if isinstance(frage,str) else frage[0]['text'];rf=d.get('response_format')
        if (g:=re.search(r'Gib genau (\d+) Einträge',frage)):
            n=int(g[1]);x={'texte':(SAETZE*4)[:n]}
            if (w:=re.search(r'im Schnitt (\d+) Wörter',frage)):x={'texte':[' '.join((SAETZE[i%12]+' '+SAETZE[(i+1)%12]).split()[:int(w[1])]) for i in range(n)]}
        elif 'Nacherzählung in eigenen Worten' in frage:return self.strom(json.dumps({'inhalt':'Der Deckel sitzt fest und lässt sich wieder öffnen.','luecke':''}),'gut')
        elif rf:x=baue(rf['json_schema']['schema'])
        elif 'NUR das fertige Skript' in frage:
            n,lo,hi=map(int,re.search(r'(\d+) Zeilen, zusammen (\d+) bis (\d+)',frage).groups());z=[(SAETZE[i%12]+' '+SAETZE[(i+3)%12]).split()[:max(3,round(hi/n))] for i in range(n)]
            t=('<think>grübel</think>A = Mia, Erdbeere, Frau\nB = Leo, Banane, Mann\n' if 'A = Vorname' in frage else '')+'\n'.join(('AB'[i%2]+': ' if 'A: Satz' in frage else '')+' '.join(w) for i,w in enumerate(z))
            return self.strom(t,m)
        else:x={'idee':'x','titel':'','szenen':[{'text':'Mia: "'+s+'" (lacht)','bild':'b','bild_en':'Mia opens a jar'} for s in SAETZE]}
        if rf and 'antwort' in x:
            if 'änder' in frage.lower():x.update(aktion='aendern',szenen=[{'nr':1,'text':'Der Deckel klemmt. Schon wieder!','bild':'Hand am Glas'}])
            else:x.update(aktion='neuer_short',idee='Eine Zitrone erbt ein Hotel.',stil='frucht')
        self.strom(json.dumps(x,ensure_ascii=False),m)
    def strom(self,t,m):
        if m=='abgeschnitten' and t[0]=='{':t='Klar, hier:\n```json\n'+t[:int(len(t)*.8)]
        self.send_response(200);self.send_header('Content-Type','text/event-stream');self.end_headers()
        for i in range(0,len(t),24):self.wfile.write(b'data: '+json.dumps({'choices':[{'delta':{'content':t[i:i+24]}}]}).encode()+b'\n\n');self.wfile.flush();time.sleep(LLM.pause)
        self.wfile.write(b'data: [DONE]\n\n')
    pause=0
def text_ki():
    s=ThreadingHTTPServer(('127.0.0.1',0),LLM);threading.Thread(target=s.serve_forever,daemon=True).start();return s
class Proc:
    def poll(self):return None
FEHLER=[0];PROMPTS=[]
def bild_ki(tmp,pause=0):
    m=Path(tmp)/'modell';m.write_bytes(b'x');cl.MODEL=m;cl.installation=lambda:(m,m);cl.free_memory=lambda:9000
    @contextlib.contextmanager
    def sitzung(modus,update,stop):yield 1,'GPU',Proc()
    def render(server,graph,stop):
        if FEHLER[0]>0:FEHLER[0]-=1;raise ValueError('Leeres Bild erhalten.')
        t=graph['2']['inputs']['text'];PROMPTS.append(t);r=random.Random(t);time.sleep(pause);w,h=graph['4']['inputs']['width'],graph['4']['inputs']['height']
        im=Image.linear_gradient('L').resize((w,h));im=Image.merge('RGB',[im.point(lambda v,a=r.randint(40,150),b=r.randint(0,90):min(255,b+v*a//150)) for _ in range(3)]);d=ImageDraw.Draw(im)
        for _ in range(9):
            x,y,q=r.randrange(w),r.randrange(h),r.randrange(40,190);d.ellipse([x-q,y-q,x+q,y+q],fill=tuple(r.randrange(60,250) for _ in 'rgb'))
        return im
    cl.session=sitzung;cl.render=render
def stimme(tmp):
    """Rauschsilben mit Pausen zwischen Sätzen, damit die Schnitterkennung echte Arbeit hat."""
    ordner=Path(tmp)/'stimmen';ordner.mkdir(exist_ok=True)
    def sprich(text,stil,update,stop,solo=False):
        p=ordner/(str(abs(hash((text,stil))))+'.wav');sr=24000;a=array.array('h',[0]*2400)
        for w in text.split():
            n=int(sr*(.13+.032*len(w)));a.extend(int(9000*math.sin(i*.05)*math.sin(math.pi*i/n)) for i in range(n));a.extend([0]*int(sr*(.34 if w[-1] in '.!?' else .035)))
        with wave.open(str(p),'wb') as f:f.setparams((1,2,sr,0,'NONE','NONE'));f.writeframes(a.tobytes())
        return p
    ton.sprich=sprich
class SD(BaseHTTPRequestHandler):
    """Nachgestellter sd-server (stable-diffusion.cpp)."""
    auftraege=[];kaputt=False
    def log_message(self,*a):pass
    j=LLM.j
    def do_POST(self):
        import base64,io
        d=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        if SD.kaputt:return self.j({'error':'kaputt'},500)
        SD.auftraege.append(d);self.j({'id':str(len(SD.auftraege)),'status':'queued'},202)
    def do_GET(self):
        import base64,io
        b=io.BytesIO();Image.linear_gradient('L').convert('RGB').resize((64,112)).save(b,'PNG')
        self.j({'status':'completed','result':{'images':[{'b64_json':base64.b64encode(b.getvalue()).decode()}]}})
def flux_an():
    import flux
    s=ThreadingHTTPServer(('127.0.0.1',0),SD);threading.Thread(target=s.serve_forever,daemon=True).start()
    flux.bildteile=lambda:{'m':1,'vae':1,'llm':1}
    def starten(self,update,stop):self.port=s.server_port;self.proc=type('P',(),{'poll':lambda s:None,'kill':lambda s:None,'wait':lambda s:0})()
    flux.Flux.starten=starten
