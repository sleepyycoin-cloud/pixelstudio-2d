import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import autor,film,sprechen
from produktion import run


class Bewegung(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out=Path(tmp.name)

    def video(self,name,quelle,sek=2):
        ziel=self.out/name
        run('-f','lavfi','-i',quelle,'-t',sek,'-c:v','libx264','-pix_fmt','yuv420p',ziel)
        return ziel

    def test_auswahl(self):
        still=self.video('still.mp4','color=c=gray:s=180x320:r=24')
        schwarz=self.video('leer.mp4','color=c=black:s=180x320:r=24')
        bewegt=self.video('gut.mp4','testsrc2=s=180x320:r=24')
        klein=self.video('dunkel.mp4',"color=c=0x171717:s=180x320:r=24,drawgrid=w=70:h=90:t=2:c=gray,crop=160:300:x='8+6*sin(4*t)':y=10")
        probe=lambda pfad:sprechen.bewegungsprobe(pfad,2)
        self.assertIn('still',probe(still)[1])
        self.assertIn('Schwarz',probe(schwarz)[1])
        self.assertEqual(probe(klein),(0.,''))
        neu=Mock(return_value=bewegt)
        self.assertEqual(sprechen.auswahl(still,probe,neu,Mock()),(bewegt,''))
        neu.assert_called_once()
        self.assertEqual(sprechen.auswahl(still,probe,lambda:schwarz,Mock())[0],still)
        self.assertEqual(sprechen.auswahl(bewegt,probe,neu,Mock())[0],bewegt)
        neu.assert_called_once()

    def test_wan_wiederholung(self):
        import threading
        from unittest.mock import patch
        import zentrale
        p=autor.leer('strich')
        s=autor.szene(text='Hallo',datei='bild.png',dateien=['bild.png'])
        p['szenen']=[s]
        (self.out/'bild.png').touch()
        z=Mock(sperre=threading.RLock())
        z.ordner.return_value=self.out
        quellen=iter(['color=c=gray:s=180x320:r=24','testsrc2=s=180x320:r=24'])
        def animiere(bild,text,ziel,*args):
            self.video(ziel.name,next(quellen))
        with patch.object(zentrale.flux,'bewegen',side_effect=animiere) as wan:
            zentrale.Zentrale.lebendig(z,p,s,Mock(),None,2)
            self.assertEqual(wan.call_count,2)
            self.assertEqual(s['datei'],wan.call_args.args[2].name)
            self.assertNotIn('bildwarnung',s)
            self.assertEqual(s['dateien'],['bild.png',s['datei']])


    def test_kurzfilm(self):
        out=self.out
        p=autor.leer('strich')
        clip=self.video('Clip-test.mp4','testsrc2=s=180x320:r=24',.65)
        p['szenen']=[autor.szene(text='Kurzer Test',datei=clip.name)]
        run('-f','lavfi','-i','sine=frequency=450:duration=2','-ar',48000,out/'Stimme.wav')
        run('-i',out/'Stimme.wav',out/'Ton.wav')
        film.untertitel(p,out,[0,2])
        film.rechne(p,out,out,[0,2],None,None,30)
        self.assertTrue((out/'Pruefung.txt').is_file())
        # Im letzten Drittel ist die Aufnahme vorbei. Oben bleibt die Kamera aktiv.
        run('-ss',1.35,'-i',out/'Film.mp4','-vf','crop=1080:600:0:0,scale=180:100','-an',out/'Ende.mp4')
        import subprocess
        from produktion import ff,HIDDEN
        frames=subprocess.check_output([ff(),'-v','error','-i',str(out/'Ende.mp4'),'-pix_fmt','gray','-f','rawvideo','-'],creationflags=HIDDEN)
        self.assertGreater(sum(abs(a-b) for a,b in zip(frames[:18000],frames[-18000:])),18000)

    def test_lange_saetze_werden_geteilt(self):
        import array, math, tempfile, wave
        from pathlib import Path
        with tempfile.TemporaryDirectory() as o:
            wav = Path(o) / 's.wav'
            d = array.array('h', (0 if 1.3 < i / 8000 < 1.6 else int(9000 * math.sin(i / 6)) for i in range(round(8000 * 5.2))))
            with wave.open(str(wav), 'wb') as w:
                w.setnchannels(1); w.setsampwidth(2); w.setframerate(8000); w.writeframes(d.tobytes())
            t = sprechen.teile(wav, 0, 5.2, 'Entspann dich. Wir sind seit zehn Minuten über der Grenze.')
            self.assertEqual([x[2] for x in t], ['Entspann dich.', 'Wir sind seit zehn Minuten über der Grenze.'])
            self.assertTrue(1.3 < t[0][1] < 1.6 and t[0][1] == t[1][0] and t[1][1] == 5.2)
            self.assertEqual(len(sprechen.teile(wav, 0, 3.5, 'Kurz und gut.')), 1)


if __name__=='__main__':
    unittest.main()
