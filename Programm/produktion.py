"""Pfade und FFmpeg."""
from lokal import *
EXPORT=Path.home()/'Desktop'/'Pixelstudio Exporte'
HIDDEN=getattr(subprocess,'CREATE_NO_WINDOW',0)
def ff():
 if shutil.which('ffmpeg'):return shutil.which('ffmpeg')
 local=next((Path.home()/'AppData/Local/Microsoft/WinGet/Packages').glob('Gyan.FFmpeg*/**/bin/ffmpeg.exe'),None)
 if local:return str(local)
 import imageio_ffmpeg
 return imageio_ffmpeg.get_ffmpeg_exe()
def run(*a):
 proc=subprocess.run([ff(),'-y','-loglevel','error',*map(str,a)],stderr=subprocess.PIPE,creationflags=HIDDEN)
 if proc.returncode:raise ValueError('FFmpeg: '+proc.stderr.decode('utf8','replace')[-420:])
