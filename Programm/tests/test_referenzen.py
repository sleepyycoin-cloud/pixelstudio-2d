import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import autor


class Referenzen(unittest.TestCase):
    def test_regie_pro_stil(self):
        for stil in autor.STILE:
            for eigen in (True, False):
                with self.subTest(stil=stil, eigentext=eigen):
                    text, bild = autor.auftrag(autor.leer(stil), eigen).split('FELDER:', 1)
                    for key, regel in autor.TAKT.items():
                        self.assertEqual(regel in text, key == stil and not eigen)
                        self.assertNotIn(regel, bild)
                    for key, regel in autor.BILDREGIE.items():
                        self.assertEqual(regel in bild, key == stil)
                        self.assertNotIn(regel, text)


if __name__ == '__main__':
    unittest.main()
