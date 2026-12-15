"""Loopback-only AquaSolar desktop web server."""
import argparse
import csv
import io
import json
import re
import secrets
import threading
import traceback
import unicodedata
import uuid
import webbrowser
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote, urlparse

from aquasolar.agent import Agent, BASELINE, report_html, report_markdown, validate_request
from aquasolar.providers import PublicClient
from aquasolar.workflow import parse_task, locate, discover, measure
from aquasolar.chat import ChatService, model_status, key_info, save_cloud_key

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
JOBS = {}
LOCK = threading.Lock()
TOKEN = secrets.token_urlsafe(32)
MAP_LOCK = threading.Lock()
MAP_CLIENT = None
CHAT = ChatService(DATA)


def run_job(config, run_id):
    job = JOBS[run_id]
    def log(tool, message, state="running"):
        with LOCK:
            job["events"].append({"time": datetime.now(timezone.utc).isoformat(), "tool": tool, "message": message, "state": state})
    try:
        result = Agent(DATA, log, lambda: job["cancel"]).run(config, run_id)
        if job["cancel"]:
            raise InterruptedError("Run cancelled")
        result["events"] = list(job["events"])
        folder = DATA / "runs" / run_id
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False), encoding="utf-8")
        (folder / "report.md").write_text(report_markdown(result), encoding="utf-8")
        with LOCK:
            job["status"] = result["status"]
    except InterruptedError:
        log("Cancelled", "Cancelled by user; no final report issued", "warning")
        job["status"] = "cancelled"
    except Exception as exc:
        log("Failed", str(exc), "error")
        job["status"] = "failed"
        (DATA / "logs").mkdir(parents=True, exist_ok=True)
        (DATA / "logs" / (run_id + ".txt")).write_text(traceback.format_exc(), encoding="utf-8")


def history_record(r):
    """One line of the saved-assessment list: where it came from and its headline numbers."""
    c = r["config"]
    if str(c.get("prompt", "")).startswith("Conversation tool assessment"):
        origin = "chat"
    elif c["source"] == "demo":
        origin = "demo"
    elif c["source"] == "live":
        origin = "workspace_search"
    elif c.get("map_context"):
        origin = "workspace_map"
    else:
        origin = "geojson"
    modeled = [x for x in r.get("conclusions", []) if x.get("annual_mwh")]
    best = max(modeled, key=lambda x: x["annual_mwh"]) if modeled else None
    return {"id": r["id"], "region": c["region"], "source": c["source"], "created_at": r["created_at"],
            "origin": origin, "mode": c["mode"], "target_mwp": c["target_mwp"] if c["mode"] == "B" else None,
            "sites": len(r.get("sites", [])), "modeled_sites": len(modeled),
            "best": {"name": best["name"], "mwp": best["modeled_project_mwp"], "annual_mwh": best["annual_mwh"]} if best else None,
            "has_economics": any(x.get("economics") for x in r.get("sites", []))}


def download_name(result, kind, ext):
    """A different, readable file name per assessment: AquaSolar-<kind>-<best site or region>-<date>-<run id>.<ext>."""
    sites = [x for x in result.get("sites", []) if x.get("solar")] or result.get("sites", [])
    best = max(sites, key=lambda x: (x.get("solar") or {}).get("annual_mwh") or 0)["name"] if sites else ""
    place = re.sub(r'[\\/:*?"<>|\s]+', "-", str(best or result.get("config", {}).get("region", ""))).strip("-.")[:40]
    parts = ["AquaSolar", kind, place, str(result.get("created_at", ""))[:10], str(result.get("id", ""))[:8]]
    return "-".join(x for x in parts if x) + "." + ext


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def send(self, data, content_type="application/json; charset=utf-8", status=200, filename=None):
        body = json.dumps(data, ensure_ascii=False, allow_nan=False).encode() if isinstance(data, (dict,list)) else data
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: https://tile.openstreetmap.org; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'")
        if filename:
            ascii_name = re.sub(r"-{2,}", "-", re.sub(r"[^A-Za-z0-9._()-]+", "-", unicodedata.normalize("NFKD", filename).encode("ascii", "ignore").decode())).strip("-") or "AquaSolar-download"
            self.send_header("Content-Disposition", f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(filename)}")
        self.end_headers()
        self.wfile.write(body)

    def allowed_host(self):
        return self.headers.get("Host") in (f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}")

    def do_GET(self):
        if not self.allowed_host():
            return self.send({"error":"Invalid host"}, status=403)
        path = urlparse(self.path).path
        if path == '/api/chat/model':
            return self.send({**model_status(), **key_info()})
        if path == '/api/chat/sessions':
            return self.send(CHAT.sessions())
        if path.startswith('/api/chat/job/') or path.startswith('/api/chat/session/'):
            try:
                return self.send(CHAT.status(path.split('/')[-1]) if '/job/' in path else CHAT.public_session(path.split('/')[-1]))
            except (ValueError, OSError):
                return self.send({'error':'Conversation not found'},status=404)
        if path == "/api/config":
            return self.send({"token": TOKEN, "baseline": BASELINE, "version": "0.5.0"})
        if path == "/api/history":
            records = []
            for file in sorted((DATA / "runs").glob("*/result.json"), key=lambda p:p.stat().st_mtime, reverse=True)[:100]:
                try:
                    records.append(history_record(json.loads(file.read_text(encoding="utf-8"))))
                except (OSError, ValueError, KeyError, TypeError, AttributeError):
                    continue  # a damaged run file must not hide the rest of the history
            return self.send(records)
        if path.startswith("/api/runs/"):
            parts = path.split("/")
            if len(parts) < 4 or not len(parts[3]) == 32 or any(c not in "0123456789abcdef" for c in parts[3]):
                return self.send({"error":"Unknown run"}, status=404)
            rid = parts[3]
            folder = DATA / "runs" / rid
            action = parts[4] if len(parts)>4 else "status"
            if action == "status":
                with LOCK:
                    job = JOBS.get(rid)
                    snapshot = {"status":job["status"],"events":list(job["events"])} if job else None
                if snapshot:
                    return self.send(snapshot)
                if (folder / "result.json").exists():
                    return self.send({"status":"complete","events":[]})
            if (folder / "result.json").exists():
                result = json.loads((folder / "result.json").read_text(encoding="utf-8"))
                if action == "result":
                    return self.send(result)
                if action == "report":  # a standalone web page: opens in any browser and prints to PDF
                    return self.send(report_html((folder / "report.md").read_text(encoding="utf-8")).encode("utf-8"), "text/html; charset=utf-8", filename=download_name(result, "report", "html"))
                if action == "report_md":
                    return self.send((folder / "report.md").read_bytes(), "text/markdown; charset=utf-8", filename=download_name(result, "report", "md"))
                if action == "json":
                    return self.send((folder / "result.json").read_bytes(), "application/json", filename=download_name(result, "audit", "json"))
                if action == "csv":
                    stream=io.StringIO()
                    writer=csv.writer(stream)
                    writer.writerow(["site","status","water_area_ha","scenario_limit_mwp","modelled_project_mwp","annual_energy_mwh","specific_yield_kwh_per_kwp","capacity_factor_pct","boundary_data","boundary_source","license"])
                    labels={"needs_review":"Needs review","desktop_eligible":"Desktop-eligible","excluded":"Excluded"}
                    kinds={"Proxy Data":"Mapped outline (OpenStreetMap), not surveyed","Simulated Data":"Synthetic test data","Estimated Data":"Estimated"}
                    def safe(value):
                        text=str(value)
                        return "'"+text if text.startswith(("=","+","-","@","\t","\r")) else text
                    for x in result["sites"]:
                        sol=x.get("solar") or {}
                        writer.writerow([safe(x["name"]),labels.get(x["status"],x["status"]),round(x["area_m2"]/1e4,2),round(x["scenario_capacity_mwp"],2),
                            round(x["project_mwp"],2) if sol else "",round(sol["annual_mwh"],1) if sol else "",round(sol["specific_yield_kwh_kwp"]) if sol else "",
                            round(sol["capacity_factor_dc"]*100,1) if sol else "",kinds.get(x.get("data_class"),x.get("data_class","")),safe(x["source"]),safe(x["license"])])
                    return self.send("\ufeff"+stream.getvalue(),"text/csv; charset=utf-8",filename=download_name(result, "sites", "csv"))
                if action == "hourly" and len(parts)==6:
                    name=parts[5]
                    if name in [x.get("hourly_file") for x in result["sites"]]:
                        return self.send((folder/name).read_bytes(),"text/csv; charset=utf-8",filename=download_name(result, "hourly", "csv"))
            return self.send({"error":"Run or artifact not found"},status=404)
        static={"/":"index.html","/style.css":"style.css","/app.js":"app.js"}
        if path in ('/vendor/leaflet.js','/vendor/leaflet.css'):
            return self.send((ROOT/'web'/path.lstrip('/')).read_bytes(), 'text/javascript' if path.endswith('.js') else 'text/css')
        if path in static:
            mime={"/":"text/html; charset=utf-8","/style.css":"text/css","/app.js":"text/javascript"}[path]
            return self.send((ROOT/"web"/static[path]).read_bytes(),mime)
        return self.send({"error":"Not found"},status=404)

    def do_POST(self):
        if not self.allowed_host() or self.headers.get("X-AquaSolar-Token") != TOKEN:
            return self.send({"error":"Request not authorized"},status=403)
        path=urlparse(self.path).path
        try:
            size=int(self.headers.get("Content-Length","0"))
            if not 0 < size <= 4*1024*1024:
                raise ValueError("Request must be between 1 byte and 4 MB")
            payload=json.loads(self.rfile.read(size))
            if not isinstance(payload, dict):
                raise ValueError("Request body must be an object")
            if path == '/api/open-download':  # desktop window fallback: let the default web browser download the file
                target=str(payload.get('path',''))
                if not re.fullmatch(r'/api/runs/[0-9a-f]{32}/(report|report_md|csv|json|hourly/[A-Za-z0-9._-]{1,120})',target):
                    raise ValueError('Not a download link')
                webbrowser.open(f'http://127.0.0.1:{self.server.server_port}{target}')
                return self.send({'ok':True})
            if path == '/api/chat/send':
                return self.send(CHAT.start(payload),status=202)
            if path == '/api/chat/key':
                if CHAT.busy():
                    raise ValueError('Wait for the running conversation to finish before changing the API key.')
                return self.send(save_cloud_key(payload.get('key')))
            if path == '/api/chat/archive':
                return self.send(CHAT.archive(payload.get('id')))
            if path == '/api/chat/cancel':
                CHAT.cancel(payload.get('id'))
                return self.send({'ok':True})
            if path in ('/api/map/plan','/api/map/discover','/api/map/measure'):
                if path=='/api/map/measure':return self.send(measure(payload))
                if not MAP_LOCK.acquire(blocking=False):return self.send({'error':'Map request already running; wait for it to finish'},status=409)
                try:
                    global MAP_CLIENT
                    if MAP_CLIENT is None:MAP_CLIENT=PublicClient(DATA/'map-cache')
                    if path=='/api/map/plan':
                        plan=parse_task(payload)
                        try:plan['locations']=locate(plan,MAP_CLIENT)
                        except RuntimeError as exc:plan.update(locations=[],location_error=str(exc))
                        return self.send(plan)
                    return self.send(discover(payload,MAP_CLIENT))
                finally:MAP_LOCK.release()
            if path=="/api/run":
                config=validate_request(payload)
                with LOCK:
                    if any(x["status"]=="running" for x in JOBS.values()):
                        return self.send({"error":"Another run is active; wait or cancel it"},status=409)
                    rid=uuid.uuid4().hex
                    JOBS[rid]={"status":"running","events":[],"cancel":False}
                threading.Thread(target=run_job,args=(config,rid),daemon=True).start()
                return self.send({"id":rid},status=202)
            if path=="/api/cancel":
                with LOCK:
                    if payload.get("id") in JOBS:
                        JOBS[payload["id"]]["cancel"]=True
                return self.send({"ok":True})
            return self.send({"error":"Unknown operation"},status=404)
        except (ValueError,TypeError,KeyError) as exc:
            return self.send({"error":str(exc)},status=400)
        except RuntimeError as exc:
            return self.send({'error':str(exc)},status=502)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--port",type=int,default=8765)
    parser.add_argument("--open",action="store_true")
    args=parser.parse_args()
    DATA.mkdir(exist_ok=True)
    server=ThreadingHTTPServer(("127.0.0.1",args.port),Handler)
    url=f"http://127.0.0.1:{server.server_port}"
    print(f"AquaSolar AI ready: {url}\nLocal-only server. Press Ctrl+C to stop.",flush=True)
    if args.open:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()
