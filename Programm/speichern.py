"""JSON sicher schreiben: erst temporär, dann ersetzen."""
import json,time,uuid
from pathlib import Path
def sichern(path,data):
    p=Path(path);tmp=p.with_name('.'+p.stem+'-'+uuid.uuid4().hex[:8]+'.tmp')
    tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')
    for delay in (0,.025,.05,.1,.2,.4,.6):
        if delay:time.sleep(delay)
        try:
            tmp.replace(p)
            return
        except PermissionError:
            if delay==.6:raise ValueError('Windows blockiert das Speichern. Sicherung liegt unter '+str(tmp))
