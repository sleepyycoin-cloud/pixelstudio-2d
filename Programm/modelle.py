"""Lädt optionale Modelle von Hugging Face im Hintergrund. Läuft neben der Warteschlange, setzt Abgebrochenes fort und prüft Größe und SHA-256."""
import hashlib,json,re,shutil,threading,time,urllib.request as http,urllib.error,urllib.parse
from produktion import HOME
ORDNER=HOME/'Modelle'
PAKETE={
 'kandinsky':dict(name='Kandinsky 6 Lite',zweck='Figuren sprechen passend zur Stimme.',dateien=[
    ('kandinskylab/Kandinsky-6.0-Lite-distill-5s-Diffusers','transformer/diffusion_pytorch_model.safetensors','Kandinsky/diffusion_models/k6_lite_distill.safetensors'),
    ('Comfy-Org/Qwen-Image_ComfyUI','split_files/text_encoders/qwen_2.5_vl_7b_fp8_scaled.safetensors','Kandinsky/text_encoders/qwen_2.5_vl_7b_fp8_scaled.safetensors'),
    ('Comfy-Org/HunyuanVideo_repackaged','split_files/text_encoders/clip_l.safetensors','Kandinsky/text_encoders/clip_l.safetensors'),
    ('Comfy-Org/HunyuanVideo_repackaged','split_files/vae/hunyuan_video_vae_bf16.safetensors','Kandinsky/vae/hunyuan_video_vae_bf16.safetensors'),
    ('hkchengrex/MMAudio','ext_weights/v1-44.pth','Kandinsky/audio_vae/v1-44.pth'),
    ('nvidia/bigvgan_v2_44khz_128band_512x','bigvgan_generator.pt','Kandinsky/audio_vae/bigvgan_vocoder/bigvgan_generator.pt'),
    ('nvidia/bigvgan_v2_44khz_128band_512x','config.json','Kandinsky/audio_vae/bigvgan_vocoder/config.json')])}
def fertig(key):
    return all((ORDNER/z).is_file() for _,_,z in PAKETE[key]['dateien'])
def _hole(url,kopf=None,timeout=60):
    if not url.startswith('https://huggingface.co/'):raise ValueError('Nur Hugging Face erlaubt.')
    return http.urlopen(http.Request(url,headers={'User-Agent':'Pixelstudio',**(kopf or {})}),timeout=timeout)
def beschreibung(repo,datei):
    """Größe und Prüfsumme laut Hugging Face."""
    ordner=datei.rsplit('/',1)[0] if '/' in datei else ''
    with _hole(f'https://huggingface.co/api/models/{repo}/tree/main'+('/'+urllib.parse.quote(ordner) if ordner else '')) as r:
        for x in json.load(r):
            if x.get('path')==datei:return int((x.get('lfs') or {}).get('size') or x['size']),(x.get('lfs') or {}).get('oid','').replace('sha256:','')
    raise ValueError(f'{datei} gibt es bei {repo} nicht mehr.')
def angefangen():
    """Pakete, deren Download schon einmal lief."""
    return [k for k,p in PAKETE.items() if not fertig(k) and any((ORDNER/z).is_file() or (ORDNER/(z+'.teil')).is_file() for _,_,z in p['dateien'])]
class Lader:
    """Ein Download nach dem anderen."""
    def __init__(self,melde=lambda:None):
        self.melde=melde;self.sperre=threading.RLock();self.liste=[];self.stand={};self.stop=threading.Event();self.faden=None
    def starten(self,key):
        if key not in PAKETE:raise ValueError('Unbekanntes Modell.')
        with self.sperre:
            if fertig(key) or key in self.liste:return
            self.liste.append(key);self.stand[key]=dict(text='Wartet …',prozent=0,fehler='')
            if not self.faden or not self.faden.is_alive():
                self.stop.clear();self.faden=threading.Thread(target=self._lauf,daemon=True);self.faden.start()
        self.melde()
    def anhalten(self):
        with self.sperre:self.liste.clear();self.stop.set()
    def status(self):
        with self.sperre:return [dict(key=k,name=p['name'],zweck=p['zweck'],da=fertig(k),laeuft=k in self.liste,**self.stand.get(k,dict(text='',prozent=0,fehler=''))) for k,p in PAKETE.items()]
    def _sag(self,k,text,prozent=None,fehler=''):
        with self.sperre:
            s=self.stand.setdefault(k,dict(prozent=0));s.update(text=text,fehler=fehler)
            if prozent is not None:s['prozent']=int(prozent)
        self.melde()
    def _lauf(self):
        while True:
            with self.sperre:
                if not self.liste:self.faden=None;return
                k=self.liste[0]
            try:
                self._paket(k);self._sag(k,'Fertig',100)
            except InterruptedError:self._sag(k,'Angehalten. Geht beim nächsten Klick weiter.')
            except Exception as ex:self._sag(k,'',fehler=str(ex)[:220])
            with self.sperre:
                if self.liste and self.liste[0]==k:self.liste.pop(0)
            self.melde()
    def _paket(self,k):
        offen=[]
        for repo,datei,ziel in PAKETE[k]['dateien']:
            self._sag(k,'Prüfe Dateien …');offen.append((repo,datei,ORDNER/ziel,*beschreibung(repo,datei)))
        gesamt=sum(o[3] for o in offen);da=sum(o[3] for o in offen if o[2].is_file())
        teil=sum(o[2].with_name(o[2].name+'.teil').stat().st_size for o in offen if o[2].with_name(o[2].name+'.teil').is_file())
        ORDNER.mkdir(parents=True,exist_ok=True);frei=shutil.disk_usage(ORDNER).free
        if frei<gesamt-da-teil+6_000_000_000:raise ValueError(f'Zu wenig Platz: Es fehlen {(gesamt-da-teil+6_000_000_000-frei)/1e9:.0f} GB auf der Festplatte.')
        for repo,datei,ziel,groesse,summe in offen:
            if ziel.is_file():continue
            self._datei(k,repo,datei,ziel,groesse,summe,da,gesamt);da+=groesse
    def _datei(self,k,repo,datei,ziel,groesse,summe,da,gesamt):
        teil=ziel.with_name(ziel.name+'.teil');ziel.parent.mkdir(parents=True,exist_ok=True);pech=0
        url=f'https://huggingface.co/{repo}/resolve/main/'+urllib.parse.quote(datei)
        while (n:=teil.stat().st_size if teil.exists() else 0)<groesse:
            if self.stop.is_set():raise InterruptedError
            vorher=n
            try:
                with _hole(url,{'Range':f'bytes={n}-'} if n else {},90) as r:
                    if n and r.status!=206:n=0
                    with teil.open('ab' if n else 'wb') as f:
                        zuletzt=0;t=time.monotonic();anfang=n
                        while b:=r.read(2**20):
                            if self.stop.is_set():raise InterruptedError
                            f.write(b);n+=len(b)
                            if time.monotonic()-zuletzt>1:
                                zuletzt=time.monotonic();v=(n-anfang)/max(.5,zuletzt-t);rest=(gesamt-da-n)/max(1,v)/60
                                self._sag(k,f'{(da+n)/1e9:.1f} von {gesamt/1e9:.1f} GB · noch etwa {max(1,round(rest))} min',100*(da+n)/gesamt)
            except urllib.error.HTTPError as ex:
                if ex.code in(401,403,404):raise ValueError(f'Hugging Face gibt {datei} nicht frei (HTTP {ex.code}).') from ex
                if ex.code==416:teil.unlink()
            except OSError:pass
            if n<=vorher:
                pech+=1
                if pech>8:raise ValueError('Verbindung zu Hugging Face bricht immer wieder ab. Klick später noch einmal auf „Laden“.')
            else:pech=0
            if n<groesse and self.stop.wait(min(30,2+2*pech)):raise InterruptedError
        self._sag(k,'Prüfe die Datei …')
        if teil.stat().st_size!=groesse:teil.unlink();raise ValueError('Dateigröße stimmt nicht. Bitte noch einmal laden.')
        if re.fullmatch('[0-9a-f]{64}',summe):
            with teil.open('rb') as f:h=hashlib.file_digest(f,'sha256').hexdigest()
            if h!=summe:teil.unlink();raise ValueError('Prüfsumme stimmt nicht. Bitte noch einmal laden.')
        teil.replace(ziel)
