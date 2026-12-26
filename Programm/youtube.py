"""YouTube-Trends: Suche, Ausreißer, Kommentare, Transkript.
Quelle 1: Monid Free YouTube API (nur mit eigenem Schlüssel, nur Endpunkte mit Preis 0).
Quelle 2: yt-dlp (Open Source, kein Konto). Fällt automatisch von 1 auf 2 zurück."""
import importlib.util,json,re,statistics,subprocess,sys,tempfile,time,urllib.request as http,urllib.error
from pathlib import Path
from produktion import HIDDEN
from ki import pruefe
MONID='https://api.monid.ai/v1/'
class KeinWeiter(http.HTTPRedirectHandler):
    def redirect_request(self,*a):return None          # der Schlüssel darf nie an eine andere Adresse gehen
def _monid(key,pfad,daten=None,timeout=40):
    req=http.Request(MONID+pfad,json.dumps(daten).encode() if daten is not None else None,{'Authorization':'Bearer '+key,'Content-Type':'application/json','User-Agent':'Pixelstudio'})
    try:
        with http.build_opener(KeinWeiter()).open(req,timeout=timeout) as r:return json.load(r)
    except urllib.error.HTTPError as ex:
        if ex.code in(401,403):raise ValueError('Monid lehnt den Schlüssel ab.') from ex
        raise ValueError(f'Monid HTTP {ex.code}') from ex
    except OSError as ex:raise ValueError('Monid ist nicht erreichbar.') from ex
def alle(x):
    if isinstance(x,dict):
        yield x
        for v in x.values():yield from alle(v)
    elif isinstance(x,list):
        for v in x:yield from alle(v)
_ENDPUNKT={}
def _endpunkt(key,name):
    """Findet den kostenlosen Endpunkt samt Eingabeschema. Alles, was nicht 0 kostet, wird verweigert."""
    if name in _ENDPUNKT:return _ENDPUNKT[name]
    ziel='/free/youtube/'+name;treffer=None
    for frage in ('free youtube '+name.replace('-',' '),'youtube '+name.replace('-',' ')):
        for x in alle(_monid(key,'discover',{'query':frage,'limit':10})):
            e=x.get('endpoint') if isinstance(x.get('endpoint'),str) else x.get('path')
            if isinstance(e,str) and e.rstrip('/').endswith(ziel):
                pr=x.get('provider');treffer=(pr if isinstance(pr,str) else (pr or {}).get('slug') or (pr or {}).get('id') or 'monid',e);break
        if treffer:break
    if not treffer:treffer=('monid',ziel)
    info=_monid(key,'inspect',{'provider':treffer[0],'endpoint':treffer[1]});preis=info.get('price') or {}
    if preis.get('amount')!=0 or preis.get('flatFee') not in(None,0):raise ValueError('Dieser Monid-Endpunkt ist nicht kostenlos und wird nicht benutzt.')
    schema=info.get('inputSchema') or {}
    if 'properties' not in schema:schema=next((x for x in alle(schema) if isinstance(x.get('properties'),dict)),{})
    _ENDPUNKT[name]=(*treffer,schema.get('properties') or {});return _ENDPUNKT[name]
def monid(key,name,wert,stop=None):
    pr,ep,felder=_endpunkt(key,name)
    wunsch={'search':('query','q','keyword','search','term'),'comments':('url','videoUrl','video','videoId','video_id','id'),'transcript':('url','videoUrl','video','videoId','video_id','id')}[name]
    feld=next((w for w in wunsch if w in felder),next(iter(felder),wunsch[0]))
    if name!='search' and feld.lower() in('videoid','video_id','id'):wert=wert.rsplit('/',1)[-1].rsplit('=',1)[-1]
    if (felder.get(feld) or {}).get('type')=='array':wert=[wert]
    r=_monid(key,'run',{'provider':pr,'endpoint':ep,'input':{feld:wert}},90);t=time.monotonic()
    while r.get('status') not in('COMPLETED','FAILED'):
        pruefe(stop)
        if time.monotonic()-t>120 or not re.fullmatch(r'[\w-]{4,80}',str(r.get('runId'))):raise ValueError('Monid antwortet nicht.')
        time.sleep(2);r=_monid(key,'runs/'+r['runId'])
    if r['status']=='FAILED' or (r.get('providerResponse') or {}).get('httpStatus',200)>=400:raise ValueError('Monid hat keine Daten geliefert (evtl. Tageslimit).')
    return r.get('output')
def zahl(v):
    if isinstance(v,(int,float)):return int(v)
    m=re.fullmatch(r'\s*([\d.,]+)\s*([KMB]?).*',str(v or ''),re.I)
    if not m:return 0
    f={'':1,'K':1e3,'M':1e6,'B':1e9}[m[2].upper()];z=m[1]
    try:return int(float(z.replace(',','.') if f>1 else re.sub(r'[.,]','',z))*f)
    except ValueError:return 0
def _eins(x,*namen):return next((x[n] for n in namen if x.get(n) not in(None,'',[])),'')
def _video(x):
    """Gleicht die Feldnamen verschiedener Quellen an."""
    vid=str(_eins(x,'id','videoId','video_id'));url=str(_eins(x,'url','link','videoUrl','webpage_url'))
    m=re.search(r'(?:v=|youtu\.be/|shorts/)([\w-]{11})',url)
    if m:vid=m[1]
    titel=_eins(x,'title','name')
    if not re.fullmatch(r'[\w-]{11}',vid) or not isinstance(titel,str) or not titel:return None
    ch=_eins(x,'channel','channelName','channelTitle','author','uploader');d=_eins(x,'duration','durationSeconds','length','lengthSeconds')
    if isinstance(ch,dict):ch=_eins(ch,'name','title')
    if isinstance(d,str) and ':' in d:
        try:s=0;[s:=s*60+int(t) for t in d.split(':')];d=s
        except ValueError:d=0
    return dict(id=vid,titel=titel[:140],kanal=str(ch)[:60],aufrufe=zahl(_eins(x,'view_count','viewCount','views')),dauer=zahl(d))
def yt_bereit(update,stop):
    if importlib.util.find_spec('yt_dlp'):return
    update('YouTube-Baustein wird einmalig installiert …')
    r=subprocess.run([sys.executable,'-m','pip','install','--only-binary=:all:','--disable-pip-version-check','yt-dlp'],capture_output=True,timeout=300,creationflags=HIDDEN)
    importlib.invalidate_caches()
    if r.returncode or not importlib.util.find_spec('yt_dlp'):raise ValueError('Der YouTube-Baustein ließ sich nicht installieren. Prüf deine Internetverbindung.')
def ytdlp(args,stop=None,timeout=120):
    proc=subprocess.Popen([sys.executable,'-m','yt_dlp','--ignore-config','--no-warnings','--socket-timeout','12','--retries','2',*args],stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,creationflags=HIDDEN)
    t=time.monotonic()
    try:
        while True:
            try:aus,err=proc.communicate(timeout=.5);return proc.returncode,aus,err.decode('utf8','replace')
            except subprocess.TimeoutExpired:
                pruefe(stop)
                if time.monotonic()-t>timeout:raise ValueError('YouTube antwortet nicht.')
    finally:
        if proc.poll() is None:proc.kill();proc.communicate()
def suchen(begriff,key='',update=lambda s:None,stop=None):
    begriff=' '.join(str(begriff).split())[:100]
    if not begriff:raise ValueError('Gib einen Suchbegriff ein.')
    videos=[];quelle='yt-dlp'
    if key:
        try:
            update('Suche auf YouTube …');videos=[v for x in alle(monid(key,'search',begriff+' shorts',stop)) if (v:=_video(x))];quelle='Monid'
        except ValueError as ex:update(str(ex)+' Nutze yt-dlp …')
    if not videos:
        quelle='yt-dlp';yt_bereit(update,stop);update('Suche auf YouTube …')
        code,aus,err=ytdlp(['--flat-playlist','--skip-download','--dump-single-json','--','ytsearch30:'+begriff+' #shorts'],stop)
        try:videos=[v for x in json.loads(aus).get('entries') or [] if isinstance(x,dict) and (v:=_video(x))]
        except ValueError as ex:raise ValueError('YouTube ist gerade nicht erreichbar. '+err[-140:]) from ex
    videos=list({v['id']:v for v in videos if not v['dauer'] or v['dauer']<=185}.values())
    if not videos:raise ValueError('Keine Shorts zu diesem Begriff gefunden. Probier einen anderen.')
    mitte=statistics.median([v['aufrufe'] for v in videos if v['aufrufe']] or [1]) or 1
    for v in videos:v['faktor']=round(v['aufrufe']/mitte,1)
    videos.sort(key=lambda v:-v['aufrufe']);return dict(begriff=begriff,quelle=quelle,videos=videos[:18])
def lesen(vid,key='',update=lambda s:None,stop=None):
    """Transkript und Top-Kommentare. Beides ist optional, fehlende Teile sind kein Fehler."""
    if not re.fullmatch(r'[\w-]{11}',str(vid)):raise ValueError('Unbekanntes Video.')
    url='https://www.youtube.com/watch?v='+vid;text='';kom=[]
    if key:
        for name in('transcript','comments'):
            try:
                update('Lese Transkript …' if name=='transcript' else 'Lese Kommentare …');o=monid(key,name,url,stop)
                if name=='transcript':text=' '.join(str(x['text']) for x in alle(o) if isinstance(x.get('text'),str)) or (o if isinstance(o,str) else '')
                else:kom=[str(_eins(x,'text','comment','content'))[:240] for x in alle(o) if isinstance(_eins(x,'text','comment','content'),str) and _eins(x,'text','comment','content')]
            except ValueError:pass
    if not text or not kom:
        yt_bereit(update,stop);update('Lese Transkript und Kommentare …')
        with tempfile.TemporaryDirectory() as tmp:
            ytdlp(['--skip-download','--ignore-errors','--write-info-json','--write-comments','--extractor-args','youtube:max_comments=20,20,0;comment_sort=top','--write-subs','--write-auto-subs','--sub-langs','de,en,de-orig,en-orig','--sub-format','json3','-o',str(Path(tmp)/'v.%(ext)s'),'--',url],stop,150)
            for f in Path(tmp).glob('*.info.json'):
                try:kom=kom or [str(c.get('text',''))[:240] for c in json.loads(f.read_text(encoding='utf8')).get('comments') or []]
                except ValueError:pass
            for f in sorted(Path(tmp).glob('*.json3'),key=lambda f:('.de' not in f.name,f.name)):
                if text:break
                try:text=''.join(s.get('utf8','') for e in json.loads(f.read_text(encoding='utf8')).get('events',[]) for s in e.get('segs') or [])
                except ValueError:pass
    return dict(text=' '.join(text.split())[:2600],kommentare=[k for k in kom if k.strip()][:20])
