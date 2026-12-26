"""Prüft die Einrichtung ohne Netz und ohne Modelle."""
import sys,tempfile,unittest,zipfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parents[1]))
import einrichten as E
def datei(n):return dict(name=n,browser_download_url='https://github.com/x/'+n,digest='sha256:'+'a'*64)
LISTE=[dict(assets=[datei('nightly-tag.txt')]),dict(assets=[datei(n) for n in ('cudart-llama-bin-win-cuda-12.4-x64.zip','cudart-llama-bin-win-cuda-13.4-x64.zip','cudart-llama-bin-win-cuda-13.4-arm64.zip','llama-b1-bin-win-cuda-12.4-x64.zip','llama-b1-bin-win-cuda-13.4-x64.zip','llama-b1-bin-win-cuda-13.4-arm64.zip','llama-b1-bin-win-vulkan-x64.zip')])]
class Einrichten(unittest.TestCase):
    def namen(self,*a):return [n for n,_,_ in E.waehle_llama(LISTE,*a)]
    def test_auswahl(self):
        self.assertEqual(self.namen(True),['llama-b1-bin-win-cuda-13.4-x64.zip','cudart-llama-bin-win-cuda-13.4-x64.zip'])
        self.assertEqual(self.namen(True,False),['llama-b1-bin-win-cuda-12.4-x64.zip','cudart-llama-bin-win-cuda-12.4-x64.zip'])
        self.assertEqual(self.namen(False),['llama-b1-bin-win-vulkan-x64.zip'])
        with self.assertRaises(ValueError):E.waehle_llama(LISTE[:1],True)
    def test_leer(self):
        s=E.pruefen();self.assertFalse(s['bereit']);self.assertIn('text',s['fehlt'])
    def test_eingaben(self):
        for repo,name in (('','a.gguf'),('a/b','a.exe'),('a/b','../a.gguf'),('a/b','x-00001-of-00002.gguf')):
            with self.assertRaises(ValueError):E.laden('text',repo,name)
        with self.assertRaises(ValueError):E.holen('https://example.com/x.zip',Path('x'))
    def test_archiv(self):
        with tempfile.TemporaryDirectory() as t:
            t=Path(t)
            with zipfile.ZipFile(t/'a.zip','w') as z:z.writestr('../boese.txt','x')
            with self.assertRaises(ValueError):E.entpacken(t/'a.zip',t/'ziel')
unittest.main()
