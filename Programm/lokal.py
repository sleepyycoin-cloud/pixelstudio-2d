"""Sprach-Engine (audio.cpp) und Stimmmodell (Qwen3-TTS). Werden beim ersten Bedarf geladen und per SHA-256 geprüft."""
from pathlib import Path
import os,hashlib,json,zipfile,subprocess,re,sys,urllib.request as http,shutil
HOME=Path(__file__).resolve().parent
os.chdir(HOME)
def sha(p):
 with open(p,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def get(url,name,digest):
 p=Path(name)
 if p.exists() and sha(p)==digest:return
 tmp=p.with_suffix('.partial')
 print('Download',name,flush=True)
 with http.urlopen(url,timeout=180) as src,open(tmp,'wb') as out:
  for i,chunk in enumerate(iter(lambda:src.read(1024**2),b'')):
   out.write(chunk)
   if i%100==0:print(i,'MiB',flush=True)
 if sha(tmp)!=digest:raise ValueError('Prüfsumme falsch. Download erneut starten.')
 tmp.replace(p)
from functools import lru_cache
@lru_cache(maxsize=1)
def engine():
 if sys.platform=='win32':
  if not Path('engine/ready').exists():
   get('https://github.com/0xShug0/audio.cpp/releases/download/v0.9.8-mr3-acemusic/audio-v0.9.8-mr3-acemusic-bin-windows-x64-cpu-portable.zip','audio.zip','a124ca7aa72a06384d69088bd8473320f45f787d2446cc34e975db6d57b49786')
   with zipfile.ZipFile('audio.zip') as z:z.extractall('engine')
   Path('engine/ready').touch()
  exe=next(Path('engine').rglob('audiocpp_cli.exe'))
 else:exe=Path('engine/audiocpp_cli')
 get('https://huggingface.co/audio-cpp/audio.cpp-gguf/resolve/main/Qwen3-TTS-12Hz-1.7B-VoiceDesign-GGUF/qwen3-tts-12hz-1.7b-voicedesign-q8_0.gguf','qwen.gguf','b86e03d1d2077bbaed157ab7a7fc646c3e309e69afa52c5e1c86b622b4715057')
 return str(exe.resolve())
