"""Follow-Schluss: ein Satz aus der Geschichte, eine Hand tippt den Follow-Button an."""
import math,re,wave
from pathlib import Path
from PIL import Image,ImageDraw,ImageFilter,ImageOps
import autor
from produktion import HOME
from stile import STILE
ROT=(254,44,85);R=130                       # Knopf in Bildpunkten bei 1080x1920
AUSNAHMEN=('nostalgie',)                    # stiller Gefühlsmoment ohne Sprecher, ein Aufruf zerstört ihn
ERSATZ='Die nächste Geschichte wartet schon. Drück den Follow-Button.'
def an(p):return bool(p.get('cta',p['stil'] not in AUSNAHMEN)) and STILE[p['stil']]['art']!='stumm'
def szene_von(p):return next((s for s in p['szenen'] if s.get('cta')),None)
# ---- Satz
def pruefe_satz(t,p,benutzt=()):
    """Leerer Text heißt brauchbar, sonst der Grund."""
    w=t.split();klein=re.sub(r'\W+',' ',t.lower()).strip()
    if 'Follow-Button' not in t:return 'Follow-Button fehlt'
    if not 7<=len(w)<=24:return 'Länge'
    if re.search(r'(?i)vergiss nicht|\blike|\bliken|kommentier|\bteile |\babo|bitte',t):return 'Betteln oder zweiter Aufruf'
    if re.search(r'(?i)teil (2|zwei)|nächste[nr]? teil',t) and not re.search(r'(?i)teil (1|eins)\b',p['titel']+' '+p['idee']):return 'Teil 2 gibt es nicht'
    if re.search(r'\d',re.sub(r'(?i)teil \d','',t)):return 'Zahl'
    if re.search(r'(?i)\beins\b[^:]*(nicht|schaffst|darfst|kannst|musst)[^:]*: der Follow',t) and re.search(r'(?i)eins (schaffst|darfst|kannst|musst|wischst|brauchst)',t):return 'Fall: den Follow-Button'
    if klein in {re.sub(r'\W+',' ',b.lower()).strip() for b in benutzt}:return 'schon benutzt'
    return ''
def satz(ki,p,update,stop,benutzt=(),wunsch=''):
    """Drei Vorschläge aus dem Skript, der beste gültige gewinnt. Liefert Satz und ob das Thema ernst ist."""
    S={'type':'string'};einer={'type':'object','properties':dict(gegenstand=S,satz=S),'required':['gegenstand','satz'],'additionalProperties':False}
    sch={'type':'object','properties':dict(ernst={'type':'boolean'},vorschlaege={'type':'array','items':einer,'minItems':3,'maxItems':3},bester={'type':'integer','minimum':1,'maximum':3}),'required':['ernst','vorschlaege','bester'],'additionalProperties':False}
    zeilen='\n'.join(s['text'] for s in p['szenen'] if not s.get('cta'))
    auftrag=f'''SKRIPT:
{zeilen}

Schreib drei verschiedene Schlusssätze, die den Zuschauer den Follow-Button drücken lassen. Der Satz ist ein kleiner Witz aus genau diesem Video. Nimm einen Gegenstand oder eine Handlung aus dem Skript und ein Wort, das zum Inhalt und zum Knopf passt.
Bauplan, zusammen 12 bis 20 Wörter: „Eins [Eigenschaft aus dem Video]: der Follow-Button. Drück ihn, [kurze Pointe aus dem Video].“
Beispiele für den Bauplan, nicht übernehmen: „Eine Zutat fehlt noch: der Follow-Button. Drück ihn, solange die Soße köchelt.“ / „Eins darfst du hier gefahrlos anfassen: den Follow-Button. Die Türklinke lieber nicht.“
Regeln: Das Wort „Follow-Button“ kommt genau so vor. Achte auf den Fall („Eins rollt weiter: der Follow-Button“, aber „Eins wischst du nicht weg: den Follow-Button“). Verrate nichts Neues, kein Betteln, keine Zahlen, kein „Teil 2“, kein Liken oder Kommentieren. Passt der Satz auch unter ein anderes Video, ist er falsch.
ernst = true nur bei echter Krankheit, Trauer, echten Verbrechen oder Religion. Dann kein Witz, sondern ein ruhiger Satz mit Bezug zum Inhalt.'''+(f'\nWunsch: {wunsch[:300]}' if wunsch else '')+('\nSchon benutzt, anders schreiben:\n'+'\n'.join(benutzt[-12:]) if benutzt else '')
    for _ in range(2):
        try:x=autor.lies_json(ki.frage('Du schreibst kurze, trockene Pointen auf Deutsch. Antworte nur als JSON.',auftrag,update,stop,sch,700,.8))
        except ValueError as ex:
            if type(ex).__name__=='Wichtig':raise
            continue
        v=[str(e.get('satz','')).strip(' „“"') for e in x.get('vorschlaege') or [] if isinstance(e,dict)];b=x.get('bester',1)
        if isinstance(b,int) and 1<=b<=len(v):v.insert(0,v.pop(b-1))
        for t in v:
            if not pruefe_satz(t,p,benutzt):return t,bool(x.get('ernst'))
    return ERSATZ,False
def anhaengen(p,text,ernst=False):
    """Der Aufruf ist eine normale letzte Szene, damit Stimme, Bild, Mund und Bearbeiten wie überall funktionieren."""
    p['szenen']=[s for s in p['szenen'] if not s.get('cta')]
    if not p['szenen']:return None
    letzte=p['szenen'][-1];rollen=[f['rolle'] for f in p['figuren']];dialog=STILE[p['stil']]['art']=='dialog'
    rolle=letzte['rolle'] if letzte['rolle'] in rollen or not rollen else rollen[0]
    name=next((f['name'] for f in p['figuren'] if f['rolle']==rolle),'') if dialog or p['figuren'] else ''
    wer=name or 'the main character'
    s=autor.szene(text=text,rolle=rolle,kamera='ruhig',gefuehl='neutral',ort=letzte['ort'],wer=(letzte['wer'][:1] if letzte['wer'] else []),aktion='steht',requisite='nichts',
        bild=f"{name or 'Die Hauptfigur'} schaut direkt in die Kamera",bild_en=f'{wer} alone, facing the viewer and looking straight into the camera, waist-up medium shot, standing left of the center, same place and same clothes as before, empty space on the right side')
    s.update(cta=True,ernst=bool(ernst));p['szenen'].append(s);return s
# ---- Zeitpunkte
def zeiten(text,dauer,wav=None,von=0.):
    """Sekunden innerhalb der Szene: Knopf erscheint, Finger tippt. Mit Aufnahme an den Sprechpausen ausgerichtet."""
    teile=[t.strip() for t in re.split(r'(?<=[.:!?])\s+',text) if t.strip()] or [text];g=None
    if wav and Path(wav).is_file():
        import ton
        tmp=Path(wav).with_name('Follow.wav')
        try:
            with wave.open(str(wav)) as w:
                sr=w.getframerate();w.setpos(min(w.getnframes(),round(von*sr)));daten=w.readframes(round(dauer*sr))
                with wave.open(str(tmp),'wb') as z:z.setparams(w.getparams());z.writeframes(daten)
            g=ton.grenzen_finden(teile,tmp) if len(teile)>1 else [0,dauer]
        except (OSError,ValueError,wave.Error,EOFError):g=None
        finally:tmp.unlink(missing_ok=True)
    if not g or len(g)!=len(teile)+1:
        gew=[len(t)+4 for t in teile];g=[dauer*sum(gew[:k])/sum(gew) for k in range(len(teile)+1)]
    k=next((k for k,t in enumerate(teile) if 'Follow-Button' in t),len(teile)-1);t=teile[k];m=re.search(r'(?:(?:der|den)\s+)?Follow-Button',t)
    a,b=(m.start()/len(t),m.end()/len(t)) if m else (0.,1.)
    pop=g[k]+(g[k+1]-g[k])*a-.05;tipp=g[k]+(g[k+1]-g[k])*b-.2
    tipp=max(.8,min(dauer-.75,tipp));pop=max(.25,min(tipp-.5,pop));return [round(pop,3),round(tipp,3)]
# ---- Bild
def _gross(w,h):return Image.new('RGBA',(w*3,h*3),(0,0,0,0))
def _klein(im):return im.resize((im.width//3,im.height//3),Image.Resampling.LANCZOS)
def profilbild():
    return next((f for e in('png','jpg','jpeg','webp') if (f:=HOME/f'Profilbild.{e}').is_file()),None)
def _profil(ersatz):
    n=(R+40)*2;g=_gross(n,n);d=ImageDraw.Draw(g);m=n*3//2
    schatten=Image.new('L',g.size,0);ImageDraw.Draw(schatten).ellipse((m-R*3,m-R*3+24,m+R*3,m+R*3+24),fill=130)
    g.paste((0,0,0,255),(0,0),schatten.filter(ImageFilter.GaussianBlur(30)));d.ellipse((m-R*3,m-R*3,m+R*3,m+R*3),fill='white');i=(R-10)*3
    f=profilbild()
    try:
        with Image.open(f) as im:q=ImageOps.exif_transpose(im).convert('RGB')
    except (OSError,AttributeError,TypeError):q=ersatz.convert('RGB')
    q=ImageOps.fit(q,(2*i,2*i),Image.Resampling.LANCZOS,centering=(.5,.3));maske=Image.new('L',q.size,0);ImageDraw.Draw(maske).ellipse((0,0,2*i-1,2*i-1),fill=255);g.paste(q,(m-i,m-i),maske)
    return _klein(g)
def _marke(haken):
    g=_gross(96,96);d=ImageDraw.Draw(g);d.ellipse((6,6,282,282),fill='white' if haken else ROT)
    if haken:d.line([(84,150),(126,192),(208,100)],fill=ROT,width=30,joint='curve');[d.ellipse((x-15,y-15,x+15,y+15),fill=ROT) for x,y in((84,150),(208,100))]
    else:d.rounded_rectangle((129,72,159,216),12,fill='white');d.rounded_rectangle((72,129,216,159),12,fill='white')
    return _klein(g)
def _hand():
    """Weißer Zeichentrick-Handschuh von rechts, Zeigefinger nach links. Die Spitze liegt bei (12, 60)."""
    g=_gross(760,250);kontur=(24,22,30,255);weiss=(255,255,255,255)
    formen=[((330,45,760,215),40,(38,42,58,255)),((290,34,372,226),30,weiss),((170,30,330,222),62,weiss),((12,32,240,90),29,weiss),((150,84,262,136),26,weiss),((156,128,262,178),25,weiss),((170,170,266,214),22,weiss)]
    d=ImageDraw.Draw(g)
    for (a,b,c,e),r,_ in formen:d.rounded_rectangle((a*3-21,b*3-21,c*3+21,e*3+21),r*3+21,fill=kontur)
    for k,((a,b,c,e),r,f) in enumerate(formen):
        if k>3:d.rounded_rectangle((a*3-12,b*3-12,c*3-30,e*3+12),r*3,fill=kontur)
        d.rounded_rectangle((a*3,b*3,c*3,e*3),r*3,fill=f)
    d.rounded_rectangle((200*3,60*3,322*3,205*3),120,fill=weiss)
    return _klein(g).rotate(-7,resample=Image.Resampling.BICUBIC,center=(12,60))
def _feder(u):
    u=max(0.,min(1.,u))-1;return 1+2.7*u**3+1.7*u**2
def _weich(u):u=max(0.,min(1.,u));return u*u*(3-2*u)
class Knopf:
    def __init__(self,s,ersatz,schrift_y=.7,mitte=None,hand=True):
        self.pop,self.tipp=s.get('cta_zeit') or [.6,1.4];self.hand_an=hand
        self.profil=_profil(ersatz);self.plus=_marke(False);self.haken=_marke(True);self.hand=_hand() if hand else None
        # Badge = Tippstelle. Der Knopf bleibt über den Untertiteln und in der sicheren Zone der App.
        self.x,self.y=mitte or (750,round(max(500,min(1020,1920*schrift_y-330))));self.by=self.y+R
    def _setze(self,im,bild,x,y,z=1.,drehen=0.):
        if z<.03:return
        if drehen:bild=bild.rotate(drehen,resample=Image.Resampling.BICUBIC)
        if abs(z-1)>.004:bild=bild.resize((max(1,round(bild.width*z)),max(1,round(bild.height*z))),Image.Resampling.BILINEAR)
        im.paste(bild,(round(x-bild.width/2),round(y-bild.height/2)),bild)
    def male(self,im,t):
        v=t-self.tipp
        if t>=self.pop:
            z=_feder((t-self.pop)/.32)
            if 0<=v<.18:z*=1-.08*math.sin(math.pi*v/.18)
            self._setze(im,self.profil,self.x,self.y,z)
            if 0<=v<.36:
                r=round(40+150*(v/.36));n=2*r+24;ring=Image.new('L',(n,n),0);ImageDraw.Draw(ring).ellipse((8,8,n-8,n-8),outline=round(230*(1-v/.36)),width=12);im.paste((255,255,255),(self.x-n//2,self.by-n//2),ring)
            if v<0:self._setze(im,self.plus,self.x,self.by,z)
            elif v<.15:self._setze(im,self.plus,self.x,self.by,1-.35*v/.15,-300*v)
            elif v<.42:self._setze(im,self.haken,self.x,self.by,.65+.35*_feder((v-.15)/.15),45*max(0,1-(v-.15)/.15))
            elif v<.64:self._setze(im,self.haken,self.x,self.by,1-_weich((v-.42)/.22))
        if self.hand_an:
            ein=_weich((t-self.pop+.3)/.35);weg=_weich((v-.55)/.4)
            if ein>0 and weg<1:
                nah=_weich((v+.16)/.16) if v<0 else 1-_weich(v/.22);x=self.x+6+44*(1-nah)+760*(1-ein)+760*weg;y=self.by+4+26*(1-nah)
                im.paste(self.hand,(round(x-12),round(y-60)),self.hand)
        return im
