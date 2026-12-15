import json
import secrets
from pathlib import Path

APP=Path(__file__).resolve().parent.parent
def runtime_root():
    config=APP/'runtime-location.json'
    return Path(json.loads(config.read_text(encoding='utf-8'))['data_root']) if config.exists() else APP/'runtime'

def auth_headers():
    key=runtime_root()/'model-api-key.txt'
    return {'Authorization':'Bearer '+key.read_text(encoding='utf-8').strip()} if key.exists() else {}

def command():
    r=runtime_root();r.mkdir(parents=True,exist_ok=True)
    key=r/'model-api-key.txt'
    if not key.exists():key.write_text(secrets.token_urlsafe(32),encoding='utf-8')
    exe=r/'llama/llama-server.exe'
    model=r/'models/blobs/sha256-3e4cb14174460404e7a233e531675303b2fbf7749c02f91864fe311ab6344e4f'
    if not exe.exists() or not model.exists():raise RuntimeError('Local model files missing. See LOCAL-SETUP.txt.')
    return [str(exe),'-m',str(model),'--host','127.0.0.1','--port','11435','--alias','qwen3:4b',
            '--jinja','--chat-template-file',str(r/'qwen3-chat.jinja'),
            '--chat-template-kwargs','{"enable_thinking":false}',
            '-c','8192','-np','1','--threads','4','--reasoning','off','--reasoning-budget','0',
            '--api-key-file',str(key),'--cors-origins','localhost','--no-webui']
