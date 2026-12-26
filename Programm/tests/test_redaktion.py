"""Lokale Regressionstests ohne Modelle, Netzwerk oder Render."""
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import autor, bilder, film, sprechen, tempfile, wave
from stile import STILE


def daten(rollen):
    return {'szenen': [{'rolle': r, 'text': f'Das ist Satz {i}.', 'bild': 'Foto', 'aktion': autor.AKTIONEN[i % len(autor.AKTIONEN)]}
                        for i, r in enumerate(rollen)]}


class Redaktion(unittest.TestCase):

    def test_schal(self):
        p=autor.leer('strich')
        p['figuren']=autor.feste(p)
        s=autor.szene(bild_en='Stick figure A presses the button')
        self.assertIn('red scarf',bilder.prompt(p,s))
        self.assertEqual(bilder.besetzung(p,s),p['figuren'][:1])

    def test_gleich_lange_aufnahmen(self):
        with tempfile.TemporaryDirectory() as tmp:
            pfad=Path(tmp)/'Test.wav'
            with wave.open(str(pfad),'wb') as w:
                w.setparams((1,2,48000,0,'NONE','NONE'))
                w.writeframes(bytes(96000)+bytes([1])*96000)
            self.assertNotEqual(sprechen.toncode(pfad,0,1),sprechen.toncode(pfad,1,2))


    def test_frucht_ohne_mensch(self):
        p=autor.leer('frucht')
        p['figuren']=[dict(rolle='A',name='Ben',frucht='pineapple',aussehen='early forties, dark hair, olive jacket'),
                      dict(rolle='B',name='Lena',frucht='peach',aussehen='late twenties, rust cardigan')]
        s=autor.szene(rolle='B',bild_en='Lena, peach woman, looks at Ben')
        text=bilder.prompt(p,s)
        self.assertIn('peach',text)
        self.assertIn('rust cardigan',text)
        self.assertNotRegex(text,r'woman|twenties|pineapple|Ben|villa|foreground speaker')
        self.assertNotIn('woman',bilder.motiv(p,s))
        s['bild_en']='!Frei gewähltes Bild'
        self.assertEqual(bilder.prompt(p,s),'Frei gewähltes Bild')


    def test_fruchtprobe_versuchslimit(self):
        for werte,ziel,warnung in [([.2],'alt',False),([1.5,.4],'neu',False),
                                   ([1.5,1.1],'neu',True),([1.1,1.8],'alt',True)]:
            neu=Mock(return_value='neu')
            with patch.object(sprechen,'bildwechsel',side_effect=werte):
                clip,hinweis=sprechen.fruchtprobe('foto','alt',2,neu,Mock())
            self.assertEqual((clip,bool(hinweis)),(ziel,warnung))
            self.assertEqual(neu.call_count,len(werte)-1)
        with patch.object(sprechen,'bildwechsel',return_value=1.5):
            clip,hinweis=sprechen.fruchtprobe('foto','alt',2,Mock(side_effect=ValueError()),Mock())
            self.assertEqual(clip,'alt')
            self.assertTrue(hinweis)

    def test_fruchtprobe_mit_video(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)
            film.Image.new('RGB',(90,160),'black').save(out/'bild.png')
            for farbe in ('black','red'):
                film.run('-f','lavfi','-i',f'color={farbe}:s=180x320:r=24:d=1','-c:v','libx264',out/(farbe+'.mp4'))
            self.assertLess(sprechen.bildwechsel(out/'bild.png',out/'black.mp4',1),1)
            self.assertGreater(sprechen.bildwechsel(out/'bild.png',out/'red.mp4',1),1)

    def test_formate(self):
        for stil, st in STILE.items():
            with self.subTest(stil=stil):
                p = autor.leer(stil)
                self.assertIn(autor.BOGEN[stil], autor.auftrag(p))
                if st['art'] == 'dialog':
                    sz = autor.schema(p)['properties']['szenen']['items']['properties']
                    self.assertEqual(sz['rolle']['enum'], ['A', 'B'])
                    with self.assertRaises(ValueError):
                        autor.uebernehmen(p, daten('ABCA'))
                    autor.uebernehmen(p, daten('BABA'))
                    self.assertEqual(len(p['figuren']), 2)
                elif st['art'] == 'erzaehler':
                    autor.uebernehmen(p, daten('ABCA'))
                    self.assertEqual({s['rolle'] for s in p['szenen']}, {'A'})
                else:
                    self.assertNotIn('Erzählstimme', autor.auftrag(p))

    def test_klarheit(self):
        for stil in STILE:
            p = autor.leer(stil)
            p['idee'] = 'Keine Auflösung aus der Vorlage verraten'
            p['szenen'] = [autor.szene(text='Tonspur', bild='Die Tür geht auf.')]
            ki = Mock()
            ki.frage.return_value = json.dumps(dict(inhalt='Die Tür öffnet sich.', luecke=''))
            self.assertEqual(autor.verstaendlich(ki,p,Mock(),None),'')
            frage = ki.frage.call_args.args[1]
            self.assertNotIn(p['idee'], frage)
            self.assertEqual('Tonspur' in frage, STILE[stil]['art'] != 'stumm')

    def test_neufassung(self):
        p = autor.leer('erklaer')
        p['idee'] = 'Warum klebt der Deckel?'
        with patch.object(autor, 'entwurf', side_effect=lambda ki,q,*a:q.copy()) as schreiben:
            ki = Mock()
            schlecht = json.dumps(dict(inhalt='Deckel', luecke='Szene 2 erklärt die Ursache nicht.'))
            ki.frage.side_effect = [schlecht,json.dumps(dict(inhalt='Deckel', luecke=''))]
            autor.schreiben(ki,p,Mock(),None)
            self.assertIn('Ursache', schreiben.call_args.args[1].get('_luecke',''))
            self.assertEqual(schreiben.call_count,2)
            self.assertNotIn('_luecke',p)
            # Bleibt die Lücke, werden die Sätze gezielt repariert statt abzubrechen
            p['szenen'] = [autor.szene(text='Er klebt.')]
            neu = json.dumps(dict(texte=['Der Deckel klebt wegen Zucker.']))
            gut = json.dumps(dict(inhalt='Zucker klebt.', luecke=''))
            ki.frage.side_effect = [schlecht, schlecht, neu, gut]
            autor.schreiben(ki,p,Mock(),None)
            self.assertEqual(p['szenen'][0]['text'],'Der Deckel klebt wegen Zucker.')
            self.assertNotIn('hinweis_skript',p)
            ki.frage.side_effect = [schlecht, schlecht, neu, schlecht]
            autor.schreiben(ki,p,Mock(),None)
            self.assertIn('Szene 2',p['hinweis_skript'])


    def test_drehbuecher_vollstaendig(self):
        import drehbuecher, stile
        self.assertEqual(set(drehbuecher.BUECHER), set(stile.STILE))
        for stil, liste in drehbuecher.BUECHER.items():
            for buch in liste:
                p = drehbuecher.einsetzen(autor.leer(stil), buch)
                dialog = stile.STILE[stil]['art'] == 'dialog'
                texte = [z[2] if dialog else z[0] for z in buch['zeilen']]
                self.assertEqual([s['text'] for s in p['szenen'] if not s.get('cta')], texte, stil)
                self.assertEqual(bool(p['szenen'][-1].get('cta')), stil != 'nostalgie')
                self.assertTrue(p['titel'] and p['cover'] and '#' in p['tiktok'])
        self.assertIsNone(drehbuecher.naechstes('real', ['real/julia']))


if __name__ == '__main__':
    unittest.main()
