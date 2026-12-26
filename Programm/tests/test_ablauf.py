"""Ablauftests mit Attrappen. Start: python tests/test_ablauf.py  (braucht FFmpeg, keine Modelle)"""
import sys,tempfile,time,json,threading,subprocess,urllib.request,urllib.error,re
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
import attrappen as T,zentrale as Z,autor,stile,ki,film,bilder,ton,blender_lokal
from produktion import ff
from PIL import Image
# Auch bei installierten Modellen müssen die Tests die Attrappen benutzen.
import flux,sprechen
ki.programme=lambda:[]
ki.modelle=lambda:[]
flux.bildteile=lambda:{}
flux.videoteile=lambda:{}
sprechen.bereit=lambda:False
bilder.atomic_entladen=lambda *a:None
# Die Attrappen reservieren keinen GPU-Speicher. Laufende Modelle des Nutzers
# dürfen daher keine Wartezeiten oder CPU-Umschaltungen im Ablauftest auslösen.
bilder.cl.free_memory=lambda:16000
bilder.cl.memory_limits=lambda:(12.,16.)
def warte(z,grenze=240):
    t=time.monotonic();time.sleep(.05)
    while z.beschaeftigt():
        assert time.monotonic()-t<grenze,'Zeitlimit '+str(z.jetzt);time.sleep(.05)
def laenge(p):
    r=subprocess.run([ff(),'-i',str(p)],stderr=subprocess.PIPE).stderr.decode('utf8','replace');m=re.search(r'Duration: (\d+):(\d+):([\d.]+)',r);return int(m[1])*3600+int(m[2])*60+float(m[3]),r
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
    tmp=Path(tmp)
    Z.HOME=bilder.HOME=tmp
    (tmp/'Protokoll').mkdir()
    srv=T.text_ki();T.bild_ki(tmp);T.stimme(tmp);blender_lokal.programm=lambda:''
    z=Z.Zentrale(tmp/'s',tmp/'e');z.e.update(port=srv.server_port,fps=30)
    # JSON-Reparatur und Textregeln
    assert ki.lies_json('x {"a":[{"b":1},{"b":2},{"b":')=={'a':[{'b':1},{'b':2}]}
    assert autor.satz('Mia: „Na klar!“ (lacht)',['Mia'])=='Na klar!'
    assert len(autor.teile('Das ist ein sehr langer Satz mit einem Komma, der danach noch immer weitergeht und einfach nicht enden will, oder doch.'))>1
    assert film.zeit(75.5)=='0:01:15.50'
    # Lektorat darf Sätze verbessern, aber nie Zeilen oder Sprecher verschieben
    K=lambda a:type('K',(),{'frage':lambda s,*x,**k:a})();zl=[('A','Du hast ein Konto, nicht mein.'),('B','Das stimmt nicht.')];pf=autor.leer('frucht');nix=lambda *a:None
    assert autor.lektorat(K('1. A: Du hast ein geheimes Konto.\n2. B: Das stimmt nicht.'),pf,zl,nix,None)==[('A','Du hast ein geheimes Konto.'),('B','Das stimmt nicht.')]
    for falsch in('1. A: Nur eine Zeile.','1. B: Vertauscht.\n2. A: Vertauscht.','Klar, gern!'):assert autor.lektorat(K(falsch),pf,zl,nix,None)==zl
    assert bilder.ohne_haar('late 20s, dark hair, red dress')=='red dress' and bilder.ohne_haar('dark hair')=='elegant clothes'
    # Jeder Stil läuft ohne Eingabe bis zum Skript durch
    z.e['auto_video']=False;z.e['drehbuecher']=False
    for k in stile.STILE:
        z.api_neu({'stil':k});warte(z);p=z.p
        assert not z.fehler,(k,z.fehler)
        assert all((p['titel'],p['cover'],p['tiktok'],p['youtube'],p['idee'])),k
        assert '#' in p['tiktok'] and all(s['datei'] for s in p['szenen']),k
        if stile.STILE[k]['art']!='stumm':
            _,lo,hi=autor.ziel(p);assert .7*lo<=autor.woerter(p)<=1.35*hi,(k,lo,hi,autor.woerter(p))
        if stile.STILE[k]['art']=='dialog':assert len({f['stimme'] for f in p['figuren']})==len(p['figuren'])
    assert any('strawberry' in x or 'mango' in x or 'banana' in x for x in T.PROMPTS if 'anthropomorphic' in x)
    assert not any(re.search(r'\b(woman|girl|man)\b',x) for x in T.PROMPTS if 'anthropomorphic' in x),'Diese Wörter zerstören den Obst-Kopf'
    assert not any('Mia' in x for x in T.PROMPTS),'Namen gehören nicht in Bildprompts'
    # Kompletter Weg zum Video, alle drei Arten
    z.e['auto_video']=True
    for k,d in (('frucht',15),('erklaer',20)):
        z.api_neu({'stil':k,'dauer':d});warte(z);assert not z.fehler,z.fehler
        assert laenge(Path(z.p['video'])/'Final.mp4')[0]>5,k
    # Fertige Drehbücher laufen ohne Text-KI durch und bleiben wörtlich
    z.e['drehbuecher']=True;import drehbuecher
    for k in stile.STILE:
        n=len(T.LLM.anfragen);z.api_neu({'stil':k});warte(z);assert not z.fehler,(k,z.fehler)
        buch=drehbuecher.BUECHER[k][0];texte=[x[2] if stile.STILE[k]['art']=='dialog' else x[0] for x in buch['zeilen']]
        assert [s['text'] for s in z.p['szenen'] if not s.get('cta')]==texte and len(T.LLM.anfragen)==n,k
        assert laenge(Path(z.p['video'])/'Final.mp4')[0]>10,k
    print('Alle Abläufe bestanden.')
