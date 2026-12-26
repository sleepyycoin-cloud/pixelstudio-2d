"""FLUX.2 Klein (Bilder mit Referenz) und Wan 2.2 (Bild zu Video) über die stable-diffusion.cpp-Engine, die Atomic Chat mitbringt.
Alles liegt bereits auf dem PC, hier wird nichts geladen."""
import base64,io,json,re,socket,subprocess,time,uuid,urllib.error
from PIL import Image
import comfy_lokal as cl
from ki import DATEN,Abbruch,anfrage,pruefe
from produktion import HOME,HIDDEN,ff
WURZEL=DATEN[0]/'diffusion'
def _erste(*muster):
    for m in muster:
        t=sorted((p for p in WURZEL.glob(m) if p.is_file()),key=lambda p:p.stat().st_size,reverse=True) if WURZEL.is_dir() else []
        if t:return t[0]
def programm(name):
    alle=[p for p in WURZEL.glob('backends/**/'+name+'.exe')] if WURZEL.is_dir() else []
    return max(alle,key=lambda p:('cuda' in str(p).lower(),p.stat().st_mtime)) if alle else None
def bildteile():
    t=dict(m=_erste('models/**/flux-2-klein-4b*.gguf','models/**/flux-2-klein-4b*.safetensors'),vae=_erste('models/**/flux2*vae*.safetensors','models/**/flux2*ae*.safetensors'),llm=_erste('models/**/qwen_3_4b*.safetensors','models/**/qwen*3*4b*.gguf'))
    return t if all(t.values()) and programm('sd-server') else None
def videoteile():
    t=dict(m=_erste('models/**/*[Ww]an2.2-TI2V-5B*.gguf','models/**/wan2.2_ti2v_5B*.safetensors'),vae=_erste('models/**/[Ww]an2.2_[Vv][Aa][Ee]*.safetensors'),t5=_erste('models/**/umt5*.gguf','models/**/umt5*.safetensors'))
    return t if all(t.values()) and programm('sd-cli') else None
class Flux:
    def __init__(self):self.proc=self.gruppe=None;self.port=0;self.kaputt=0;self.log=HOME/'Protokoll'/'FLUX.log'
    def laeuft(self):return bool(self.proc and self.proc.poll() is None)
    def nutzbar(self):return time.monotonic()>=self.kaputt and bool(bildteile())
    def beenden(self):
        p,g=self.proc,self.gruppe;self.proc=self.gruppe=None
        if g:g()
        if p and p.poll() is None:
            p.kill();p.wait()
    def starten(self,update,stop):
        if self.laeuft():return
        t=bildteile();exe=programm('sd-server');self.log.parent.mkdir(exist_ok=True);fehler=''
        for _ in range(2):      # immer mit Auslagern: Ohne reicht selbst eine leere 16-GB-Karte nicht, der Text-Encoder bricht ab (live geprüft)
            with socket.socket() as s:s.bind(('127.0.0.1',0));self.port=s.getsockname()[1]
            befehl=[str(exe),'--listen-ip','127.0.0.1','--listen-port',str(self.port),'--diffusion-model',str(t['m']),'--vae',str(t['vae']),'--llm',str(t['llm']),'--cfg-scale','1.0','--steps','4','--diffusion-fa','--vae-tiling']+['--offload-to-cpu']
            with self.log.open('wb') as aus:self.proc=subprocess.Popen(befehl,cwd=exe.parent,stdin=subprocess.DEVNULL,stdout=aus,stderr=subprocess.STDOUT,creationflags=HIDDEN)
            try:self.gruppe=cl.process_group(self.proc)
            except OSError:self.gruppe=None
            start=time.monotonic()
            try:
                while self.laeuft() and time.monotonic()-start<240:
                    pruefe(stop);update(f'FLUX wird geladen · {int(time.monotonic()-start)} s')
                    try:
                        with anfrage(self.port,'','v1/models',timeout=3) as r:
                            if r.status==200:return
                    except (OSError,ValueError):pass
                    time.sleep(1)
            except Abbruch:self.beenden();raise
            fehler=self.log.read_text(encoding='utf8',errors='replace')[-300:];self.beenden()
        raise ValueError('FLUX startet nicht. '+fehler)
    def bild(self,text,groesse,update,stop,seed=-1,referenzen=()):
        self.starten(update,stop);w,h=groesse
        d=dict(prompt=text,width=w,height=h,seed=seed,batch_count=1,output_format='png',sample_params=dict(sample_steps=4,guidance=dict(txt_cfg=1.0)))
        if referenzen:d['ref_images']=[self._b64(p) for p in referenzen]
        try:
            with anfrage(self.port,'','sdcpp/v1/img_gen',d,30) as r:job=json.load(r)
        except urllib.error.HTTPError as ex:
            if ex.code!=404 or referenzen:raise ValueError('FLUX HTTP '+str(ex.code)+' '+ex.read(200).decode(errors='replace')) from ex
            with anfrage(self.port,'','v1/images/generations',dict(prompt=text,n=1,size=f'{w}x{h}',output_format='png'),600) as r:return self._bild(json.load(r)['data'][0]['b64_json'])
        jid=str(job.get('id',''));start=time.monotonic()
        if not re.fullmatch(r'[\w-]{1,80}',jid):raise ValueError('FLUX hat keinen Auftrag angelegt.')
        while time.monotonic()-start<420:
            try:pruefe(stop)
            except Abbruch:
                try:anfrage(self.port,'',f'sdcpp/v1/jobs/{jid}/cancel',{},3).close()
                except (OSError,ValueError):pass
                raise
            if not self.laeuft():raise ValueError('FLUX wurde beendet. '+self.log.read_text(encoding='utf8',errors='replace')[-200:])
            with anfrage(self.port,'','sdcpp/v1/jobs/'+jid,timeout=20) as r:x=json.load(r)
            if x.get('status')=='completed':return self._bild(x['result']['images'][0]['b64_json'])
            if x.get('status') in('failed','cancelled'):raise ValueError('FLUX: '+str(x.get('error'))[:200])
            time.sleep(.5)
        raise ValueError('FLUX braucht zu lange.')
    @staticmethod
    def _b64(p):
        with Image.open(p) as im:
            im=im.convert('RGB');im.thumbnail((768,1344));b=io.BytesIO();im.save(b,'PNG');return base64.b64encode(b.getvalue()).decode()
    @staticmethod
    def _bild(b):
        with Image.open(io.BytesIO(base64.b64decode(b.split(',')[-1]))) as im:im=im.convert('RGB')
        if max(b-a for a,b in im.getextrema())<15:raise ValueError('Leeres Bild erhalten.')
        return im
SCHLECHT='static, still picture, text, subtitles, watermark, blurry, low quality, deformed, extra fingers, extra limbs, distorted face, morphing, camera shake'
SCHNELL=['--cache-mode','easycache','--vae-tile-overlap','0.25']
_schnell=[True]      # kennt die Engine die Beschleunigung nicht, merkt sich das Programm das
def bewegen(bild,text,ziel,sekunden,update,stop):
    """Macht aus einem Standbild einen kurzen Clip mit echter Bewegung."""
    t=videoteile();exe=programm('sd-cli')
    if not t:raise ValueError('Das Videomodell Wan 2.2 ist nicht auf diesem PC.')
    frames=max(49,min(81,int(sekunden*24/1.1)//4*4+1))      # unter 49 Bildern bewegt Wan fast nichts; der Film schneidet oder dehnt auf die Satzlänge;fehler=''
    protokoll=HOME/'Protokoll';protokoll.mkdir(exist_ok=True);start=ziel.with_name('.start-'+uuid.uuid4().hex[:6]+'.png');ziel.parent.mkdir(parents=True,exist_ok=True)
    with Image.open(bild) as im:
        from PIL import ImageOps
        ImageOps.fit(im.convert('RGB'),(416,736),Image.Resampling.LANCZOS).save(start)
    roh=ziel.with_name('.roh-'+uuid.uuid4().hex[:6]+'.avi')
    try:
        for schritte,n,extra in ([(12,frames,SCHNELL)] if _schnell[0] else [])+[(12,frames,[]),(12,49,[])]:
            befehl=[str(exe),'-M','vid_gen','--diffusion-model',str(t['m']),'--vae',str(t['vae']),'--t5xxl',str(t['t5']),'-p',text,'-n',SCHLECHT,'--cfg-scale','5.0','--sampling-method','euler','--steps',str(schritte),'--flow-shift','3.0','-W','416','-H','736','--video-frames',str(n),'--fps','24','-i',str(start),'--diffusion-fa','--offload-to-cpu','--vae-tiling','-s',str(int(time.time())%100000),'-o',str(roh)]+extra
            log=protokoll/'Wan.log'
            with log.open('wb') as aus:proc=subprocess.Popen(befehl,cwd=exe.parent,stdin=subprocess.DEVNULL,stdout=aus,stderr=subprocess.STDOUT,creationflags=HIDDEN)
            a=time.monotonic()
            try:
                while proc.poll() is None:
                    pruefe(stop)
                    if time.monotonic()-a>1800:break
                    if m:=re.findall(r'(\d+)/(\d+) - ',log.read_text(encoding='utf8',errors='replace')[-400:]):update(f'Szene wird lebendig · {m[-1][0]}/{m[-1][1]} · {int(time.monotonic()-a)} s')
                    else:update(f'Szene wird lebendig · {int(time.monotonic()-a)} s')
                    time.sleep(1)
            finally:
                if proc.poll() is None:proc.kill();proc.wait()
            if proc.returncode==0 and roh.is_file() and roh.stat().st_size>5000:
                r=subprocess.run([ff(),'-y','-loglevel','error','-i',str(roh),'-an','-vf','scale=1086:1922:flags=lanczos,crop=1080:1920,unsharp=5:5:0.5,scale=out_range=tv:out_color_matrix=bt709,setsar=1,format=yuv420p','-color_range','tv','-c:v','libx264','-preset','veryfast','-crf','17','-pix_fmt','yuv420p',str(ziel)],capture_output=True,creationflags=HIDDEN)
                if r.returncode==0:return ziel
                fehler=r.stderr.decode(errors='replace')[-200:]
            else:
                fehler=log.read_text(encoding='utf8',errors='replace')[-300:]
                if extra:
                    _schnell[0]=False;(protokoll/'Wan-schnell.log').write_text(log.read_text(encoding='utf8',errors='replace')[-3000:],encoding='utf8')
        raise ValueError('Die Bewegung hat nicht geklappt. '+fehler)
    finally:start.unlink(missing_ok=True);roh.unlink(missing_ok=True)
