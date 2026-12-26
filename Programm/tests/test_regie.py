import sys
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import autor, bilder, blender_lokal as bl, film


def plan(stil, aussehen, **szene):
    s=dict(wer=['A'],ort='nacht' if stil=='blocky' else 'dorf',aktion='steht',
           kamera='ran',gefuehl='neutral',requisite='nichts',text='Test')
    s.update(szene)
    return bl.spezifikation(dict(stil=stil,figuren=[dict(rolle='A',aussehen=aussehen)],szenen=[s]),[3])


class Regie(unittest.TestCase):


    def test_jahr(self):
        self.assertEqual(film.kurzjahr('*Neunzehnhundertfünfundzwanzig.*'),'*1925.*')
        self.assertEqual(film.kurzjahr('hunderttausend'),'hunderttausend')

    def test_foto(self):
        p=dict(stil='frucht',figuren=[dict(rolle='A',name='Nino',aussehen='Man, black jacket',frucht='orange')])
        s=dict(rolle='A',bild_en='Nino holds a small photo',text='Das ist mein Foto.',gefuehl='neutral')
        self.assertIn('wearing black jacket',bilder.prompt(p,s))
        self.assertIn('same orange-headed character',bilder.prompt(p,s))
        s.update(text='Das ist sein Foto.')
        self.assertNotIn('same orange-headed character',bilder.prompt(p,s))
        s.update(bild_en='!photo',text='Mein Foto')
        self.assertEqual(bilder.prompt(p,s),'photo')


if __name__=='__main__':
    unittest.main()
