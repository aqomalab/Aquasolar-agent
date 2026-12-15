"""AquaSolar desktop window; starts local-only services without console windows."""
import re
import sys
import json
import subprocess
import threading
import urllib.parse
import urllib.request
from aquasolar.local_runtime import runtime_root, command, auth_headers
from pathlib import Path

ROOT=Path(__file__).resolve().parent
DOWNLOAD=re.compile(r'/api/runs/[0-9a-f]{32}/(report|report_md|csv|json|hourly/[A-Za-z0-9._-]{1,120})')

class Api:
    """Download buttons call save() through pywebview: the file is fetched from this window's own server and written
    where the user picks in a Save dialog. This does not depend on the embedded browser's download support."""
    def __init__(self):self._window=None;self._base=None  # underscore: pywebview does not expose these to the page
    def save(self,path):
        try:
            if not isinstance(path,str) or not DOWNLOAD.fullmatch(path):return {'error':'Not a download link.'}
            with urllib.request.urlopen(self._base.rstrip('/')+path,timeout=120) as r:
                body=r.read();disposition=r.headers.get('Content-Disposition','')
            utf=re.search(r"filename\*=UTF-8''([^;]+)",disposition);plain=re.search(r'filename="([^"]+)"',disposition)
            name=urllib.parse.unquote(utf.group(1)) if utf else plain.group(1) if plain else path.rsplit('/',1)[-1]
            kind=getattr(getattr(webview,'FileDialog',None),'SAVE',None) or getattr(webview,'SAVE_DIALOG')
            chosen=self._window.create_file_dialog(kind,save_filename=name)
            if isinstance(chosen,(list,tuple)):chosen=chosen[0] if chosen else None
            if not chosen:return {'cancelled':True}
            Path(chosen).write_bytes(body)
            return {'ok':True,'path':str(chosen)}
        except Exception as exc:
            return {'error':str(exc)[:300]}
def get(url):
    with urllib.request.urlopen(urllib.request.Request(url,headers=auth_headers() if ':11435/' in url else {}),timeout=2) as r:return json.load(r)

def main():
    global webview
    import webview
    from app import Handler, ThreadingHTTPServer
    runtime=runtime_root();runtime.mkdir(exist_ok=True)
    try:get('http://127.0.0.1:11435/health')
    except urllib.error.HTTPError as exc:
        if exc.code!=503:raise
    except Exception:
        # The local model is optional: without its files the app still runs (cloud model or research workspace).
        try:
            cmd=command()
            log=(runtime/'llama-service.log').open('ab')
            subprocess.Popen(cmd,stdout=log,stderr=log,creationflags=subprocess.CREATE_NO_WINDOW)
        except (RuntimeError,OSError):pass
    # A newer version never reuses an older background server (it may run old code).
    for port in (8765,8767,8768,8769,8770,8771,8772,8773,8774):
        url=f'http://127.0.0.1:{port}/'
        try:
            c=get(url+'api/config')
            if c.get('version')=='0.5.0':break
        except (urllib.error.URLError,ValueError):
            try:
                server=ThreadingHTTPServer(('127.0.0.1',port),Handler)
            except OSError:continue
            threading.Thread(target=server.serve_forever,daemon=True).start();break
    else:raise RuntimeError('AquaSolar ports are busy; close older instances and retry.')
    try:(ROOT/'data').mkdir(exist_ok=True);(ROOT/'data'/'desktop-url.txt').write_text(url,encoding='utf-8')  # where this window's server answers
    except OSError:pass
    webview.settings['ALLOW_DOWNLOADS']=True  # report, CSV, JSON and hourly-data buttons open a Save dialog (off by default in pywebview)
    api=Api();api._base=url
    api._window=webview.create_window('AquaSolar AI',url+'?desktop=1',width=1200,height=820,min_size=(800,600))  # downloads open in the default browser
    webview.start(gui='edgechromium',private_mode=False,storage_path=str(runtime/'webview-profile'))

if __name__=='__main__':
    try:main()
    except Exception as exc:
        import ctypes
        import traceback
        try:(ROOT/'desktop-startup-error.log').write_text(traceback.format_exc(),encoding='utf-8')
        except OSError:pass
        ctypes.windll.user32.MessageBoxW(0,str(exc),'AquaSolar startup',0x10)
        sys.exit(1)
