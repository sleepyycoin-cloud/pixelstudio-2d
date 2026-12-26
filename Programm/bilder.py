"""Bilder kommen immer aus dem lokalen ComfyUI. Eigene Fotos und Clips werden nur eingesetzt."""
import json,os,re,secrets,shutil,subprocess,threading,time,uuid
from pathlib import Path
from PIL import Image,ImageOps
import comfy_lokal as cl,flux,modelle
from ki import Wichtig,Abbruch,pruefe
from produktion import HIDDEN,HOME
from stile import STILE,GEFUEHLE
VIDEO=('.mp4','.mov','.webm','.mkv','.avi','.m4v')
FOTO=('.jpg','.jpeg','.png','.webp','.bmp','.gif')
GROESSE=(768,1344)
SCHNITT=['medium shot','close-up','wide shot','low angle shot','over-the-shoulder view','three-quarter view']
def ohne_haar(t):
    """Die KI beschreibt trotz Verbot Alter und Haare. Beides macht aus der Frucht wieder einen Menschen."""
    t=re.sub(r'^\s*(?:(?:young|old|adult)\s+)?(?:man|woman|guy|girl|boy|lady|person|character)\b\s*,?\s*','',t,flags=re.I)
    teile=[x.strip() for x in t.split(',')]
    return ', '.join(x for x in teile if x and not re.search(r'\b(hair|haired|beard|mustache|ponytail|bun|curls|curly|crown|skin|seeds)\b|\b(early|mid|late)\b.*\d|\b\d+s?\b|\b(?:twenties|thirties|forties|fifties|sixties|seventies|years old)\b',x,re.I)) or 'elegant clothes'
def person(p,f):
    fr=f.get('frucht') if p['stil']=='frucht' else ''
    g='woman' if f.get('weiblich') else 'man'
    if fr:       # Wörter wie „woman“ zerstören den Obst-Kopf, deshalb nur über Wimpern und Kleidung andeuten
        g='long eyelashes and full lips' if f.get('weiblich') else 'thick eyebrows'
        return f"an anthropomorphic {fr} character, giant realistic {fr} head with big expressive eyes, {g} and a mouth on the {fr}, upright clothed body with hands, wearing {ohne_haar(f['aussehen'])}, a single whole {fr} with textured fruit peel around the eyes and mouth, entire fruit silhouette visible"
    if p['stil'] in ('legende','blender'):return f"flat cartoon character with a big round white head and dot eyes, {f['aussehen']}"
    if p['stil']=='real':return f"an adult {g}, {f['aussehen']}"
    return f['aussehen']
MUSKEL=[
    (r'quadrizeps|quadriceps|oberschenkelvorderseite','quadriceps on the front of the thigh','front'),
    (r'hamstrings?|beinbeuger|oberschenkelrückseite','hamstrings on the back of the thigh','rear'),
    (r'gluteus|gesäßmuskel|gesaessmuskel','gluteus maximus','rear three-quarter'),
    (r'\bbizeps|\bbiceps','biceps on the front of the upper arm','front'),
    (r'\btrizeps|\btriceps','triceps on the back of the upper arm','rear'),
    (r'\bwaden?|\bcalf\b|\bcalves\b','calf muscles below the knee','rear'),
    (r'brustmuskel|pectoralis','pectoralis major','front'),
    (r'bauchmuskel|rectus abdominis','rectus abdominis','front'),
    (r'deltamuskel|deltoid','deltoid at the shoulder','side'),
]
def rotanteil(im):
    # Farbindiz, keine Aussage über die anatomische Position.
    klein=im.convert('RGB').resize((90,160))
    pixel=klein.get_flattened_data() if hasattr(klein,'get_flattened_data') else klein.getdata()
    return sum(r>120 and r>1.5*g and r>1.4*b for r,g,b in pixel)/(90*160)

def markiert(p,s):
    return p['stil']=='anatomie' and not s.get('eigen') and not s.get('bild_en','').startswith('!') and 'glowing in bright red' in prompt(p,s)

def markierung_pruefen(p,s,pfad,nochmal):
    if not markiert(p,s):return pfad
    with Image.open(pfad) as im:alt=rotanteil(im)
    if alt>=.005:return pfad
    neu=nochmal()
    with Image.open(neu) as im:
        anteil=rotanteil(im)
    return neu if .005<=anteil<.55 else pfad

def anatomie(p,s,text):
    detail=re.search(r'\b(macro|close[- ]?up|cutaway|cross[- ]section)\b',text,re.I)
    ziel=next(((m,v) for quelle in (s.get('text',''),text) for muster,m,v in MUSKEL if re.search(muster,quelle,re.I)),None)
    if ziel:
        muskel,ansicht=ziel
        text=re.sub(r'\b(front|rear|side|back|profile) (view|angle|profile)\b','',text,flags=re.I)
        text=re.sub(r'\bonly (?:the )?[^,.;]{1,60} glowing in (?:bright )?\w+','',text,flags=re.I)
        text=f'{ansicht} view, only the {muskel} glowing in bright red, all adjacent muscles grey, '+text
    if detail:
        for f in p['figuren']:
            if f['name']:text=re.sub(r"\b"+re.escape(f['name'])+r"(?:'s)?\b",'the athlete',text,flags=re.I)
        return 'cropped anatomical detail filling the frame, '+text
    if p['figuren'] and not re.search(r'\bHeld\b',text,re.I):
        text=person(p,p['figuren'][0])+', '+text
    return text

def motiv(p,s):
    text=s['bild_en'] or s['bild'] or s['text']
    if p['stil']=='frucht' and not text.startswith('!'):
        text=re.sub(r'\b(woman|girl|lady|man|boy|guy|person|human)\b','fruit character',text,flags=re.I)
        text=re.sub(r'\b(mouth speaking|mouth open(?: mid-sentence)?|lips parted softly)\b','',text,flags=re.I)
    if p['stil']=='strich':
        for f in p['figuren']:
            text=re.sub(r'\bstick\s*figure\s+'+re.escape(f['rolle'])+r'\b',lambda _:f['name'],text,flags=re.I)
    return text

def besetzung(p,s):
    """Sprecher zuerst. Namen auf Fotos oder in Blickrichtungen sind keine zweite Person im Raum."""
    text=motiv(p,s)
    if p['stil']=='anatomie' and re.search(r'\b(macro|close[- ]?up|cutaway|cross[- ]section)\b',text,re.I):return []
    dialog=STILE[p['stil']]['art']=='dialog'
    aktiv=[f for f in p['figuren'] if dialog and f['rolle']==s['rolle']]
    for f in p['figuren']:
        if not f['name'] or f in aktiv:continue
        for m in re.finditer(r'\b'+re.escape(f['name'])+r'\b',text,re.I):
            if dialog and re.search(r'(?:\b(?:photo|image|picture|portrait|snapshot|poster|photograph)\s+(?:of|showing)|\b(?:looks?|looking|glances?|glancing|stares?|staring)\s+(?:at|towards?))\s*$',text[:m.start()],re.I):continue
            aktiv.append(f)
            break
    return aktiv[:2]

def prompt(p,s,i=0,zusatz=''):
    if (s['bild_en'] or '').startswith('!'):return s['bild_en'][1:].strip()
    st=STILE[p['stil']];text=motiv(p,s)
    if p['stil']=='anatomie':text=anatomie(p,s,text)
    figuren=besetzung(p,s) if st['art']=='dialog' else p['figuren']
    for f in figuren:
        if not f['name'] or not re.search(r'\b'+re.escape(f['name'])+r"(?:'s)?\b",text,re.I):continue
        erst=[True]
        def ein(m):
            if erst[0]:erst[0]=False;return person(p,f)+(' ' if m[0].lower().endswith("'s") else '')
            return 'the character'
        text=re.sub(r'\b'+re.escape(f['name'])+r"(?:'s)?\b",ein,text,flags=re.I)
    if st['art']=='dialog' and figuren:
        haupt=figuren[0]
        if haupt['rolle']==s['rolle'] and person(p,haupt) not in text:
            text=person(p,haupt)+', '+text
        if p['stil']=='frucht':
            text=('Exactly two fruit characters. ' if len(figuren)==2 else 'Single fruit character. ')+text
        elif len(figuren)==2:
            text='Two distinct people. Speaker in foreground, listener in reverse angle with separate clothing. '+text
        else:
            text='One visible speaker only. '+text
    if p['stil']=='frucht':
        text=re.sub(r'\b(woman|girl|lady|man|boy|guy|person)\b','character',text,flags=re.I)
        if figuren and figuren[0]['rolle']==s['rolle'] and figuren[0].get('frucht'):
            # Das Foto im Bild ist eine Requisite, keine neue Person am Drehort.
            if re.search(r'\b(mein(?:em|en|es)? (?:foto|bild|porträt)|(?:foto|bild) von mir)\b',s.get('text',''),re.I):
                frucht=figuren[0]['frucht']
                text=re.sub(r'\b(photo(?:graph)?|picture|portrait|snapshot)\b(?!\s+(?:of|showing)\b)',
                            lambda m:f"printed {m[0]} showing the exact same {frucht}-headed character with identical clothes and facial features",text,count=1,flags=re.I)
        if len(figuren)==1:
            for f in p['figuren']:
                if f not in figuren and f['name']:
                    text=re.sub(r'\b'+re.escape(f['name'])+r'\b','the off-camera listener',text,flags=re.I)
    if st['art']=='dialog':
        # Nah dran und mitten im Satz: Nur so bewegt das Videomodell später sichtbar den Mund
        text=re.sub(r'\b(extreme )?(wide|full[- ]?(body|length)?|long|establishing)([- ](angle|shot|view))+\b','medium close-up',text,flags=re.I)
        gef=GEFUEHLE.get(s['gefuehl'],GEFUEHLE['neutral'])[1];mund='caught mid-sentence, mouth open while speaking'
        if modelle.fertig('kandinsky'):          # Sprech-KI braucht einen geschlossenen Mund als Start, sonst bleibt er offen stehen
            text=re.sub(r',?\s*(both |with )?(his |her |their )?mouths? (wide |slightly )?open(ed)?( mid-(speech|sentence))?( while (speaking|talking))?|,?\s*mid-(speech|sentence)','',text,flags=re.I)
            gef=re.sub(r',?\s*open mouth','',gef);mund='lips closed, about to speak'
        text=re.sub(r'\bfull[- ]body\b|\bstanding\b','',text,flags=re.I)+f', {gef}, {mund}, speaker face clearly visible, mouth unobstructed'
        if not re.search(r'close[- ]?up|angle|shot|view|profile',text,re.I):
            side='right' if s['rolle']=='A' else 'left'
            text=('medium shot' if i%4<2 else 'close-up')+f', three-quarter view facing screen {side}, '+text
    if not re.search(r'close-?up|wide|shot|angle|view|macro|cross-section',text,re.I):text=SCHNITT[i%len(SCHNITT)]+' of '+text
    if p['stil']=='anatomie' and text.startswith('cropped anatomical detail'):
        return ', '.join(x for x in (text,st['look'],zusatz,'vertical composition') if x)
    if p['stil']=='frucht':return ', '.join(x for x in ('cinematic medium close-up photo of '+text,p.get('welt',''),zusatz,st['look']) if x)      # Figur zuerst, sonst dominiert der Ort
    return ', '.join(x for x in (st['look'],text,p.get('welt','') if st['art']!='stumm' else '',zusatz,'vertical composition') if x)
# ---- Speicher und Gerät: löst Engpässe selbst statt zu warten
RAM_MIN=6.5      # GB. FLUX und Wan lagern in den RAM aus; belegt ihn ein Textmodell, brechen sie ab (live gefunden)
class Bildwerk:
    def __init__(self,ki,einstellungen):
        self.ki=ki;self.e=einstellungen;self.sitzung=None;self.server=None;self.zuletzt=0;self.sperre=threading.RLock()
        self.nur_cpu=False;self.flux=flux.Flux()
        cl.wait_device=self.geraet;ki.platz=self.platz_text
    def platz_text(self,update):
        """Vor dem Start des eigenen Textmodells: Bild-KI und Atomic-Modell raus, sonst landet es halb im RAM."""
        if cl.free_memory()>=13000 and cl.memory_limits()[0]>=RAM_MIN:return
        update('Mache Speicher für die Text-KI frei …');self.schliessen()
        if (cl.free_memory()<13000 or cl.memory_limits()[0]<RAM_MIN) and self.e.get('atomic_entladen',True):atomic_entladen(self.ki)
    def geraet(self,modus,update,stop):
        for stufe in range(3):
            pruefe(stop)
            frei=cl.free_memory();ram,zusage=cl.memory_limits()
            if modus!='CPU' and frei>=9000 and zusage>=4 and (ram>=RAM_MIN or stufe==2):return False,frei      # darunter wird ausgelagert, dann dauert ein Bild 30 s statt 3 s
            if modus=='CPU':return True,frei
            if stufe==0:update('Mache Speicher für die Bilder frei …');self.ki.beenden()
            elif stufe==1 and self.e.get('atomic_entladen',True):atomic_entladen(self.ki)
            for _ in range(8):
                if cl.free_memory()>=9000 and cl.memory_limits()[0]>=RAM_MIN:break
                time.sleep(1)
        frei=cl.free_memory()
        return frei<1800,frei          # ComfyUI lagert ab etwa 2 GB selbst in den RAM aus
    def bereit(self):return cl.MODEL.is_file()
    def oeffnen(self,update,stop):
        if self.server and self.server[2].poll() is None:return self.server
        self.schliessen()
        try:cl.installation()
        except ValueError as ex:raise Wichtig('ComfyUI fehlt noch. Sag deinem KI-Assistenten „Richte das Studio ein“ oder installiere „Comfy Desktop“ von comfy.org. Danach auf „Nochmal“ klicken.') from ex
        if not cl.MODEL.is_file():raise Wichtig('Das Bildmodell SDXL Lightning fehlt noch (einmalig 6,9 GB von Hugging Face).')
        fehler=''
        for versuch in range(3):
            pruefe(stop)
            try:
                sitzung=cl.session('CPU' if self.nur_cpu or versuch==2 else 'Auto',lambda s:update('Bild-KI startet …'),stop or threading.Event())
                self.server=sitzung.__enter__();self.sitzung=sitzung;return self.server
            except InterruptedError as ex:raise Abbruch() from ex
            except (ValueError,OSError) as ex:
                fehler=str(ex);self.server=self.sitzung=None
                if self.e.get('atomic_entladen',True):atomic_entladen(self.ki)
                time.sleep(2)
        raise Wichtig('Die Bild-KI startet nicht, auch nicht im Sparmodus. Schließe andere Programme oder starte den PC neu. Details: '+fehler[-220:])
    def schliessen(self):
        with self.sperre:
            self.flux.beenden()
            s=self.sitzung;self.sitzung=self.server=None
            if s:
                try:s.__exit__(None,None,None)
                except Exception:pass
    def leerlauf(self):
        if (self.server or self.flux.laeuft()) and time.monotonic()-self.zuletzt>240 and self.sperre.acquire(blocking=False):
            try:self.schliessen()
            finally:self.sperre.release()
    def mit_flux(self):return self.e.get('bildmodell','auto') in('auto','flux') and self.flux.nutzbar()
    def bild(self,text,ziel,update,stop,einfach='',referenzen=()):
        if self.mit_flux():
            with self.sperre:
                for versuch in range(3):
                    try:
                        if not self.flux.laeuft():
                            if self.server:self.schliessen()
                            self.geraet('Auto',update,stop)
                        im=self.flux.bild(text,GROESSE,update,stop,secrets.randbits(31),referenzen if versuch<2 else ())
                        ziel.parent.mkdir(parents=True,exist_ok=True);im.save(ziel,format='JPEG',quality=94,subsampling=0);self.zuletzt=time.monotonic();return ziel
                    except (ValueError,OSError,KeyError,TypeError) as ex:
                        with (HOME/'Protokoll'/'Fehler.log').open('a',encoding='utf8') as f:f.write(time.strftime('\n[%d.%m. %H:%M] FLUX ')+repr(ex)[:500]+'\n')
                        self.flux.beenden();self.ki.beenden()
                        if self.e.get('atomic_entladen',True) and cl.memory_limits()[0]<RAM_MIN:atomic_entladen(self.ki)
                self.flux.kaputt=time.monotonic()+1800;self.flux.beenden();update('Wechsle auf ComfyUI …')
        return self.comfy(text,ziel,update,stop,einfach)
    def comfy(self,text,ziel,update,stop,einfach=''):
        """Ein Bild, mit neuem Startwert, Neustart und vereinfachtem Motiv als Reserve."""
        fehler=''
        with self.sperre:
            for versuch in range(4):
                pruefe(stop)
                try:
                    server=self.oeffnen(update,stop)
                    graph=cl.workflow(einfach if versuch==3 and einfach else text,secrets.randbits(48),*GROESSE)
                    im=cl.render(server,graph,stop or threading.Event())
                    ziel.parent.mkdir(parents=True,exist_ok=True)
                    tmp=ziel.with_name('.'+ziel.name);im.save(tmp,format='JPEG',quality=94,subsampling=0);tmp.replace(ziel)
                    self.zuletzt=time.monotonic();return ziel
                except InterruptedError as ex:raise Abbruch() from ex
                except Wichtig:raise
                except (ValueError,OSError,KeyError) as ex:
                    fehler=str(ex)
                    if versuch:self.schliessen()
                    update('Bild wird neu versucht …')
        raise ValueError('Bild ließ sich nicht erzeugen: '+fehler[:200])
def atomic_entladen(ki):
    """Beendet nur den Modellprozess von Atomic Chat (erkennbar an der .gguf-Datei in der Befehlszeile), nicht die App."""
    if os.name!='nt':return 0
    zeilen=[];n=0
    try:
        befehl="[Console]::OutputEncoding=[Text.Encoding]::UTF8; @(Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*.gguf*' -or $_.Name -like 'llama*' } | Select-Object ProcessId,ParentProcessId,Name,ExecutablePath,CommandLine) | ConvertTo-Json -Compress"
        r=subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',befehl],capture_output=True,timeout=45,creationflags=HIDDEN)
        roh=r.stdout.decode('utf8','replace').strip();liste=json.loads(roh) if roh else []
        zeilen.append(r.stderr.decode('utf8','replace')[:300])
        for x in liste if isinstance(liste,list) else [liste]:
            pfad=(str(x.get('ExecutablePath'))+' '+str(x.get('CommandLine'))).lower();pid=int(x['ProcessId'])
            zeilen.append(f"{pid} {x.get('Name')} {str(x.get('CommandLine'))[:600]}")
            if 'atomic chat' not in pfad or '.gguf' not in pfad or 'powershell' in str(x.get('Name')).lower() or (ki.proc and ki.proc.pid==pid) or pid==os.getpid():continue
            k=subprocess.run(['taskkill','/PID',str(pid),'/T','/F'],capture_output=True,timeout=20,creationflags=HIDDEN);n+=k.returncode==0
            zeilen.append('beendet: '+(k.stdout+k.stderr).decode('cp850','replace').strip()[:200])
        ki.atomic_kaputt=time.monotonic()+3600
    except (OSError,ValueError,KeyError,TypeError,subprocess.SubprocessError) as ex:zeilen.append('Fehler: '+repr(ex)[:300])
    try:
        g=subprocess.run(['nvidia-smi','--query-compute-apps=pid,process_name','--format=csv,noheader'],capture_output=True,timeout=8,creationflags=HIDDEN).stdout.decode(errors='replace')
        protokoll=HOME/'Protokoll';protokoll.mkdir(exist_ok=True)
        (protokoll/'Speicher.log').write_text(time.strftime('%d.%m. %H:%M:%S\n')+'\n'.join(zeilen)+f'\nfrei: {cl.free_memory()} MiB\n'+g,encoding='utf8')
    except (OSError,subprocess.SubprocessError):pass
    return n
# ---- Eigene Medien
def einbauen(quelle,ordner,name):
    """Prüft und normalisiert ein hochgeladenes Foto oder Video."""
    endung=Path(name).suffix.lower();ziel=ordner/('Eigen-'+uuid.uuid4().hex[:10]+(endung if endung in VIDEO else '.jpg'))
    ordner.mkdir(parents=True,exist_ok=True)
    if endung in VIDEO:
        from produktion import ff
        r=subprocess.run([ff(),'-v','error','-i',str(quelle),'-frames:v','1','-f','null','-'],capture_output=True,creationflags=HIDDEN)
        if r.returncode:raise ValueError('Dieses Video kann ich nicht lesen.')
        shutil.copyfile(quelle,ziel);return ziel.name
    try:
        with Image.open(quelle) as im:
            im=ImageOps.exif_transpose(im).convert('RGB');im.thumbnail((2400,2400));im.save(ziel,quality=94)
    except (OSError,ValueError,Image.DecompressionBombError) as ex:raise ValueError('Dieses Bild kann ich nicht lesen. Nimm JPG, PNG oder WEBP.') from ex
    return ziel.name
