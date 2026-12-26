import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from PIL import Image
import autor,film,zentrale
from produktion import run


class Kontrolle(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.d=Path(tmp.name)
        self.z=object.__new__(zentrale.Zentrale)
        self.z.bild=Mock()
        self.z.speichern=Mock()
        self.z.merke_fehler=Mock()

    def video(self,name,art,zeit=2):
        run('-f','lavfi','-i',art+':s=180x320:r=24','-t',zeit,'-c:v','libx264','-pix_fmt','yuv420p',self.d/name)
        return self.d/name

    def pruefe(self,p,stop=None):
        return self.z.qualitaet(p,self.d,self.d,[i*2 for i in range(len(p['szenen'])+1)],Mock(),stop)

    def test_ffmpeg(self):
        self.assertIn('schwarz',film.materialprobe(self.video('Clip-a.mp4','color=c=black'),2))
        self.assertIn('eingefroren',film.materialprobe(self.video('Clip-b.mp4','color=c=blue'),2))
        self.assertIn('früh',film.materialprobe(self.video('Blender-c.mp4','color=c=blue',.6),2))
        self.assertFalse(film.materialprobe(self.video('Sprech-d.mp4','testsrc2=duration=2'),2))

    def test_nur_bessere_und_maximal_zwei(self):
        p=autor.leer('strich')
        Image.new('RGB',(90,160),'black').save(self.d/'KI-alt.jpg')
        p['szenen']=[autor.szene(datei='KI-alt.jpg',dateien=['KI-alt.jpg']) for _ in range(5)]
        p['szenen'][0]['eigen']=True
        p['szenen'][1]['bild_en']='!black'
        def generiere(text,pfad,*args):
            Image.new('RGB',(90,160),'orange' if self.z.bild.bild.call_count==1 else 'black').save(pfad)
        self.z.bild.bild.side_effect=generiere
        self.z.bild.mit_flux.return_value=False
        self.z.root=self.d
        self.z.sperre=threading.RLock()
        self.z.ordner=lambda p:self.d
        r=self.pruefe(p)
        self.assertEqual(self.z.bild.bild.call_count,2)
        self.assertEqual([x['szene'] for x in r['behoben']],[3])
        self.assertEqual([x['szene'] for x in r['material']],[1,2,4,5])
        self.assertEqual(p['szenen'][2]['dateien'][0],'KI-alt.jpg')
        self.assertEqual(p['szenen'][3]['datei'],'KI-alt.jpg')
        self.z.speichern.assert_not_called()

    def test_stopp(self):
        p=autor.leer('strich')
        p['szenen']=[autor.szene(datei='KI-alt.jpg')]
        stop=threading.Event()
        stop.set()
        with self.assertRaises(zentrale.Abbruch):self.pruefe(p,stop)


if __name__=='__main__':unittest.main()
