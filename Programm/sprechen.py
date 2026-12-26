"""Figuren sprechen passend zur eigenen Tonspur: Kandinsky 6 Lite in ComfyUI. Startbild und fertige Aufnahme gehen gemeinsam hinein (Sprechknoten/)."""
import hashlib,wave,json,os,shutil,socket,subprocess,tempfile,time,uuid
from pathlib import Path
from PIL import Image,ImageOps
import comfy_lokal as cl,modelle
from ki import Abbruch,pruefe
from produktion import HOME,HIDDEN,ff
MODELLE=modelle.ORDNER/'Kandinsky';KNOTEN=HOME/'Sprechknoten'
B,H,FPS=480,864,24
VORLAUF=12            # Bilder Stille vor dem Satz, werden abgeschnitten: Ohne Anlauf bleibt der Mund am Anfang starr (live gemessen)
LAENGSTE=5.6          # Sekunden. Trainiert sind 5, etwas mehr geht
TEIL=3.9              # Sekunden. Längere Aufnahmen verlieren das Startbild und erfinden Figuren (live gefunden), deshalb werden sie geteilt
_kaputt=[0]
def farben(im):
    """RGB-Verteilung oben und in drei überlappenden Spalten. Keine Gesichtserkennung."""
    def histogramm(box):
        werte=[0]*512
        rgb=iter(im.crop(box).tobytes())
        for r,g,b in zip(rgb,rgb,rgb):
            werte[64*(r//32)+8*(g//32)+b//32]+=1
        return werte
    return [histogramm((0,0,90,120))]+[histogramm((x,0,x+40,120)) for x in (0,25,50)]

def bildwechsel(bild,clip,dauer):
    """Grobe Abweichungen vom Startbild über mehrere Stichproben erkennen."""
    from statistics import median
    with Image.open(bild) as im:vorlage=farben(ImageOps.fit(im.convert('RGB'),(90,160)))
    cmd=[ff(),'-v','error','-i',str(clip),'-t',str(min(LAENGSTE,dauer)),'-an','-vf','fps=3,scale=90:160','-pix_fmt','rgb24','-f','rawvideo','-']
    r=subprocess.run(cmd,capture_output=True,creationflags=HIDDEN,timeout=40)
    size=90*160*3
    if r.returncode or len(r.stdout)<size or len(r.stdout)%size:raise ValueError('Keine vollständige Clipprobe')
    werte=[]
    for i in range(0,len(r.stdout),size):
        frame=Image.frombytes('RGB',(90,160),r.stdout[i:i+size])
        abstand=[sum(abs(a-b) for a,b in zip(u,v))/(2*sum(u)) for u,v in zip(vorlage,farben(frame))]
        # Hohe lokale UND globale Abweichung. Einzelne Handbewegungen reichen nicht.
        werte.append(min(abstand[0]/.38,max(abstand[1:])/.54))
    return median(werte)

def geste(gefuehl):
    # Eine Hauptbewegung pro Satz. Augen und Kopf reagieren zeitversetzt.
    return {
        'erschrocken':'Eyes widen first, then the chin pulls back and settles.',
        'wütend':'Lean forward once on the stressed word, then ease back.',
        'verletzt':'Glance down briefly, then lift the eyes before the head.',
        'freudig':'Cheeks lift, followed by one light nod.',
        'überlegen':'Raise one eyebrow, then tilt the chin slightly.'
    }.get(gefuehl,'Shift gaze first, then follow with a small head turn.')

def bewegungsprobe(clip,dauer):
    """Prüft das Rohvideo ohne Untertitel. Kleine Helligkeitsschwankungen ignorieren."""
    from PIL import ImageChops
    cmd=[ff(),'-v','error','-xerror','-i',str(clip),'-t',str(min(6,dauer)),
         '-an','-vf','fps=8,scale=90:160:flags=area','-pix_fmt','gray','-f','rawvideo','-']
    r=subprocess.run(cmd,capture_output=True,creationflags=HIDDEN,timeout=45)
    size=90*160
    if r.returncode or len(r.stdout)<size or len(r.stdout)%size:
        raise ValueError('Keine lesbare Bewegungsprobe')
    alt=None
    still=rekord=dunkel=0
    for i in range(0,len(r.stdout),size):
        im=Image.frombytes('L',(90,160),r.stdout[i:i+size])
        dunkel=dunkel+1 if im.getextrema()[1]<12 else 0
        if dunkel>=3:return 5.,'Schwarzbild im Clip'
        if alt is None or sum(ImageChops.difference(alt,im).histogram()[6:])>=12:
            alt=im
            still=0
        else:
            still+=1
            rekord=max(rekord,still)
    if rekord>=9:return 2+rekord/50,f'Bild steht etwa {rekord/8:.1f} s still'
    return 0.,''

def auswahl(clip,probe,nochmal,fehler):
    """Ein gemeinsames Budget für Bildwechsel, Stillstand und Schwarzbild."""
    try:
        wert,grund=probe(clip)
        if wert>=1:
            neu=nochmal()
            test,hinweis=probe(neu)
            if test<wert:return neu,hinweis
        return clip,grund
    except (OSError,ValueError,subprocess.TimeoutExpired) as ex:
        fehler('Clipprobe',ex)
        return clip,'Bildvergleich unvollständig'

def fruchtprobe(bild,clip,dauer,nochmal,fehler,*,bewegung=False):
    def probe(datei):
        wert=bildwechsel(bild,datei,dauer)
        risiko,grund=bewegungsprobe(datei,dauer) if bewegung else (0.,'')
        if wert>=1:
            return risiko+min(1.9,wert),', '.join(filter(None,[grund,'Starke Abweichung vom Startbild']))
        return risiko,grund
    return auswahl(clip,probe,nochmal,fehler)

def teile(wav,von,bis,text):
    """Lange Sätze in kurze Aufnahmen schneiden, möglichst am Satzende und immer an der leisesten Stelle. [(von, bis, Text)]"""
    n=-(-int((bis-von)*100)//round(TEIL*100))
    if n<2:return [(von,bis,text)]
    w=text.split()
    if len(w)<n:return [(von,bis,text)]
    laengen=[0]
    for x in w:laengen.append(laengen[-1]+len(x)+1+3*(x[-1] in '.!?,:'))
    schnitte=[0]
    for k in range(1,n):
        ziel=laengen[-1]*k/n;frei=range(schnitte[-1]+1,len(w)-(n-k)+1)
        schnitte.append(min(frei,key=lambda i:abs(laengen[i]-ziel)-laengen[-1]*(.22 if w[i-1][-1] in '.!?' else .08 if w[i-1][-1] in ',:' else 0)))
    schnitte.append(len(w));zeiten=[von]
    with wave.open(str(wav),'rb') as f:
        hz=f.getframerate();block=max(1,hz//50)
        for i in schnitte[1:-1]:
            t=von+(bis-von)*laengen[i]/laengen[-1];a=max(zeiten[-1]+1.,t-.6);b=min(bis-1.,t+.6)
            if f.getsampwidth()!=2 or b<=a:zeiten.append(t);continue
            f.setpos(min(f.getnframes(),round(a*hz)));d=memoryview(f.readframes(round((b-a)*hz))).cast('h');k=f.getnchannels()
            laut=[max(map(abs,d[j:j+block*k])) for j in range(0,max(0,len(d)-block*k+1),block*k)]
            glatt=[max(laut[max(0,j-2):j+3]) for j in range(len(laut))]
            zeiten.append(a+(min(range(len(glatt)),key=lambda j:(glatt[j],abs(j-len(glatt)/2)))+.5)*block/hz if glatt else t)
    zeiten.append(bis)
    if max(b-a for a,b in zip(zeiten,zeiten[1:]))>LAENGSTE:return [(von,bis,text)] if bis-von<=LAENGSTE else []
    return [(a,b,' '.join(w[i:j])) for a,b,i,j in zip(zeiten,zeiten[1:],schnitte,schnitte[1:])]

def verbinden(clips,dauern,ziel,nah=True):
    """Teilaufnahmen hintereinander. Jede zweite ist etwas näher, dann wirkt der Übergang wie ein gewollter Schnitt."""
    ein=[x for c in clips for x in('-i',str(c))]
    f=';'.join(f"[{i}:v]fps={FPS},tpad=stop_mode=clone:stop_duration=1,trim=duration={d:.4f},setpts=PTS-STARTPTS"+(',scale=1232:2190:flags=lanczos,crop=1080:1920:76:90' if i%2 and nah else '')+f",setsar=1[v{i}]" for i,d in enumerate(dauern))
    r=subprocess.run([ff(),'-y','-loglevel','error',*ein,'-filter_complex',f+';'+''.join(f'[v{i}]' for i in range(len(clips)))+f'concat=n={len(clips)}:v=1:a=0[v]','-map','[v]','-pix_fmt','yuv420p','-color_range','tv','-c:v','libx264','-preset','veryfast','-crf','17',str(ziel)],capture_output=True,creationflags=HIDDEN)
    if r.returncode:raise ValueError('Sprechclips lassen sich nicht verbinden. '+r.stderr.decode(errors='replace')[-200:])

def toncode(wav,von,bis):
    # Auch ein gleich langer neuer Take hat andere Mundbewegungen.
    with wave.open(str(wav),'rb') as w:
        hz=w.getframerate()
        start=min(w.getnframes(),round(von*hz))
        w.setpos(start)
        return hashlib.sha256(w.readframes(max(0,round(bis*hz)-start))).hexdigest()[:16]

def bereit():
    paket=HOME/'Sprechknoten.zip'
    if not (KNOTEN/'__init__.py').is_file() and paket.is_file():shutil.unpack_archive(paket,KNOTEN)
    if time.monotonic()<_kaputt[0] or not modelle.fertig('kandinsky') or not (KNOTEN/'__init__.py').is_file():return False
    try:cl.installation();return True
    except (ValueError,OSError):return False
def graph(bild,wav,prompt,ton_text,frames,seed):
    n=lambda k,**i:dict(class_type=k,inputs=i)
    return {
     '1':n('UNETLoader',unet_name='k6_lite_distill.safetensors',weight_dtype='default'),
     '2':n('DualCLIPLoader',clip_name1='qwen_2.5_vl_7b_fp8_scaled.safetensors',clip_name2='clip_l.safetensors',type='kandinsky5',device='default'),
     '3':n('VAELoader',vae_name='hunyuan_video_vae_bf16.safetensors'),
     '5':n('Kandinsky6TextEncode',clip=['2',0],video_caption=prompt,audio_caption=ton_text),
     '7':n('Kandinsky6EmptyLatent',width=B,height=H,length=frames,fps=float(FPS),batch_size=1),
     '8':n('LoadImage',image=bild),
     '10':n('VAEEncode',pixels=['8',0],vae=['3',0]),
     '11':n('Kandinsky6ImageToVideoAudio',positive=['5',0],negative=['5',0],empty_latent=['7',0],reference_latent=['10',0]),
     '12':n('PixelstudioTonFest',joint_latent=['11',2],wav=wav,tod_vae='v1-44.pth'),
     '13':n('Kandinsky6Sampler',model=['1',0],seed=seed,steps=10,cfg=1.0,sampler_name='euler',scheduler='simple',positive=['11',0],negative=['11',1],latent_image=['12',0],denoise=1.0),
     '14':n('Kandinsky6RemoveReferenceLatent',joint_latent=['13',0]),
     '15':n('VAEDecodeTiled',samples=['14',0],vae=['3',0],tile_size=256,overlap=64,temporal_size=32,temporal_overlap=8),
     '16':n('CreateVideo',images=['15',0],fps=float(FPS)),
     '17':n('SaveVideo',video=['16',0],filename_prefix='sprech',format='mp4',codec='h264')}
class Sprecher:
    def __init__(self):self.proc=self.gruppe=None;self.port=0;self.basis=None;self.log=HOME/'Protokoll'/'Sprechen.log'
    def laeuft(self):return bool(self.proc and self.proc.poll() is None)
    def beenden(self):
        p,g,b=self.proc,self.gruppe,self.basis;self.proc=self.gruppe=self.basis=None
        if g:g()
        if p and p.poll() is None:
            p.kill();p.wait()
        if b:shutil.rmtree(b,ignore_errors=True)
    def starten(self,update,stop):
        if self.laeuft():return
        self.beenden();exe,app=cl.installation();cl.ROOT.mkdir(parents=True,exist_ok=True);self.log.parent.mkdir(exist_ok=True)
        self.basis=Path(tempfile.mkdtemp(prefix='Sprechen-',dir=cl.ROOT));(self.basis/'input').mkdir();shutil.copytree(KNOTEN,self.basis/'custom_nodes'/'ps_sprechen',ignore=shutil.ignore_patterns('__pycache__'))
        with socket.socket() as s:s.bind(('127.0.0.1',0));self.port=s.getsockname()[1]
        befehl=[str(exe),'-s',str(app),'--base-directory',str(self.basis),'--models-directory',str(MODELLE),'--listen','127.0.0.1','--port',str(self.port),'--disable-auto-launch','--disable-all-custom-nodes','--whitelist-custom-nodes','ps_sprechen','--offline','--disable-metadata','--database-url','sqlite:///:memory:','--preview-method','none','--reserve-vram','0.8']
        with self.log.open('wb') as aus:self.proc=subprocess.Popen(befehl,cwd=app.parent,stdin=subprocess.DEVNULL,stdout=aus,stderr=subprocess.STDOUT,creationflags=HIDDEN,env={**os.environ,'PYTHONUTF8':'1','PYTHONDONTWRITEBYTECODE':'1','HF_HUB_OFFLINE':'1'})
        try:self.gruppe=cl.process_group(self.proc)
        except OSError:self.gruppe=None
        t=time.monotonic()
        while True:
            pruefe(stop)
            if not self.laeuft() or time.monotonic()-t>240:raise ValueError('Sprech-KI startet nicht. '+self.ende())
            try:
                if 'PixelstudioTonFest' in cl.local(self.port,'object_info/PixelstudioTonFest',timeout=3):return
                raise ValueError('Der Sprech-Baustein wurde nicht geladen. '+self.ende())
            except (OSError,json.JSONDecodeError):pass
            update('Sprech-KI startet …');time.sleep(1)
    def ende(self):
        try:return self.log.read_text(encoding='utf8',errors='replace')[-500:]
        except OSError:return ''
    def clip(self,bild,ton,von,bis,prompt,ton_text,ziel,update,stop,seed):
        """Stürzt der Dienst ab (live gesehen: Abbruch beim Entpacken der Bilder), startet er einmal neu und rechnet denselben Satz noch mal."""
        for versuch in (0,1):
            try:return self._clip(bild,ton,von,bis,prompt,ton_text,ziel,update,stop,seed+versuch)
            except Abbruch:raise
            except (OSError,ValueError) as ex:
                tot=isinstance(ex,OSError) or not self.laeuft();ende=self.ende();self.beenden()
                if versuch or not tot:raise ex if isinstance(ex,ValueError) else ValueError('Sprech-KI ist abgestürzt. '+ende) from ex
                update('Sprech-KI startet neu …')
    def _clip(self,bild,ton,von,bis,prompt,ton_text,ziel,update,stop,seed):
        """Ein Clip, der exakt bei „von“ in der Aufnahme beginnt."""
        dauer=bis-von;frames=max(61,-(-int(dauer*FPS+1+VORLAUF)//4)*4+1);self.starten(update,stop);k=uuid.uuid4().hex[:8]
        with Image.open(bild) as im:ImageOps.fit(im.convert('RGB'),(B,H),Image.Resampling.LANCZOS).save(self.basis/'input'/f'{k}.png')
        wav=self.basis/'input'/f'{k}.wav'
        r=subprocess.run([ff(),'-y','-loglevel','error','-ss',f'{von:.3f}','-t',f'{dauer:.3f}','-i',str(ton),'-af',f'adelay={round(1000*VORLAUF/FPS)}:all=1,apad','-t',f'{frames/FPS+.1:.3f}','-ac','1','-ar','44100','-c:a','pcm_s16le',str(wav)],capture_output=True,creationflags=HIDDEN)
        if r.returncode:raise ValueError('Tonspur für die Szene nicht lesbar. '+r.stderr.decode(errors='replace')[-200:])
        job=cl.local(self.port,'prompt',dict(prompt=graph(f'{k}.png',str(wav),prompt,ton_text,frames,seed),client_id=k),timeout=30)['prompt_id'];t=time.monotonic()
        while True:
            try:pruefe(stop)
            except Abbruch:self.beenden();raise
            if not self.laeuft():raise ValueError('Sprech-KI wurde beendet. '+self.ende())
            if time.monotonic()-t>1500:raise ValueError('Sprech-KI braucht zu lange.')
            e=cl.local(self.port,'history/'+job,timeout=30).get(job)
            if e:break
            update(f'Figur spricht · {int(time.monotonic()-t)} s');time.sleep(1)
        st=e.get('status',{})
        if st.get('status_str')=='error':raise ValueError('Sprech-KI: '+next((str(v.get('exception_message','')) for a,v in st.get('messages',[]) if a=='execution_error'),'Fehler')[:400])
        dateien=[d for o in e.get('outputs',{}).values() for l in o.values() if isinstance(l,list) for d in l if isinstance(d,dict) and str(d.get('filename','')).endswith('.mp4')]
        if not dateien:raise ValueError('Sprech-KI hat keinen Clip geliefert.')
        roh=self.basis/'output'/dateien[0].get('subfolder','')/dateien[0]['filename'];ziel.parent.mkdir(parents=True,exist_ok=True)
        if not roh.resolve().is_relative_to(self.basis.resolve()) or not roh.is_file():raise ValueError('Clip nicht gefunden.')
        r=subprocess.run([ff(),'-y','-loglevel','error','-i',str(roh),'-an','-vf',f'trim=start_frame={VORLAUF},setpts=PTS-STARTPTS,'+'scale=1080:1944:flags=lanczos,crop=1080:1920,unsharp=5:5:0.4,scale=out_range=tv:out_color_matrix=bt709,setsar=1,format=yuv420p','-color_range','tv','-c:v','libx264','-preset','veryfast','-crf','17',str(ziel)],capture_output=True,creationflags=HIDDEN)
        if r.returncode:raise ValueError('Clip nicht lesbar. '+r.stderr.decode(errors='replace')[-200:])
        roh.unlink(missing_ok=True);wav.unlink(missing_ok=True);(self.basis/'input'/f'{k}.png').unlink(missing_ok=True);return ziel
    def kaputt(self):_kaputt[0]=time.monotonic()+1800;self.beenden()
