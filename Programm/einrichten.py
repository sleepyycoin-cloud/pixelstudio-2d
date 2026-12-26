"""Richtet Pixelstudio ein. Gedacht für KI-Assistenten und Menschen, siehe EINRICHTEN.md. Braucht nur Python, keine Pakete.
  python einrichten.py pruefen                         zeigt als JSON, was da ist und was fehlt
  python einrichten.py laden stimme                    audio.cpp und Qwen3-TTS
  python einrichten.py laden textengine                llama.cpp (llama-server)
  python einrichten.py laden text --repo A/B --datei X.gguf    ein Textmodell deiner Wahl von Hugging Face
  python einrichten.py laden comfyui [--torch-index URL]       ComfyUI mit eigener Python-Umgebung
  python einrichten.py laden bild                      SDXL Lightning
  python einrichten.py laden sprechen                  Kandinsky 6 Lite für sprechende Figuren
Jeder Schritt darf wiederholt werden. Fertiges wird übersprungen, Abgebrochenes fortgesetzt."""
import argparse,hashlib,json,platform,re,shutil,subprocess,sys,threading,urllib.request as http,zipfile
from pathlib import Path
import comfy_lokal as cl,ki,lokal,modelle
from produktion import HOME
TORCH='https://download.pytorch.org/whl/cu130'
def sag(*a):print(*a,flush=True)
def grafik():
    try:r=subprocess.run(['nvidia-smi','--query-gpu=name,memory.total,driver_version','--format=csv,noheader,nounits'],capture_output=True,text=True,timeout=10)
    except (OSError,subprocess.SubprocessError):return None
    if r.returncode or ',' not in r.stdout:return None
    name,mib,treiber=r.stdout.splitlines()[0].rsplit(',',2);return dict(name=name.strip(),vram_gb=round(int(mib)/1024,1),treiber=treiber.strip())
def pruefen():
    try:comfy=str(cl.installation()[1])
    except (ValueError,OSError):comfy=''
    text=[m[0] for m in ki.modelle()];g=grafik();ram=cl.memory_limits()[0]
    da=dict(textengine=bool(ki.programme()),text=bool(text),stimme=(HOME/'qwen.gguf').is_file() and (HOME/'engine/ready').is_file(),comfyui=bool(comfy),bild=cl.MODEL.is_file(),sprechen=modelle.fertig('kandinsky'))
    try:
        eigener=ki.KI({}).atomic()
    except Exception:eigener=''
    noetig=[k for k in ('textengine','text','stimme','comfyui','bild') if not da[k] and not (eigener and k in('textengine','text'))]
    return dict(system=platform.platform(),windows=sys.platform=='win32',python=platform.python_version(),grafikkarte=g,ram_frei_gb=round(ram,1) if ram<999 else None,platz_frei_gb=round(shutil.disk_usage(HOME).free/1e9),
        vorhanden=da,textmodelle=text,lokaler_ki_server=eigener,comfyui=comfy,fehlt=noetig,optional=[] if da['sprechen'] else ['sprechen'],bereit=not noetig)
def holen(url,ziel,summe=''):
    """Datei laden und prüfen. summe: sha256 als Hexzahl, soweit der Anbieter eine nennt."""
    if not url.startswith('https://github.com/'):raise ValueError('Unerwartete Adresse: '+url)
    ziel.parent.mkdir(parents=True,exist_ok=True);tmp=ziel.with_suffix('.partial');sag('Lade',url)
    with http.urlopen(http.Request(url,headers={'User-Agent':'Pixelstudio'}),timeout=120) as r,tmp.open('wb') as f:shutil.copyfileobj(r,f,2**20)
    if summe and lokal.sha(tmp)!=summe:tmp.unlink();raise ValueError('Prüfsumme falsch: '+ziel.name)
    tmp.replace(ziel);return ziel
def entpacken(archiv,ordner):
    ordner=ordner.resolve()
    with zipfile.ZipFile(archiv) as z:
        for n in z.namelist():
            if not (ordner/n).resolve().is_relative_to(ordner):raise ValueError('Unsicherer Pfad im Archiv.')
        z.extractall(ordner)
def releases(repo):
    with http.urlopen(http.Request(f'https://api.github.com/repos/{repo}/releases?per_page=30',headers={'User-Agent':'Pixelstudio'}),timeout=60) as r:return json.load(r)
def waehle_llama(liste,cuda,neu=True):
    """Neueste Veröffentlichung mit passender Windows-Datei. neu: Treiber kann CUDA 13. Gibt [(Name, Adresse, sha256)] zurück."""
    art=r'cuda-([\d.]+)' if cuda else r'(vulkan)'
    for rel in liste:
        dateien={a['name']:a for a in rel.get('assets',[])}
        haupt=sorted((m[1],n) for n in dateien if (m:=re.fullmatch(r'llama-.*-bin-win-'+art+r'-x64\.zip',n)) and not (cuda and not neu and m[1].startswith('13')))
        if not haupt:continue
        version,name=haupt[-1];namen=[name]
        if cuda:namen+=[n for n in dateien if n.startswith('cudart') and f'cuda-{version}-x64' in n]
        return [(n,dateien[n]['browser_download_url'],(dateien[n].get('digest') or '').removeprefix('sha256:')) for n in namen]
    raise ValueError('Keine passende llama.cpp-Datei gefunden. Lade llama-server.exe von github.com/ggml-org/llama.cpp/releases und entpack sie nach Programm/engine-text.')
def paket(key):
    lader=modelle.Lader();alt='';lader.starten(key)
    while lader.faden and lader.faden.is_alive():
        lader.faden.join(5);s=lader.stand[key]
        if s['text'] and s['text']!=alt:alt=s['text'];sag(alt)
    if lader.stand[key]['fehler']:raise ValueError(lader.stand[key]['fehler'])
def laden(was,repo='',datei='',torch=TORCH):
    if sys.platform!='win32' and was in('stimme','textengine','comfyui'):raise ValueError('Dieser Schritt geht nur unter Windows.')
    if was=='stimme':lokal.engine()
    elif was=='textengine':
        if ki.programme():return sag('Schon da:',ki.programme()[0])
        g=grafik()
        for name,url,summe in waehle_llama(releases('ggml-org/llama.cpp'),bool(g),not g or int(re.match(r'\d+',g['treiber'])[0])>=580):
            z=holen(url,ki.ENGINE/name,summe);entpacken(z,ki.ENGINE);z.unlink()
        if not list(ki.ENGINE.rglob('llama-server.exe')):raise ValueError('llama-server.exe fehlt im Archiv.')
    elif was=='text':
        if not re.fullmatch(r'[\w.-]+/[\w.-]+',repo) or not datei.endswith('.gguf') or '..' in datei:raise ValueError('Bitte --repo Name/Repo und --datei Modell.gguf angeben.')
        if '-of-' in datei:raise ValueError('Bitte ein Modell aus einer einzigen Datei wählen.')
        modelle.PAKETE['text']=dict(name=datei,zweck='Textmodell',dateien=[(repo,datei,'Text/'+Path(datei).name)]);paket('text')
    elif was=='comfyui':
        try:return sag('Schon da:',cl.installation()[1])
        except ValueError:pass
        ziel=HOME/'engine-bild';app=ziel/'ComfyUI';py=app/'.venv/Scripts/python.exe'
        if not (app/'main.py').is_file():
            z=holen('https://github.com/comfyanonymous/ComfyUI/archive/refs/heads/master.zip',ziel/'ComfyUI.zip');entpacken(z,ziel);z.unlink();next(ziel.glob('ComfyUI-*')).rename(app)
        fertig=app/'.fertig'          # erst am Ende gesetzt, damit ein Abbruch nicht als fertig gilt
        subprocess.run([sys.executable,'-m','venv',str(app/'.venv')],check=True)
        subprocess.run([str(py),'-m','pip','install','torch','torchvision','torchaudio','--extra-index-url',torch],check=True)
        subprocess.run([str(py),'-m','pip','install','-r',str(app/'requirements.txt')],check=True)
        r=subprocess.run([str(py),'-c','import torch;print(torch.__version__,torch.cuda.is_available())'],capture_output=True,text=True);sag('PyTorch',r.stdout.strip() or r.stderr[-300:])
        if r.returncode or grafik() and 'True' not in r.stdout:raise ValueError('PyTorch erkennt die Grafikkarte nicht. Aktuellen Befehl auf der ComfyUI-Seite nachsehen und mit --torch-index wiederholen.')
        fertig.touch()
    elif was=='bild':cl.install(sag,threading.Event())
    elif was=='sprechen':paket('kandinsky')
    sag('Fertig:',was)
if __name__=='__main__':
    if hasattr(sys.stdout,'reconfigure'):sys.stdout.reconfigure(encoding='utf8')
    a=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter);u=a.add_subparsers(dest='tat',required=True);u.add_parser('pruefen')
    l=u.add_parser('laden');l.add_argument('was',choices=['stimme','textengine','text','comfyui','bild','sprechen']);l.add_argument('--repo',default='');l.add_argument('--datei',default='');l.add_argument('--torch-index',default=TORCH)
    x=a.parse_args()
    try:
        if x.tat=='pruefen':sag(json.dumps(pruefen(),ensure_ascii=False,indent=2))
        else:laden(x.was,x.repo,x.datei,x.torch_index)
    except (ValueError,OSError,subprocess.CalledProcessError,InterruptedError) as ex:sag('FEHLER:',ex);sys.exit(1)
