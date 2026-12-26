"""Bildschnitt, Untertitel, Cover und Export."""
import math,random,re,shutil,subprocess,textwrap,time,uuid
from functools import lru_cache
from pathlib import Path
from PIL import Image,ImageChops,ImageDraw,ImageFilter,ImageFont,ImageOps
from produktion import ff,HIDDEN,EXPORT,run,HOME
from stile import STILE,ANT
from ki import pruefe
from bilder import VIDEO,rotanteil,markiert
import follow
B,H=1080,1920
SCHRIFT={'Anton':HOME/'Schriften/Anton-Regular.ttf','Montserrat ExtraBold':HOME/'Schriften/Montserrat-ExtraBold.ttf'}
@lru_cache(200)
def schrift(name,n):return ImageFont.truetype(str(SCHRIFT[name]),n)
def ease(u):u=max(0,min(1,u));return u*u*(3-2*u)
def laden(pfad):
    with Image.open(pfad) as im:
        im=ImageOps.exif_transpose(im).convert('RGB')
        return ImageOps.fit(im,(1188,2112),Image.Resampling.LANCZOS,centering=(.5,.42))
def ausschnitt(kam,u,sek,stufe,hand,i):
    """Kamerafahrt als Bildausschnitt, weich auf Bruchteile von Pixeln."""
    e=ease(u);z=1.04;x=y=0.
    if kam=='ran':z=1.03+.13*e
    elif kam=='weg':z=1.17-.13*e
    elif kam in('links','rechts'):z=1.13;x=(.9 if kam=='rechts' else -.9)*(2*e-1)
    elif kam=='hoch':z=1.13;y=.9*(1-2*e)
    else:z=1.03+.035*e
    if stufe:z*=1.30;y-=.28                          # harter Schnitt näher ans Gesicht
    z*=1+.05*math.exp(-sek*13)                        # kleiner Ruck direkt nach dem Schnitt
    if hand:
        z=max(z,1.09);t=sek+i*3.7
        x+=.13*math.sin(t*1.9)+.06*math.sin(t*4.3+1);y+=.12*math.sin(t*1.6+2)+.05*math.sin(t*5.1)
    return z,max(-1,min(1,x)),max(-1,min(1,y))
def rahmen(im,z,x,y):
    w,h=im.size;bw,bh=w/z,h/z;l=(w-bw)/2*(1+x);t=(h-bh)/2*(1+y)
    return im.resize((B,H),Image.Resampling.BILINEAR,box=(l,t,l+bw,t+bh))
def clip(pfad,fps,laenge):
    halten=Path(pfad).name.startswith(('Blender-','Sprech-'))      # Animationen nicht von vorn beginnen lassen
    dehnen='';fahrt=False
    if Path(pfad).name.startswith('Clip-'):      # Wan-Clip genau auf die Satzlänge ziehen statt neu anfangen
        halten=True;r=subprocess.run([ff(),'-i',str(pfad)],stderr=subprocess.PIPE,stdin=subprocess.DEVNULL,creationflags=HIDDEN).stderr.decode('utf8','replace')
        if m:=re.search(r'Duration: (\d+):(\d+):([\d.]+)',r):
            d=int(m[1])*3600+int(m[2])*60+float(m[3])
            fahrt=laenge-d*1.7>.15
            dehnen=f'setpts={max(1.,min(1.7,(laenge+.05)/max(.1,d))):.4f}*PTS,'
    cmd=[ff(),'-loglevel','error',*([] if halten else ['-stream_loop','-1']),'-i',str(pfad),'-t',f'{laenge+1:.2f}','-an','-vf',f'{dehnen}fps={fps},scale={B}:{H}:force_original_aspect_ratio=increase,crop={B}:{H}','-pix_fmt','rgb24','-f','rawvideo','-']
    proc=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,creationflags=HIDDEN);n=B*H*3;alt=None
    try:
        j=0
        ende=False
        while True:
            if not ende:
                d=proc.stdout.read(n)
                if len(d)==n:alt=d
                elif alt is None:raise ValueError('Clip nicht lesbar: '+Path(pfad).name)
                else:ende=True
            if fahrt:
                # Bereits vor dem Ende der kurzen Wan-Aufnahme weich näher fahren.
                u=j/max(1,round(laenge*fps)-1)
                yield rahmen(Image.frombytes('RGB',(B,H),alt),1+.105*ease(u),0,-.24).tobytes()
            else:yield alt
            j+=1
    finally:proc.kill();proc.stdout.close();proc.wait()
def zeit(t):
    n=max(0,round(t*100));return f'{n//360000}:{n//6000%60:02d}:{n//100%60:02d}.{n%100:02d}'
def srtzeit(t):
    n=max(0,round(t*1000));return f'{n//3600000:02d}:{n//60000%60:02d}:{n//1000%60:02d},{n%1000:03d}'
def bgr(f):return f'&H00{f[4:6]}{f[2:4]}{f[0:2]}&'
def _jahre():
    einer='null eins zwei drei vier fünf sechs sieben acht neun zehn elf zwölf dreizehn vierzehn fünfzehn sechzehn siebzehn achtzehn neunzehn'.split()
    zahlen=einer[:]
    for zehn in 'zwanzig dreißig vierzig fünfzig sechzig siebzig achtzig neunzig'.split():
        zahlen.extend([zehn]+[('ein' if i==1 else einer[i])+'und'+zehn for i in range(1,10)])
    return {einer[h]+'hundert'+(wort if n else ''):str(h*100+n)
            for h in range(11,20) for n,wort in enumerate(zahlen)}

_JAHRE=_jahre()
def kurzjahr(wort):
    return re.sub(r'\b\w+hundert\w*\b',lambda m:_JAHRE.get(m[0].lower(),m[0]),wort,flags=re.I)

def untertitel(p,out,grenzen):
    c=STILE[p['stil']]['captions'];stumm=STILE[p['stil']]['art']=='stumm';ev=[];srt=[]
    for s,a,b in zip(p['szenen'],grenzen,grenzen[1:]):
        w=re.sub(r'[\\{}\x00-\x1f]',' ',s['text']).split()
        if not w:continue
        if c['gross']:w=[x.upper() for x in w]
        f=schrift(c['schrift'],c['groesse']);gruppen=[];g=[]
        for x in w:
            zuviel=f.getlength(' '.join(g+[x]).replace('*',''))>(930 if c['woerter']<6 else 1500)
            if g and (len(g)>=c['woerter'] or zuviel or (g[-1][-1] in '.!?…' and c['woerter']<6)):gruppen.append(g);g=[]
            g.append(x)
        gruppen.append(g)
        # Kurze Restwörter nicht für wenige Frames allein einblenden.
        if len(gruppen)>1 and len(gruppen[-1])==1 and len(gruppen[-2])>=3:
            vorher=gruppen[-2]
            if vorher[-1][-1] not in '.!?' and f.getlength(vorher[-1]+' '+g[0])<=930:
                g.insert(0,vorher.pop())
        gew=[sum(len(x)+2 for x in q)+(4 if q[-1][-1] in '.,!?;:…' else 0) for q in gruppen];t=a+(.5 if stumm else 0)
        for q,k in zip(gruppen,gew):
            ende=b-.2 if stumm else t+(b-a)*k/sum(gew)
            # Timing nach der gesprochenen Länge, nur die Anzeige kürzen.
            q=[kurzjahr(x) for x in q]
            text=' '.join(q);zeilen=[text]
            if f.getlength(text.replace('*',''))>930:
                m=min(range(1,len(q)),key=lambda i:abs(len(' '.join(q[:i]))-len(text)/2)) if len(q)>1 else 0
                zeilen=[' '.join(q[:m]),' '.join(q[m:])] if m else [text]
            breit=max(f.getlength(z.replace('*','')) for z in zeilen);gr=min(c['groesse'],int(c['groesse']*940/max(1,breit)))
            # *Schlüsselwort* wird farbig
            if c['akzent']:zeilen=[re.sub(r'\*([^*]+)\*',lambda m:r'{\c'+bgr(c['akzent'])+'}'+m[1]+r'{\c'+bgr(c['farbe'])+'}',z) for z in zeilen]
            zeilen=[z.replace('*','') for z in zeilen]
            fx=r'\fad(200,200)' if stumm else r'\fscx86\fscy86\t(0,80,\fscx100\fscy100)'
            ev.append(f"Dialogue: 0,{zeit(t)},{zeit(ende)},Haupt,,0,0,0,,{{\\an5\\pos(540,{round(H*c['y'])})\\fs{gr}{fx}}}"+r'\N'.join(zeilen))
            srt.append(f"{len(srt)+1}\n{srtzeit(t)} --> {srtzeit(ende)}\n{text.replace('*','')}\n");t=ende
    kopf=f"""[Script Info]
ScriptType: v4.00+
PlayResX: {B}
PlayResY: {H}
ScaledBorderAndShadow: yes
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Haupt,{c['schrift']},{c['groesse']},{bgr(c['farbe'])},{bgr(c['farbe'])},&H00120E0A,&H80000000,0,0,0,0,100,100,0,0,1,{7 if c['groesse']>70 else 5},3,5,40,40,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    (out/'Untertitel.ass').write_text(kopf+'\n'.join(ev)+'\n',encoding='utf-8-sig')
    (out/'Untertitel.srt').write_text('\n'.join(srt),encoding='utf-8-sig')
def gesicht(p,ordner):
    """Ersatz fürs Profilbild: das Bild der Hauptfigur oder das erste Szenenbild."""
    for n in [f.get('ref') for f in p['figuren']]+[s['datei'] for s in p['szenen']]:
        f=ordner/n if n else None
        if not f or not f.is_file():continue
        try:
            if f.suffix.lower() in VIDEO:
                g=clip(f,4,2)
                try:return Image.frombytes('RGB',(B,H),next(g)).crop((190,380,890,1080))
                finally:g.close()
            return laden(f)
        except (OSError,ValueError):continue
    return Image.new('RGB',(400,400),STILE[p['stil']]['farbe'])
def cover(p,ordner):
    st=STILE[p['stil']];quelle=ordner/p['cover_datei'] if p.get('cover_datei') else None
    if not quelle or not quelle.is_file():
        quelle=next((ordner/s['datei'] for s in p['szenen'] if s['datei'] and (ordner/s['datei']).is_file()),None)
    if quelle and quelle.suffix.lower() in VIDEO:
        g=clip(quelle,4,2)
        try:next(g);im=Image.frombytes('RGB',(B,H),next(g))
        finally:g.close()
    elif quelle:im=rahmen(laden(quelle),1.02,0,0)
    else:im=Image.new('RGB',(B,H),'#15171d')
    horror=st['cover']=='horror';oben=horror
    verlauf=Image.new('L',(1,H));verlauf.putdata([int(215*max(0,((1-y/H) if oben else y/H)-.5)/.5) for y in range(H)])
    im=Image.composite(Image.new('RGB',(B,H),(6,6,12)),im,verlauf.resize((B,H)))
    zeilen=textwrap.wrap((p['cover'] or p['titel']).upper(),12,break_long_words=False)[:3] or ['']
    d=ImageDraw.Draw(im);fonts=[]
    for z in zeilen:
        n=300 if len(zeilen)<3 else 230
        while n>60 and d.textlength(z,font=schrift(ANT,n))>B-130:n-=6
        fonts.append(schrift(ANT,n))
    hoehen=[f.size*1.14 for f in fonts];y=150 if oben else H-250-sum(hoehen)
    for k,(z,f,h) in enumerate(zip(zeilen,fonts,hoehen)):
        letzte=k==len(zeilen)-1
        farbe={'gold':'#FFD34A','weiss':'#FFFFFF' if not letzte or len(zeilen)==1 else st['farbe'],'horror':'#E2221C' if letzte else '#F5F5F5'}[st['cover']]
        m=Image.new('L',(B,H),0);ImageDraw.Draw(m).text((B/2,y+h/2),z,font=f,fill=255,anchor='mm')
        if horror:
            m=m.rotate(-2.4,center=(B/2,y+h/2),resample=Image.Resampling.BICUBIC)
        schatten=m.resize((B//4,H//4)).filter(ImageFilter.GaussianBlur(7)).resize((B,H)).point(lambda v:min(255,v*2))
        im.paste((0,0,0),(0,0),schatten);im.paste((10,10,12),(0,0),m.filter(ImageFilter.MaxFilter(13)))
        if horror:
            r=random.Random(k+3);loch=Image.new('L',(B,H),0);q=ImageDraw.Draw(loch)
            for _ in range(2400):
                a,b=r.randrange(B),r.randrange(int(y),int(y+h));s=r.choice([1,1,2,2,3]);q.ellipse([a-s,b-s,a+s,b+s],fill=255)
            for _ in range(60):
                a,b=r.randrange(B),r.randrange(int(y),int(y+h));q.line([a,b,a+r.randint(-110,110),b+r.randint(-8,8)],fill=255,width=r.choice([1,2]))
            m=ImageChops.subtract(m,loch)
        im.paste(farbe,(0,0),m);y+=h
    return im
def rechne(p,ordner,out,grenzen,update,stop,fps=30,fortschritt=lambda x:None):
    st=STILE[p['stil']]
    vf=','.join(x for x in (st.get('filter',''),'ass=Untertitel.ass:fontsdir=Schriften') if x)
    (out/'Schriften').mkdir(exist_ok=True)
    for f in SCHRIFT.values():shutil.copyfile(f,out/'Schriften'/f.name)
    cmd=[ff(),'-y','-loglevel','error','-f','rawvideo','-s',f'{B}x{H}','-pix_fmt','rgb24','-r',str(fps),'-i','-','-i','Ton.wav','-vf',vf,'-c:v','libx264','-preset','veryfast','-crf','18','-pix_fmt','yuv420p','-c:a','aac','-b:a','192k','-shortest','-movflags','+faststart','Film.mp4']
    log=out/'Render.log';gesamt=round(grenzen[-1]*fps);fertig=0
    with log.open('wb') as err:
        proc=subprocess.Popen(cmd,cwd=out,stdin=subprocess.PIPE,stderr=err,creationflags=HIDDEN)
        try:
            for i,(s,a,b) in enumerate(zip(p['szenen'],grenzen,grenzen[1:])):
                n=round(b*fps)-round(a*fps);pfad=ordner/s['datei'];sek=max(.01,b-a)
                film=clip(pfad,fps,sek) if pfad.suffix.lower() in VIDEO else None
                im=None if film else laden(pfad);teilung=sek>3.3 and not film and not s.get('cta');knopf=None
                if s.get('cta'):
                    figur=pfad.name.startswith('Blender-') and p['stil']=='blocky'      # Block-Figur tippt selbst, sonst kommt eine gezeichnete Hand
                    knopf=follow.Knopf(s,gesicht(p,ordner),st['captions']['y'],(775,808) if figur else None,not figur)
                try:
                    for j in range(n):
                        if j%15==0:pruefe(stop);fortschritt(fertig/max(1,gesamt))
                        if film and not knopf:proc.stdin.write(next(film))
                        elif film:proc.stdin.write(knopf.male(Image.frombytes('RGB',(B,H),next(film)),j/fps).tobytes())
                        else:
                            u=j/max(1,n-1);stufe=teilung and u>=.55;lokal=(j-math.ceil(.55*(n-1)))/fps if stufe else j/fps
                            v=(u-.55)/.45 if stufe else u/.55 if teilung else u
                            bild=rahmen(im,*ausschnitt(s['kamera'],v,lokal,stufe,st.get('kamera')=='hand',i))
                            proc.stdin.write((knopf.male(bild,j/fps) if knopf else bild).tobytes())
                        fertig+=1
                finally:
                    if film:film.close()
            proc.stdin.close()
            if proc.wait(timeout=240):raise BrokenPipeError()
        except (BrokenPipeError,OSError) as ex:
            proc.kill();proc.wait();raise ValueError('Videoexport fehlgeschlagen. '+log.read_text(errors='replace')[-300:]) from ex
        finally:
            if proc.poll() is None:proc.kill();proc.wait()
    run('-xerror','-i',out/'Film.mp4','-map','0:v:0','-map','0:a:0','-f','null','-')
    try:return sichtprobe(p,out,grenzen,fps)
    except (OSError,ValueError,subprocess.TimeoutExpired):
        p['pruefung']={'fehler':'Sichtprobe fehlgeschlagen. Bitte den Export prüfen.'}
        return p['pruefung']['fehler']

def stimmprobe(p,out,grenzen):
    """Prüft die Stimme vor der Musik. Pausen nur melden, nie automatisch wegschneiden."""
    import wave
    warn=[[] for _ in p['szenen']]
    if STILE[p['stil']]['art']=='stumm':return warn
    try:
        with wave.open(str(out/'Stimme.wav'),'rb') as w:
            if w.getsampwidth()!=2 or w.getnchannels()!=1:raise ValueError()
            hz=w.getframerate()
            for s,a,b,zeile in zip(p['szenen'],grenzen,grenzen[1:],warn):
                if not s.get('text','').strip():continue
                start=round(a*hz)
                w.setpos(min(start,w.getnframes()))
                daten=memoryview(w.readframes(round(b*hz)-start)).cast('h')
                block=max(1,hz//20)
                spitzen=[max(map(abs,daten[i:i+block])) for i in range(0,len(daten),block)]
                if max(spitzen,default=0)<330:
                    zeile.append('Stimme fehlt oder ist sehr leise')
                    continue
                pause=rekord=0
                for wert in spitzen:
                    pause=pause+1 if wert<185 else 0
                    rekord=max(rekord,pause)
                if rekord>=30:zeile.append(f'Sprechpause ca. {rekord/20:.1f} s')
                if len(daten)<(b-a-.2)*hz:zeile.append('Sprachspur endet vor der Szene')
    except (OSError,wave.Error,EOFError,ValueError):
        warn[0].append('Sprachspur nicht prüfbar')
    return warn

def materialprobe(pfad,dauer):
    """Prüft die Quelle ohne Schrift oder Musik. Nur eindeutige Mängel lösen eine Reparatur aus."""
    if pfad.suffix.lower() not in VIDEO:
        with Image.open(pfad) as im:
            im.thumbnail((96,160))
            frames=[im.convert('L')]
    else:
        cmd=[ff(),'-v','error','-xerror','-i',str(pfad),'-an','-t',str(min(60,dauer)),
             '-vf','fps=5,scale=96:160','-pix_fmt','gray','-f','rawvideo','-']
        r=subprocess.run(cmd,capture_output=True,timeout=60,creationflags=HIDDEN)
        n=96*160
        if r.returncode or not r.stdout or len(r.stdout)%n:return 'Clip nicht lesbar'
        frames=[Image.frombytes('L',(96,160),r.stdout[i:i+n]) for i in range(0,len(r.stdout),n)]
    if all(im.getextrema()[1]<12 for im in frames):return 'Bild durchgehend schwarz'
    if pfad.name.startswith(('Sprech-','Blender-')) and dauer>=1 and len(frames)/5<dauer-.65:
        return 'Clip endet zu früh'
    if len(frames)>=6 and all(not ImageChops.difference(frames[0],im).getbbox() for im in frames[1:]):
        return 'Clip vollständig eingefroren'
    return ''

def fund(i,zeit,text):
    return dict(szene=i+1,zeit=round(zeit,3),text=text)

def sichtprobe(p,out,grenzen,fps):
    """Drei Stichproben je Szene aus dem fertig kodierten Bild einschließlich Untertiteln."""
    stellen=[]
    for a,b in zip(grenzen,grenzen[1:]):
        start=round(a*fps);n=max(1,round(b*fps)-start)
        stellen.append([start+int(n*t) for t in (.15,.5,.85)])
    nummern=sorted({n for sz in stellen for n in sz})
    auswahl='+'.join(f'eq(n\\,{n})' for n in nummern)
    cmd=[ff(),'-v','error','-i',str(out/'Film.mp4'),'-an','-vf',f'select={auswahl},scale=180:320','-fps_mode','passthrough','-pix_fmt','rgb24','-f','rawvideo','-']
    r=subprocess.run(cmd,capture_output=True,creationflags=HIDDEN,timeout=150)
    size=180*320*3
    if r.returncode or len(r.stdout)!=len(nummern)*size:raise ValueError('Bildprobe unvollständig')
    frames={n:Image.frombytes('RGB',(180,320),r.stdout[i*size:(i+1)*size]) for i,n in enumerate(nummern)}
    tonwarnungen=stimmprobe(p,out,grenzen)
    meldungen=[]
    berichtsdaten=p.setdefault('pruefung',{})
    funde=berichtsdaten['offen']=[]
    for off in range(0,len(stellen),5):
        hoehe=416
        seite=Image.new('RGB',(588,hoehe*min(5,len(stellen)-off)+16),'#10151f')
        d=ImageDraw.Draw(seite)
        for i,ids in enumerate(stellen[off:off+5],off):
            s=p['szenen'][i];y=(i-off)*hoehe+14
            bilder=[frames[n] for n in ids]
            for j,im in enumerate(bilder):seite.paste(im,(16+j*188,y+33))
            warn=tonwarnungen[i]
            warn.extend(x['text'] for x in berichtsdaten.get('material',[]) if x['szene']==i+1)
            meldung=s.get('bildwarnung') or {}
            if meldung.get('datei')==s['datei'] and meldung.get('grund'):warn.append(meldung['grund'])
            if any(im.crop((0,0,180,165)).convert('L').getextrema()[1]<12 and im.crop((0,265,180,320)).convert('L').getextrema()[1]<12 for im in bilder):warn.append('schwarzes Bild')
            if markiert(p,s) and max(map(rotanteil,bilder))<.005:warn.append('Rotmarkierung kaum sichtbar')
            if STILE[p['stil']]['art']=='dialog' and not s.get('eigen') and not s['datei'].startswith('Sprech-'):
                warn.append('kein tongeführter Sprechclip')
            ausschnitt=[im.crop((0,0,180,185)).convert('L') for im in bilder]
            if all(sum(j*k for j,k in enumerate(ImageChops.difference(a,b).histogram()))<180*185*1.5 for a,b in zip(ausschnitt,ausschnitt[1:])):
                warn.append('kaum Bewegung oben')
            if warn:funde.append(fund(i,grenzen[i],', '.join(warn)))
            if warn:meldungen.append(f"Szene {i+1} ({grenzen[i]:.2f} s) – "+', '.join(warn))
            d.text((16,y),f"Szene {i+1:02}   /   {grenzen[i]:.2f} – {grenzen[i+1]:.2f} s",font=schrift('Montserrat ExtraBold',18),fill='#f3f6fd')
            if warn:d.text((390,y),'BITTE PRÜFEN',font=schrift('Montserrat ExtraBold',16),fill='#ffb665')
            text=textwrap.shorten(s.get('text') or s.get('bild') or '–',width=100,placeholder='…')
            d.multiline_text((16,y+363),textwrap.fill(text,51,max_lines=2,placeholder='…'),font=schrift('Montserrat ExtraBold',15),fill='#dce6f6')
        seite.save(out/f'Sichtprobe-{off//5+1:02}.jpg',quality=90)
    bericht=['Sichtprobe · drei Bilder pro Szene','Bitte Figuren, Requisiten und Lippen mit Ton prüfen. Die Stichproben erkennen weder Identitäten noch Lippensynchronität.','']
    for x in berichtsdaten.get('behoben',[]):
        bericht.append(f"Automatisch korrigiert · Szene {x['szene']} – {x['text']}")
    (out/'Pruefung.txt').write_text('\n'.join(bericht+(meldungen or ['Keine technischen Auffälligkeiten in den Stichproben.'])),encoding='utf-8-sig')
    return f'{len(meldungen)} Szene(n) prüfen. Siehe Projekt/Pruefung.txt' if meldungen else ''

def ordnername(p):
    return re.sub(r'[<>:"/\\|?*\x00-\x1f]','',p['titel']).strip(' .')[:60] or 'Short'
def ablegen(p,out,ordner,wurzel=None):
    """Legt den fertigen Export atomar in einen eigenen, beschrifteten Ordner."""
    wurzel=wurzel or EXPORT;wurzel.mkdir(parents=True,exist_ok=True)
    ziel=wurzel/(time.strftime('%Y-%m-%d ')+ordnername(p)+' - '+uuid.uuid4().hex[:4])
    tmp=wurzel/('.'+uuid.uuid4().hex);projekt=tmp/'Projekt';(projekt/'Bilder').mkdir(parents=True)
    try:
        shutil.move(out/'Film.mp4',tmp/'Final.mp4');cover(p,ordner).save(tmp/'Thumbnail.png')
        for k,n in (('titel','YouTube-Titel.txt'),('youtube','YouTube-Beschreibung.txt'),('tiktok','TikTok.txt')):(tmp/n).write_text(p[k],encoding='utf8')
        (projekt/'Skript.txt').write_text('\n'.join(s['text'] for s in p['szenen']),encoding='utf8')
        for pfad in out.glob('Sichtprobe-*.jpg'):shutil.copy2(pfad,projekt/pfad.name)
        for n in ('Stimme.wav','Ton.wav','Untertitel.srt','Pruefung.txt'):
            if (out/n).is_file():shutil.copy2(out/n,projekt/n)
        for i,s in enumerate(p['szenen'],1):shutil.copy2(ordner/s['datei'],projekt/'Bilder'/f"Szene {i:02}{Path(s['datei']).suffix}")
        tmp.rename(ziel)
    finally:
        if tmp.exists():shutil.rmtree(tmp,ignore_errors=True)
    return ziel
