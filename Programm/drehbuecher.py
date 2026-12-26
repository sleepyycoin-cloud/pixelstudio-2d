"""Fertig geschriebene Drehbücher. Bleibt das Themenfeld leer, nimmt das Studio zuerst eins davon: ohne Text-KI, also schneller und mit sauberer Pointe.
Zeile: (Text, Bild_en[, Extras]). Dialogstile: (Rolle, Gefühl, Text, Bild_en[, Extras]). Blender: (Text, Ort, Wer, Aktion, Requisite, Gefühl, Kamera)."""
import copy
import autor,follow
from stile import STILE
P=dict(pause=.5)          # kurze Stille nach der Zeile, damit die Pointe sitzt
F=lambda name,aussehen,weiblich=False,frucht='',stimme='':dict(name=name,aussehen_en=aussehen,weiblich=weiblich,frucht=frucht or 'strawberry',stimme=stimme)
BUECHER={
'strich':[dict(id='nummer',titel='Du wirst angerufen. Von deiner eigenen Nummer.',cover='Deine eigene Nummer',tiktok='Gehst du ran? 📞',youtube='Drei Uhr nachts, das Handy klingelt. Auf dem Display steht deine eigene Nummer.',figuren=[],zeilen=[
  ('Drei Uhr nachts. Dein Handy klingelt.','Strich lying in bed in a dark bedroom, a phone glowing on the nightstand'),
  ('Auf dem Display steht deine eigene Nummer.','Strich sitting up in bed, holding the glowing phone close to the face, wide eyes'),
  ('Du gehst ran. Jemand atmet.','close-up of Strich holding the phone to the ear, one single light from the phone'),
  ('Dann hörst du deine eigene Stimme. Sie flüstert: Geh nicht in die Küche.','Strich frozen in bed with the phone at the ear, dark open bedroom door behind'),
  ('In diesem Moment geht in der Küche das Licht an.','dark hallway seen from the bedroom, a strip of yellow light under the kitchen door'),
  ('Du willst zur Haustür.','Strich tiptoeing barefoot through the dark hallway towards the front door'),
  ('Die Stimme sagt: Nicht die Haustür. Das habe ich auch versucht.','Strich stopping with one hand just before the door handle, phone at the ear'),
  ('Du kriechst unter das Bett und hältst die Luft an.','Strich lying flat under the bed in the dark, phone light on the face'),
  ('Schritte kommen ins Zimmer. Ganz langsam.','view from under the bed, two thin black legs standing in the lit doorway'),
  ('Sie bleiben genau vor dir stehen.','view from under the bed, two thin black legs directly in front, very close'),
  ('Du flüsterst ins Handy: Was soll ich tun?','extreme close-up of Strich under the bed whispering into the phone'),
  ('Die Stimme weint. Ruf jemanden an, sagt sie. Warn ihn.','close-up of the glowing phone in a thin white hand under the bed'),
  ('Dann bricht sie ab.','Strich staring at the dark phone, complete darkness around',P),
  ('Und deine Finger wählen ganz von allein. Deine eigene Nummer.','close-up of a thin white hand dialing on a glowing phone keypad under the bed')],
  follow='Eine Taste solltest du heute Nacht noch drücken: den Follow-Button. Schnell, es klingelt schon.')],
'erklaer':[dict(id='fensterloch',titel='Warum hat das Flugzeugfenster ein Loch?',cover='Loch im Fenster',tiktok='Hast du das Loch schon mal gesehen? ✈️',youtube='Das kleine Loch im Flugzeugfenster ist kein Fehler. Es sorgt dafür, dass du rausschauen kannst.',figuren=[],zeilen=[
  ('In jedem Flugzeugfenster ist ein kleines Loch. Mit Absicht.','one airplane cabin window, front view, with one tiny round hole near the bottom, a red circle around the hole'),
  ('Ohne das Loch wäre das Fenster schlechter dran.','simple stick character sitting in a plane seat, looking nervously at the window beside him'),
  ('Denn das Fenster besteht aus drei Scheiben.','three oval window panes floating one behind the other, side view, with gaps between them'),
  ('Die innere ist nur Schutz. Damit du nichts zerkratzt.','a finger touching the front oval pane, a small scratch mark on it'),
  ('Die äußere hält den ganzen Druck.','one thick oval pane with many blue arrows pushing against it from the left'),
  ('Denn draußen ist die Luft viel dünner als in der Kabine.','a plane high above small clouds, few air dots outside, many air dots inside the cabin'),
  ('Die mittlere ist die Ersatzscheibe. Und genau in ihr sitzt das Loch.','one oval pane highlighted in yellow with one tiny round hole near the bottom'),
  ('Durch das Loch strömt etwas Kabinenluft nach außen zur ersten Scheibe.','side view of two panes, a thin blue air stream going through a tiny hole in the first one'),
  ('So trägt nur die äußere die Last. Die Ersatzscheibe wird geschont.','two oval panes, the outer one with a strong flexed arm, the middle one sleeping'),
  ('Und nebenbei beschlägt das Fenster nicht.','one clear plane window with a bright view of mountains and sky'),
  ('Das Loch ist also kein Fehler. Es ist der Grund, warum du rausschauen kannst.','simple stick character smiling and looking out of the plane window, tiny hole visible')],
  follow='Eins hält hier jeden Druck aus: der Follow-Button. Also drück ruhig fest.')],
'frucht':[dict(id='teller',titel='Der zweite Teller in der Spüle',cover='Zwei Teller',tiktok='Wer von beiden ist schlimmer? 🍓🍌',youtube='Mia findet Lippenstift am Glas. Leo hat eine Erklärung. Mia auch.',welt='modern bright apartment kitchen in the evening, warm lamp over a white counter',
  figuren=[F('Mia','woman, red silk blouse, small gold earrings',True,'strawberry','Mira · lebendig'),F('Leo','man, white shirt, rolled up sleeves, silver watch',False,'banana','Jonas · neugierig')],zeilen=[
  ('A','wütend','Für wen war der zweite Teller, Leo?','Mia holding up a dirty white plate, furious, kitchen counter, facing the camera'),
  ('B','neutral','Welcher Teller?','Leo leaning on the counter, pretending to be calm, facing the camera'),
  ('A','wütend','Der neben dem Glas mit dem Lippenstift.','Mia holding up a wine glass with a red lipstick mark'),
  ('B','überlegen','Meine Mutter war kurz da.','Leo shrugging, forced smile'),
  ('A','überlegen','Deine Mutter ist seit Montag auf Mallorca.','Mia with crossed arms, one eyebrow raised'),
  ('B','erschrocken','Okay. Es war Kiwi. Aber nur zum Reden.','Leo raising both hands defensively, nervous'),
  ('A','verletzt','Kiwi. Meine beste Freundin Kiwi.','Mia close up, hurt, eyes wet'),
  ('B','verletzt','Sie hat geweint. Ihr Freund betrügt sie.','Leo pleading, one hand on his chest'),
  ('A','neutral','Ich weiß.','Mia looking down, very still',P),
  ('B','erschrocken','Woher weißt du das?','Leo confused, leaning forward',dict(pause=.7)),
  ('A','überlegen','Ich war gestern bei ihm.','Mia close up, slowly looking up, tiny guilty smile',P)],
  follow='Eins bleibt hier wenigstens treu: der Follow-Button. Drück ihn, bevor Mia ihn auch ausspannt.')],
'real':[dict(id='julia',titel='Wer schläft da, Ben?',cover='Wer ist Julia?',tiktok='Könntest du ihm das verzeihen? 💔',youtube='Eine Nachricht auf seinem Handy. Und eine Lüge, mit der niemand rechnet.',welt='small living room at night, one warm floor lamp, dark window behind',
  figuren=[F('Anna','woman, 32 years old, shoulder-length blonde hair, dark green cardigan',True,'','Lea · ruhig'),F('Ben','man, 35 years old, dark curly hair, navy sweater, tired eyes',False,'','Ben · tiefe Doku')],zeilen=[
  ('A','neutral','Wer ist Julia?','Anna holding a phone in one hand, looking right, tense'),
  ('B','erschrocken','Welche Julia?','Ben looking left, caught off guard'),
  ('A','verletzt','Die, die dir schreibt: Er schläft jetzt endlich.','Anna looking at the phone, voice breaking'),
  ('B','wütend','Gib mir das Handy.','Ben looking left, reaching out one hand'),
  ('A','wütend','Wer schläft, Ben?','Anna close up, looking right, eyes wet'),
  ('B','verletzt','Ich wollte es dir nach Weihnachten sagen.','Ben looking down, rubbing his forehead'),
  ('A','verletzt','Du hast ein Kind.','Anna close up, whispering, looking right',P),
  ('B','neutral','Nein. Julia ist Pflegerin. In einem Heim.','Ben looking left, very quiet'),
  ('A','erschrocken','Was für ein Heim?','Anna confused, looking right'),
  ('B','verletzt','Mein Vater lebt noch.','Ben close up, looking left, ashamed',dict(pause=.8)),
  ('A','erschrocken','Ben. Wir waren auf seiner Beerdigung.','Anna extreme close up, looking right, completely shocked',dict(pause=.7))],
  follow='Eins hat Ben dir nicht verheimlicht: den Follow-Button. Drück ihn, bevor er den auch beerdigt.')],
}
def naechstes(stil,benutzt):
    return next((b for b in BUECHER.get(stil,[]) if stil+'/'+b['id'] not in benutzt),None)
def einsetzen(p,buch):
    """Füllt das Projekt wörtlich mit dem Drehbuch. Keine KI, keine Umformulierung."""
    st=STILE[p['stil']];blender=st.get('motor')=='blender';dialog=st['art']=='dialog';y=[];regie=[]
    for z in buch['zeilen']:
        if blender:t,ort,wer,aktion,req,gef,kam=z;y.append(dict(text=t,bild=t,ort=ort,wer=list(wer),aktion=aktion,requisite=req,gefuehl=gef));regie.append(dict(kamera=kam))
        elif dialog:
            r,g,t,b=z[:4];y.append(dict(text=t,bild=t,bild_en=b,rolle=r,gefuehl=g));regie.append(z[4] if len(z)>4 else {})
        else:
            t,b=z[:2];y.append(dict(text=t,bild=t or b,bild_en=b));regie.append(z[2] if len(z)>2 else {})
    p['idee']=p['idee'] or buch['youtube'].split('#')[0].strip();p['figuren']=[]
    autor.uebernehmen(p,dict(szenen=y,figuren=copy.deepcopy(buch['figuren']),welt_en=buch.get('welt',''),titel=buch['titel'],cover=buch['cover'],tiktok=buch['tiktok'],youtube=buch['youtube']),eigentext=True)
    if len(p['szenen'])==len(regie):
        for s,r in zip(p['szenen'],regie):s.update(r)
    for f,v in zip(p['figuren'],buch['figuren']):
        if v.get('stimme'):f['stimme']=v['stimme']
    if buch['follow'] and follow.an(p):follow.anhaengen(p,buch['follow'])
    return p
