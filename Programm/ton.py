"""Stimme, Musik und Mischung."""
import array,hashlib,math,os,random,re,subprocess,threading,time,uuid,wave
from pathlib import Path
import sprecher
from produktion import run,ff,HIDDEN,HOME
from lokal import engine
from stimmproben import PROFILES
from stile import STILE
from ki import pruefe
import comfy_lokal as cl
STIMMEN=HOME/'Stimmen'
SPIEL=' Expressive natural acting in a dramatic dialogue, real emotions, the same voice in every sentence.'
def dauer(p):
    with wave.open(str(p)) as w:return w.getnframes()/w.getframerate()
def cuda():
    alle=list((HOME/'engine-cuda').rglob('audiocpp_cli.exe'))
    return str(max(alle,key=lambda p:p.stat().st_mtime)) if alle else ''
_cuda_kaputt=False
def sprich(text,stil,update,stop,solo=False):
    """Eine Aufnahme mit Zwischenspeicher. Grafikkarte zuerst, dann Prozessor, bei Aussetzern neuer Startwert."""
    global _cuda_kaputt
    STIMMEN.mkdir(exist_ok=True);n=len(text.split())
    datei=STIMMEN/('Neu-'+hashlib.sha256((stil+'\n'+text).encode()).hexdigest()+'.wav')
    if datei.exists():return datei
    grund=''
    for seed in (728,41,1207,99):
        for geraet in (['cuda'] if cuda() and not _cuda_kaputt and cl.free_memory()>4200 else [])+['cpu']:
            pruefe(stop);tmp=STIMMEN/(uuid.uuid4().hex+'.wav')
            befehl=[cuda() if geraet=='cuda' else engine(),'--task','vdes','--family','qwen3_tts','--model',str(HOME/'qwen.gguf'),'--backend',geraet,'--threads',str(max(2,min(7,(os.cpu_count() or 4)-1))),
                '--language','de','--seed',str(seed),'--instruct',stil,'--text',text,'--max-tokens',str(max(160,n*9+60)),'--out',str(tmp)]
            try:
                proc=subprocess.Popen(befehl,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,creationflags=HIDDEN)
                meldung=[];leser=threading.Thread(target=lambda:meldung.append(proc.stderr.read()),daemon=True);leser.start()
                start=time.monotonic()
                while proc.poll() is None:
                    pruefe(stop)
                    if time.monotonic()-start>max(240,n*14):proc.kill();break
                    try:proc.wait(.3)
                    except subprocess.TimeoutExpired:pass
                proc.wait();leser.join(3)
                if proc.returncode==0 and tmp.exists():
                    d=dauer(tmp)
                    if max(.25,n/5.2)<=d<=max(4,n/1.05+2.5):tmp.replace(datei);return datei
                    grund=f'Aufnahme {d:.1f} s für {n} Wörter'
                else:
                    grund=(meldung[0] if meldung else b'').decode(errors='replace')[-160:]
                    if geraet=='cuda':_cuda_kaputt=True
            except (OSError,EOFError,wave.Error) as ex:
                grund=str(ex)
                if geraet=='cuda':_cuda_kaputt=True
            finally:
                if proc.poll() is None:proc.kill();proc.wait()
                tmp.unlink(missing_ok=True)
    raise ValueError('Die Stimme konnte nicht aufgenommen werden. '+grund)
RAUSCH='highpass=f=70,afftdn=nr=10:nf=-42'
ENDEN='silenceremove=start_periods=1:start_threshold=-46dB:start_silence=0.04,areverse,silenceremove=start_periods=1:start_threshold=-46dB:start_silence=0.12,areverse'
def rein(t):
    t=t.replace('*','').strip()
    return t if t.endswith(('.','!','?','…')) else t+'.'
def tempo(p,roh):
    """Stimmen bleiben natürlich. Nur bei fester Wunschdauer minimal anpassen."""
    if not str(p['dauer']).isdigit():return 1.
    return max(.95,min(1.12,roh/int(p['dauer'])))
def aufnehmen(p,out,update,stop):
    """Schreibt Stimme.wav und liefert die Szenengrenzen."""
    st=STILE[p['stil']];ziel=out/'Stimme.wav';sz=p['szenen']
    if st['art']=='stumm':
        grenzen=[0.]
        ges=int(p['dauer']) if str(p['dauer']).isdigit() else st['takt']*len(sz)
        for _ in sz:grenzen.append(round(grenzen[-1]+max(2.,min(7.,ges/len(sz))),3))
        return grenzen
    if st['art']=='erzaehler':
        update('Stimme wird aufgenommen …')
        try:
            take=sprich(' '.join(rein(s['text']) for s in sz),PROFILES.get(p['stimme'],PROFILES['Jonas · neugierig']),update,stop,True)
            roh=dauer(take)
            run('-i',take,'-af',f'{RAUSCH},{ENDEN},atempo={tempo(p,roh):.4f},loudnorm=I=-15:TP=-2:LRA=9','-ar',48000,'-ac',1,'-c:a','pcm_s16le',ziel)
            return grenzen_finden([s['text'] for s in sz],ziel)
        except ValueError:update('Stimme wird Satz für Satz aufgenommen …')
    teile=[];stil_von=lambda s:PROFILES.get(next((f.get('stimme') for f in p['figuren'] if f['rolle']==s['rolle']),'') if st['art']=='dialog' else p['stimme'],PROFILES['Jonas · neugierig'])+(SPIEL if st['art']=='dialog' else '')
    fertig={}
    if st['art']=='dialog':          # Alle Zeilen einer Rolle am Stück aufnehmen, damit die Stimme nie wechselt
        for r in dict.fromkeys(s['rolle'] for s in sz):
            nr=[i for i,s in enumerate(sz) if s['rolle']==r]
            if len(nr)<2:continue
            name=next((f['name'] for f in p['figuren'] if f['rolle']==r),r);update(f'{name} wird aufgenommen …')
            try:fertig.update(zip(nr,rolle_schneiden([rein(sz[i]['text']) for i in nr],stil_von(sz[nr[0]]),out,r,update,stop)))
            except ValueError:update(f'{name}: Aufnahme Satz für Satz …')
    for i,s in enumerate(sz):
        pruefe(stop);update(f'Stimme {i+1} von {len(sz)}')
        src=fertig.get(i) or sprich(rein(s['text']),stil_von(s),update,stop);t=out/f'Satz-{i+1:02}.wav'
        run('-i',src,'-af',f'{RAUSCH},{ENDEN},loudnorm=I=-15:TP=-2:LRA=9','-ar',48000,'-ac',1,'-c:a','pcm_s16le',t);teile.append(t)
    f=tempo(p,sum(map(dauer,teile))+.12*len(teile));grenzen=[0.]
    with wave.open(str(ziel),'wb') as w:
        w.setparams((1,2,48000,0,'NONE','NONE'))
        for t,s in zip(teile,sz):
            stille=.1+min(1.5,max(0.,float(s.get('pause') or 0)))         # Pause vor der Pointe
            if f!=1:
                run('-i',t,'-af',f'atempo={f:.4f}',out/'Tempo.wav');t=out/'Tempo.wav'
            with wave.open(str(t)) as r:w.writeframes(r.readframes(r.getnframes()))
            w.writeframes(bytes(2*round(48000*stille)));grenzen.append(grenzen[-1]+dauer(t)+stille)
    return grenzen
def rolle_schneiden(texte,stil,out,rolle,update,stop):
    take=sprich('\n\n'.join(texte),stil,update,stop,True);roh=out/f'Rolle-{rolle}.wav'
    run('-i',take,'-ar',48000,'-ac',1,'-c:a','pcm_s16le',roh);g=grenzen_finden(texte,roh,True);dateien=[]
    with wave.open(str(roh)) as w:
        for k,(a,b) in enumerate(zip(g,g[1:])):
            t=out/f'Rolle-{rolle}-{k+1:02}.wav'
            with wave.open(str(t),'wb') as z:z.setparams(w.getparams());w.setpos(round(a*48000));z.writeframes(w.readframes(round(b*48000)-round(a*48000)))
            dateien.append(t)
    return dateien
def grenzen_finden(texte,datei,streng=False):
    ges=dauer(datei)
    info=subprocess.run([ff(),'-i',str(datei),'-af','silencedetect=n=-36dB:d=0.10','-f','null','-'],stderr=subprocess.PIPE,creationflags=HIDDEN).stderr.decode('utf8','replace')
    stille=[(float(a),float(b)) for a,b in re.findall(r'silence_start: ([\d.]+).*?silence_end: ([\d.]+)',info,re.S)]
    g=sprecher.cuts(texte,stille,ges)
    if not g and streng:raise ValueError('Satzgrenzen unklar.')
    if not g:
        gewicht=[max(5,len(t)) for t in texte];g=[0.]
        for k in range(1,len(texte)):
            soll=ges*sum(gewicht[:k])/sum(gewicht)
            nah=[(a+b)/2 for a,b in stille if abs((a+b)/2-soll)<.6 and (a+b)/2>g[-1]+.4]
            g.append(max(g[-1]+.3,min(nah,key=lambda x:abs(x-soll)) if nah else soll))
        g.append(ges)
        if any(b-a<.2 for a,b in zip(g,g[1:])):
            g=[ges*sum(gewicht[:k])/sum(gewicht) for k in range(len(texte)+1)]
    return g
# ---- Musik: ruhige, selbst erzeugte Loops, einmal berechnet und dann gespeichert
def musik(art):
    datei=HOME/'Musik'/(art+'.wav')
    eigene=[x for e in ('*.mp3','*.wav','*.m4a','*.ogg') for x in (HOME/'Musik'/'Eigene').glob(e)]
    if eigene:return random.choice(eigene)
    if datei.exists():return datei
    sr=24000;rng=random.Random(5)
    akk={'leicht':([(261.6,329.6,392),(220,261.6,329.6),(174.6,220,261.6),(196,246.9,293.7)],.5,'zupf'),'spannend':([(110,130.8,164.8),(110,130.8,174.6),(98,123.5,146.8),(103.8,130.8,155.6)],.46,'puls'),
         'episch':([(146.8,174.6,220),(116.5,146.8,174.6),(130.8,164.8,196),(110,138.6,164.8)],.6,'flaeche'),'grusel':([(55,82.4,87.3),(51.9,77.8,82.4),(55,82.4,92.5),(49,73.4,77.8)],1.2,'drohne'),
         'warm':([(196,246.9,293.7),(164.8,196,246.9),(130.8,164.8,196),(146.8,185,220)],.75,'klavier')}[art]
    akkorde,schlag,form=akk;takt=schlag*8;laenge=int(takt*4*sr);spur=array.array('f',bytes(4*laenge))
    def ton(t,d,f,v,anschlag=.01,ab=3.,ober=.25,vib=0.):
        a=int(t*sr);n=int(d*sr);w=math.tau*f/sr
        for i in range(n):
            u=i/n;h=min(1,i/(anschlag*sr))*(1-u)**ab
            x=w*i+vib*math.sin(5*math.tau*i/sr)
            spur[(a+i)%laenge]+=v*h*(math.sin(x)+ober*math.sin(2*x)+ober*.4*math.sin(3*x))
    def klick(t,d,v):
        a=int(t*sr);n=int(d*sr);alt=0
        for i in range(n):
            x=rng.uniform(-1,1);spur[(a+i)%laenge]+=v*(x-alt)*(1-i/n)**3;alt=x
    for k,ak in enumerate(akkorde):
        t0=k*takt
        if form=='zupf':
            for j,q in enumerate([0,1,2,1,0,2,1,2]):ton(t0+j*schlag,.42,ak[q]*(2 if j in(3,6) else 1),.11)
            for j in (0,4):ton(t0+j*schlag,.5,ak[0]/2,.16,ab=2)
            for j in (2,6):klick(t0+j*schlag,.06,.05)
        elif form=='puls':
            for j in range(16):ton(t0+j*schlag/2,.2,ak[0]/(1 if j%8 else 2),.10,ab=2.2,ober=.5)
            for q in ak:ton(t0,takt,q,.028,anschlag=1.2,ab=.8)
            for j in (4,):klick(t0+j*schlag,.09,.05)
        elif form=='flaeche':
            for q in (ak[0]/2,*ak):ton(t0,takt*1.15,q,.05,anschlag=.9,ab=.9,vib=.12)
            for j,q in enumerate([2,1,2,0]):ton(t0+j*2*schlag,1.1,ak[q]*2,.05)
            ton(t0,.7,55,.22,ab=3)
        elif form=='drohne':
            for q in ak:ton(t0,takt*1.2,q,.075,anschlag=2.2,ab=.7,ober=.4,vib=.35)
            ton(t0+takt*.62,2.2,ak[2]*8,.016,anschlag=.6,ab=2,vib=.5)
        else:
            for j,q in enumerate([0,2,1,2,0,2,1,2]):ton(t0+j*schlag,1.5,ak[q]*(2 if j%2 else 1),.09,ab=3.4)
            ton(t0,takt,ak[0]/2,.07,anschlag=.02,ab=1.8)
    spitze=max(map(abs,spur)) or 1;datei.parent.mkdir(exist_ok=True);tmp=datei.with_suffix('.tmp')
    with wave.open(str(tmp),'wb') as w:
        w.setparams((1,2,sr,0,'NONE','NONE'));w.writeframes(array.array('h',(int(x/spitze*22000) for x in spur)).tobytes())
    tmp.replace(datei);return datei
def wusch():
    datei=HOME/'Musik'/'wusch.wav'
    if not datei.exists():
        datei.parent.mkdir(exist_ok=True)
        run('-f','lavfi','-i','anoisesrc=d=0.42:c=pink:a=0.6:r=48000','-af','highpass=f=500,lowpass=f=5200,afade=t=in:d=0.17:curve=exp,afade=t=out:st=0.17:d=0.25:curve=exp','-ac',1,datei)
    return datei
GERAEUSCHE={
    'schritt':('anoisesrc=d=0.09:c=brown:a=0.9:r=48000','highpass=f=90,lowpass=f=900,afade=t=out:st=0.01:d=0.08:curve=exp',.5),
    'hopp':("aevalsrc='0.5*sin(2*PI*(260*t+900*t*t))':d=0.2:s=48000",'afade=t=in:d=0.02,afade=t=out:st=0.05:d=0.15',.22),
    'plumps':("aevalsrc='0.9*sin(2*PI*(95*t-110*t*t))*exp(-14*t)+0.25*(random(0)-0.5)*exp(-45*t)':d=0.3:s=48000",'lowpass=f=1800,afade=t=out:st=0.2:d=0.1',.6),
    'jubel':("aevalsrc='0.22*(sin(2*PI*659*t)*exp(-6*t)+gte(t,0.09)*sin(2*PI*831*t)*exp(-6*(t-0.09))+gte(t,0.18)*sin(2*PI*988*t)*exp(-4*(t-0.18)))':d=0.8:s=48000",'afade=t=out:st=0.5:d=0.3',.4),
    'plopp':("aevalsrc='0.6*sin(2*PI*(420*t+1500*t*t))*exp(-22*t)':d=0.16:s=48000",'afade=t=out:st=0.1:d=0.06',.3),
    'ding':("aevalsrc='0.34*(sin(2*PI*1318*t)+0.5*sin(2*PI*1976*t))*exp(-9*t)':d=0.5:s=48000",'afade=t=out:st=0.35:d=0.15',.3),
    'klick':("aevalsrc='0.5*sin(2*PI*900*t)*exp(-90*t)':d=0.06:s=48000",'lowpass=f=3000',.3),
    'zittern':("aevalsrc='0.35*sin(2*PI*140*t)*(0.5+0.5*sin(2*PI*17*t))':d=0.7:s=48000",'highpass=f=80,afade=t=in:d=0.1,afade=t=out:st=0.4:d=0.3',.3)}
def geraeusch(name):
    """Kleine Bewegungsgeräusche, selbst erzeugt und damit frei von Rechten."""
    if name=='wusch':return wusch(),.3
    quelle,filt,laut=GERAEUSCHE[name];datei=HOME/'Musik'/f'ton-{name}.wav'
    if not datei.exists():datei.parent.mkdir(exist_ok=True);run('-f','lavfi','-i',quelle,'-af',filt,'-ac',1,datei)
    return datei,laut
def mischen(p,out,grenzen,ordner):
    st=STILE[p['stil']];ges=grenzen[-1];ein=[];f=[];namen=[]
    stimme=(out/'Stimme.wav').is_file() and st['art']!='stumm'
    def dazu(args,filt):
        k=sum(1 for x in ein if x=='-i');ein.extend(map(str,args));f.append(f'[{k}:a]aformat=channel_layouts=mono,aresample=48000,{filt}[t{k}]');namen.append(f'[t{k}]')
    if stimme:dazu(['-i',out/'Stimme.wav'],f'apad=whole_dur={ges}')
    if p['musik']:
        dazu(['-stream_loop','-1','-i',musik(st['musik'])],f'atrim=duration={ges},volume={.17 if stimme else .75},afade=t=in:d=0.3,afade=t=out:st={max(0,ges-.7):.3f}:d=0.7')
        if st['musik']!='warm':
            for t in grenzen[1:-1][::2]:dazu(['-i',wusch()],f'volume=.13,adelay={max(0,round((t-.16)*1000))}:all=1')
    for s,a,b in zip(p['szenen'],grenzen,grenzen[1:]):
        if s.get('ton') and (ordner/s['ton']).is_file():dazu(['-i',ordner/s['ton']],f'atrim=duration={b-a:.3f},volume=.35,adelay={round(a*1000)}:all=1')
        if s['datei'].startswith('Blender-') and not s.get('ton'):
            from blender_lokal import ereignisse
            for t,name in ereignisse(s,b-a+.3):
                if t<b-a:g,laut=geraeusch(name);dazu(['-i',g],f'volume={laut},adelay={round((a+t)*1000)}:all=1')
        if s.get('cta') and s.get('cta_zeit'):
            pop,tipp=s['cta_zeit']
            for t,name in ([(tipp,'klick')] if s.get('ernst') else [(pop,'plopp'),(tipp,'ding'),(tipp+.12,'plopp')]):
                g,laut=geraeusch(name);dazu(['-i',g],f'volume={laut},adelay={round((a+t)*1000)}:all=1')
    if not namen:dazu(['-f','lavfi','-t',ges,'-i','anullsrc=r=48000:cl=mono'],'anull')
    f.append(''.join(namen)+f'amix=inputs={len(namen)}:duration=longest:normalize=0,alimiter=limit=0.92,atrim=duration={ges}[a]')
    run(*ein,'-filter_complex',';'.join(f),'-map','[a]','-ac',2,'-ar',48000,'-t',ges,out/'Ton.wav')
