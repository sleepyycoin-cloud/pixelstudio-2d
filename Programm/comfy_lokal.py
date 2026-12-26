"""Local-only ComfyUI controller. The single model install is the only external request."""
import json,os,uuid,time,subprocess,hashlib,shutil,urllib.request as http,urllib.error,urllib.parse,io,socket,contextlib,tempfile
from pathlib import Path
from PIL import Image
from produktion import HOME,HIDDEN
ROOT=HOME/'Bildstudio'
NAME='sdxl_lightning_4step.safetensors'
DIGEST='e0d996ee0013e79d9d3561f50fcafb9a17e3ff07b780358e3b66d67932c4d490'
MODEL=ROOT/'models'/'checkpoints'/NAME
URL='https://huggingface.co/ByteDance/SDXL-Lightning/resolve/main/'+NAME
def installation():
    eigen=HOME/'engine-bild'/'ComfyUI'          # von einrichten.py angelegt
    if (eigen/'.fertig').is_file():return eigen/'.venv/Scripts/python.exe',eigen/'main.py'
    prefs=Path.home()/'AppData/Roaming/Comfy Desktop/installations.json'
    paths=[]
    if prefs.exists():
        paths=[Path(v['installPath']) for v in json.loads(prefs.read_text(encoding='utf-8-sig')) if v.get('installPath') and v.get('status')=='installed']
    paths.append(Path.home()/'AppData/Local/Comfy-Desktop/ComfyUI-Installs/ComfyUI')
    for p in paths:
        exe=p/'ComfyUI/.venv/Scripts/python.exe';app=p/'ComfyUI/main.py'
        if not exe.exists():exe=p/'standalone-env/python.exe'
        if exe.is_file() and app.is_file():return exe,app
    raise ValueError('ComfyUI fehlt noch. Starte einrichten.py laden comfyui oder installiere Comfy Desktop.')
def check_stop(stop):
    if stop.is_set():raise InterruptedError('Auftrag abgebrochen.')
def install(update,stop):
    installation()
    MODEL.parent.mkdir(parents=True,exist_ok=True)
    part=MODEL.with_suffix('.partial')
    if not MODEL.exists():
        for attempt in range(4):
            check_stop(stop)
            n=part.stat().st_size if part.exists() else 0
            if shutil.disk_usage(ROOT).free<7_300_000_000-n:raise ValueError('Nicht genug freier Speicher für SDXL Lightning.')
            update('Lade SDXL Lightning von Hugging Face …')
            try:
                req=http.Request(URL,headers={'Range':f'bytes={n}-'} if n else {})
                with http.urlopen(req,timeout=90) as r:
                    if r.status==200:n=0
                    elif r.status!=206 or not r.headers.get('Content-Range','').startswith(f'bytes {n}-'):
                        raise ValueError('Ungültiger Downloadbereich.')
                    total=n+int(r.headers.get('Content-Length') or 0)
                    prev=0
                    with part.open('ab' if n else 'wb') as f:
                        while chunk:=r.read(2**20):
                            check_stop(stop);f.write(chunk);n+=len(chunk)
                            if time.monotonic()-prev>.4:
                                update(f'SDXL Lightning   ·   {n/1e9:.2f} von 6,94 GB')
                                prev=time.monotonic()
                    if total and n<total:raise OSError('Download unterbrochen.')
                break
            except InterruptedError:raise
            except urllib.error.HTTPError as e:
                if e.code==416 and n:break
                if attempt==3:raise ValueError('Hugging Face antwortet mit HTTP '+str(e.code)+'. Erneut auf Modell einrichten klicken.') from e
                stop.wait(2+attempt)
            except OSError as e:
                if attempt==3:raise ValueError('Download unterbrochen. Zum Fortsetzen erneut einrichten. '+str(e)[:120]) from e
                stop.wait(2+attempt)
    src=MODEL if MODEL.exists() else part
    update('Prüfe die SHA-256-Prüfsumme …')
    with src.open('rb') as r:digest=hashlib.file_digest(r,'sha256').hexdigest()
    if digest!=DIGEST:
        if src==part:src.rename(src.with_name('Fehler-'+uuid.uuid4().hex[:8]+'.partial'))
        raise ValueError('Bildmodell weicht von der Hersteller-Prüfsumme ab. Bitte Download prüfen.')
    if src==part:part.replace(MODEL)
    return MODEL

def free_memory():
    try:
        r=subprocess.check_output(['nvidia-smi','--query-gpu=memory.free','--format=csv,noheader,nounits'],timeout=5,creationflags=HIDDEN,stderr=subprocess.DEVNULL)
        return int(r.splitlines()[0])
    except (OSError,ValueError,IndexError,subprocess.SubprocessError):return 0

def memory_limits():
    if os.name!='nt':return 999,999
    import ctypes
    values=(ctypes.c_ulonglong*8)()
    values[0]=64
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(values)):return 0,0
    return values[2]/2**30,values[4]/2**30

def wait_device(mode,update,stop):
    until=time.monotonic()+240
    while True:
        check_stop(stop)
        mem=free_memory()
        ram,commit=memory_limits()
        if mode!='CPU' and mem>=6200 and commit>=5:return False,mem
        if mode!='GPU' and ram>=9 and commit>=14:return True,mem
        if time.monotonic()>until:raise ValueError('Zu wenig freier Speicher. Entlade das Modell in Atomic Chat und versuche es erneut.')
        update(f'Warte auf Speicher · {mem} MiB VRAM frei. In Atomic „Unload from memory“ wählen. Danach geht es automatisch weiter.')
        stop.wait(3)

def workflow(text,seed,width,height):
    def node(kind,**inputs):return dict(class_type=kind,inputs=inputs)
    return {
        '1':node('CheckpointLoaderSimple',ckpt_name=NAME),
        '2':node('CLIPTextEncode',clip=['1',1],text=text),
        '3':node('CLIPTextEncode',clip=['1',1],text=''),
        '4':node('EmptyLatentImage',width=width,height=height,batch_size=1),
        '5':node('KSampler',model=['1',0],positive=['2',0],negative=['3',0],latent_image=['4',0],
                 seed=seed,steps=4,cfg=1.,sampler_name='euler',scheduler='sgm_uniform',denoise=1.),
        '6':node('VAEDecode',samples=['5',0],vae=['1',2]),
        '7':node('PreviewImage',images=['6',0])}

class NoRedirect(http.HTTPRedirectHandler):
    def redirect_request(self,*a):raise ValueError('ComfyUI-Umleitung verweigert.')
def local(port,route,data=None,timeout=12,raw=False):
    req=http.Request('http://127.0.0.1:'+str(port)+'/'+route,json.dumps(data).encode() if data is not None else None,{'Content-Type':'application/json'})
    try:
        with http.build_opener(http.ProxyHandler({}),NoRedirect()).open(req,timeout=timeout) as r:
            if raw:return r.read(32*1024**2)
            return json.load(r)
    except urllib.error.HTTPError as ex:
        raise ValueError('ComfyUI HTTP '+str(ex.code)+'  '+ex.read(350).decode(errors='replace')) from ex

def process_group(proc):
    """Keep the Windows venv launcher and its Python interpreter together."""
    if os.name!='nt':return None
    import ctypes as c
    from ctypes import wintypes as w
    kernel=c.WinDLL('kernel32',use_last_error=True)
    kernel.CreateJobObjectW.restype=w.HANDLE
    kernel.CreateJobObjectW.argtypes=[w.LPVOID,w.LPCWSTR]
    kernel.SetInformationJobObject.argtypes=[w.HANDLE,c.c_int,w.LPVOID,w.DWORD]
    kernel.AssignProcessToJobObject.argtypes=[w.HANDLE,w.HANDLE]
    kernel.CloseHandle.argtypes=[w.HANDLE]
    handle=kernel.CreateJobObjectW(None,None)
    if not handle:raise c.WinError(c.get_last_error())
    # JOBOBJECT_EXTENDED_LIMIT_INFORMATION, KillOnJobClose, Win64.
    info=c.create_string_buffer(144 if c.sizeof(w.HANDLE)==8 else 112)
    w.DWORD.from_buffer(info,16).value=0x2000
    if not kernel.SetInformationJobObject(handle,9,c.byref(info),len(info)) or not kernel.AssignProcessToJobObject(handle,int(proc._handle)):
        e=c.get_last_error();kernel.CloseHandle(handle)
        raise c.WinError(e)
    return lambda:kernel.CloseHandle(handle)

@contextlib.contextmanager
def session(mode,update,stop):
    exe,app=installation()
    if not MODEL.is_file():raise ValueError('Bitte zuerst SDXL Lightning einrichten.')
    cpu,mem=wait_device(mode,update,stop)
    device='CPU' if cpu else 'GPU'
    update(f'ComfyUI startet lokal   ·   {device}   ·   {mem} MiB VRAM frei')
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    log=ROOT/'ComfyUI.log'
    with tempfile.TemporaryDirectory(dir=ROOT,prefix='Sitzung-',ignore_cleanup_errors=True) as tmp,log.open('wb') as out:
        cmd=[str(exe),'-s',str(app),'--base-directory',tmp,'--models-directory',str(MODEL.parent.parent),
            '--listen','127.0.0.1','--port',str(port),'--disable-auto-launch','--disable-all-custom-nodes',
            '--offline','--disable-metadata','--database-url','sqlite:///:memory:','--preview-method','none']
        cmd+=['--cpu'] if cpu else ['--reserve-vram','1.2']
        env={**os.environ,'PYTHONUTF8':'1','PYTHONDONTWRITEBYTECODE':'1','HF_HUB_OFFLINE':'1','OMP_NUM_THREADS':str(min(8,os.cpu_count() or 4))}
        proc=subprocess.Popen(cmd,cwd=app.parent,stdin=subprocess.DEVNULL,stderr=subprocess.STDOUT,stdout=out,env=env,creationflags=HIDDEN)
        close_group=None
        try:
            close_group=process_group(proc)
            start=time.monotonic()
            until=start+210
            next_notice=start+15
            while True:
                check_stop(stop)
                if proc.poll() is not None:
                    raise ValueError('ComfyUI konnte nicht starten. '+log.read_text(encoding='utf8',errors='replace')[-420:])
                if time.monotonic()>until:raise ValueError('ComfyUI ist nach 210 Sekunden noch nicht bereit. Starte Pixelstudio über die Desktop-Verknüpfung erneut. Details in Bildstudio/ComfyUI.log.')
                if time.monotonic()>next_notice:
                    update(f'ComfyUI startet auf {device} · Warte auf lokalen Bildserver (max. 210 s)')
                    next_notice=time.monotonic()+15
                try:
                    if 'system' in local(port,'system_stats',timeout=2):break
                except (OSError,urllib.error.URLError):pass
                stop.wait(.5)
            if NAME not in local(port,'models/checkpoints'):raise ValueError('ComfyUI erkennt das installierte Modell nicht.')
            yield port,device,proc
        finally:
            if close_group:close_group()
            if proc.poll() is None:
                if not close_group:proc.terminate()
                try:proc.wait(12)
                except subprocess.TimeoutExpired:proc.kill();proc.wait()
def render(server,graph,stop):
    port,device,proc=server
    check_stop(stop)
    result=local(port,'prompt',dict(prompt=graph,client_id=uuid.uuid4().hex))
    job=result['prompt_id']
    until=time.monotonic()+1200
    while time.monotonic()<until:
        check_stop(stop)
        if proc.poll() is not None:raise ValueError('ComfyUI wurde beendet. Siehe Bildstudio/ComfyUI.log.')
        entry=local(port,'history/'+job).get(job)
        if entry:
            status=entry.get('status',{})
            if status.get('status_str')=='error':
                reason=next((str(v.get('exception_message','')) for k,v in status.get('messages',[]) if k=='execution_error'),'')
                raise ValueError('ComfyUI konnte das Bild nicht berechnen. '+reason[:330])
            images=entry.get('outputs',{}).get('7',{}).get('images',[])
            if not images:raise ValueError('ComfyUI hat kein Bild geliefert.')
            info=images[0]
            args=urllib.parse.urlencode({k:info[k] for k in ('filename','subfolder','type')})
            data=local(port,'view?'+args,raw=True,timeout=45)
            with Image.open(io.BytesIO(data)) as im:
                spec=graph['4']['inputs']
                if im.size!=(spec['width'],spec['height']):raise ValueError('Ungültige Bildgröße.')
                pic=im.convert('RGB')
                if max(b-a for a,b in pic.getextrema())<15:raise ValueError('Leeres Bild erhalten. Bitte CPU oder anderen Bildwunsch testen.')
                return pic
        stop.wait(.65)
    raise ValueError('ComfyUI hat das Zeitlimit erreicht.')


