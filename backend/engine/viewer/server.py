"""Local review server (127.0.0.1 only) for reports and the soil review page.

Run:  python -m engine.cli serve [--host 127.0.0.1] [--port 8765]

Routes:
  /                              -> outputs/index.html (run list)
  /outputs/<run_id>/...          -> static files from outputs/<run_id>/
  /soil-review?draft=<draft_id>  -> viewer/soil_review.html
  /api/draft/<draft_id>          -> draft JSON
  /api/card/<draft_id>.png       -> prepared card image for review
  /api/soil-confirm (POST)       -> confirms a reviewed draft
  /health                        -> status
"""
from __future__ import annotations

import json
import mimetypes
import queue
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple
from urllib.parse import parse_qs, unquote, urlparse

from ..core.util import read_json
from ..soil import record as record_mod
from ..store import local_db


class LiveBroker:
    """Thread-safe SSE broadcaster + latest state store for live runs."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._clients: List[queue.Queue] = []
        self.state: Dict[str, Any] = {
            "run_id": None,
            "status": "idle",
            "mode": "offline",
            "timings": [],
            "images": {},
            "done": False,
            "report_url": None,
        }

    def update(self, event: Dict[str, Any]) -> None:
        with self._lock:
            if event.get("run_id"):
                self.state["run_id"] = event["run_id"]
            if event.get("timings") is not None:
                self.state["timings"] = list(event["timings"])
            if event.get("images"):
                self.state["images"].update(event["images"])
            if event.get("mode"):
                self.state["mode"] = event["mode"]
            if event.get("type") == "done":
                self.state["status"] = event.get("status", "complete")
                self.state["done"] = True
                self.state["report_url"] = event.get("report_url")
            elif event.get("type") == "step":
                self.state["status"] = "running"
                self.state["done"] = False
            payload = json.dumps(event, ensure_ascii=False)
            dead: List[queue.Queue] = []
            for q in self._clients:
                try:
                    q.put_nowait(payload)
                except Exception:
                    dead.append(q)
            for q in dead:
                if q in self._clients:
                    self._clients.remove(q)

    def snapshot(self) -> Dict[str, Any]:
        with self._lock:
            return json.loads(json.dumps(self.state))

    def subscribe(self) -> queue.Queue:
        q: queue.Queue = queue.Queue(maxsize=64)
        with self._lock:
            self._clients.append(q)
        return q

    def unsubscribe(self, q: queue.Queue) -> None:
        with self._lock:
            if q in self._clients:
                self._clients.remove(q)


LIVE_SKELETON_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>AgriVyaan Live Run</title>
<style>
  body { font-family: system-ui, -apple-system, sans-serif; margin: 0; background: #f6f7f5; color: #1d241e; }
  header { position: sticky; top: 0; background: #fff; border-bottom: 1px solid #d9e0d8; padding: 12px 20px; display: flex; flex-wrap: wrap; gap: 10px; align-items: center; justify-content: space-between; }
  .badge { font-size: 12px; font-weight: 600; padding: 3px 9px; border-radius: 999px; background: #e8efe8; }
  .btn { border: 1px solid #b9c5b8; background: #fff; padding: 6px 12px; border-radius: 6px; cursor: pointer; font-weight: 600; }
  .btn:hover { background: #eef3ee; }
  main { max-width: 980px; margin: 20px auto; padding: 0 16px; }
  .bar-wrap { background: #dde4dc; height: 10px; border-radius: 999px; overflow: hidden; margin: 12px 0; }
  .bar { background: #2f7d46; height: 100%; width: 5%; transition: width 0.25s ease; }
  .steps { display: grid; gap: 8px; margin-top: 14px; }
  .step { background: #fff; border: 1px solid #dce3db; border-radius: 8px; padding: 10px 14px; display: flex; justify-content: space-between; align-items: center; gap: 12px; }
  .step small { color: #556156; display: block; }
  .imgs { display: grid; grid-template-columns: repeat(auto-fill, minmax(210px, 1fr)); gap: 10px; margin-top: 16px; }
  .imgs img { width: 100%; border-radius: 8px; border: 1px solid #dce3db; background: #fff; }
</style>
</head>
<body>
<header>
  <div><strong>AgriVyaan · Live Analysis</strong> <span class="badge" id="mode-badge">OFFLINE</span> <span class="badge" id="run-badge">starting…</span></div>
  <div style="display:flex;gap:8px;align-items:center">
    <button class="btn" id="rerun-btn" type="button">Re-run</button>
    <button class="btn" id="live-btn" type="button">Get live data</button>
    <a class="btn" id="open-report" href="#" style="display:none;text-decoration:none;color:inherit">Open full report</a>
  </div>
</header>
<main>
  <div id="status-line">Preparing pipeline…</div>
  <div class="bar-wrap"><div class="bar" id="prog-bar"></div></div>
  <div class="steps" id="steps-list"></div>
  <div class="imgs" id="imgs-grid"></div>
</main>
<script>
(function () {
  var expectedSteps = 14;
  function render(st) {
    if (!st) return;
    document.getElementById('mode-badge').textContent = (st.mode || 'offline').toUpperCase();
    document.getElementById('run-badge').textContent = (st.run_id || 'pending') + ' · ' + (st.status || 'running');
    var timings = st.timings || [];
    var pct = st.done ? 100 : Math.min(95, Math.max(5, Math.round(timings.length / expectedSteps * 100)));
    document.getElementById('prog-bar').style.width = pct + '%';
    var totalS = timings.reduce(function (a, b) { return a + (b.duration_s || 0); }, 0);
    document.getElementById('status-line').textContent = st.done
      ? ('Finished in ' + totalS.toFixed(2) + ' s (' + timings.length + ' steps).')
      : ('Completed ' + timings.length + ' step(s) · ' + totalS.toFixed(2) + ' s elapsed…');
    var list = document.getElementById('steps-list');
    list.innerHTML = timings.map(function (t) {
      return '<div class="step"><div><strong>' + (t.step || '') + '</strong><small>' + (t.detail || t.label || '') + '</small></div>' +
        '<div><span class="badge">' + (t.status || 'ok') + ' · ' + Number(t.duration_s || 0).toFixed(2) + 's</span></div></div>';
    }).join('');
    var imgs = st.images || {};
    var grid = document.getElementById('imgs-grid');
    if (st.run_id) {
      grid.innerHTML = Object.keys(imgs).filter(function (k) { return typeof imgs[k] === 'string'; }).map(function (k) {
        return '<div><small>' + k + '</small><img src="/outputs/' + encodeURIComponent(st.run_id) + '/' + imgs[k] + '" alt="' + k + '"></div>';
      }).join('');
    }
    if (st.done && st.report_url) {
      var link = document.getElementById('open-report');
      link.href = st.report_url;
      link.style.display = 'inline-block';
      if (!window.__redirected) {
        window.__redirected = true;
        setTimeout(function () { window.location.href = st.report_url; }, 600);
      }
    }
  }
  function poll() {
    fetch('/api/live-state').then(function (r) { return r.json(); }).then(render).catch(function () {});
  }
  poll();
  if (window.EventSource) {
    var es = new EventSource('/events');
    es.onmessage = function () { poll(); };
    es.onerror = function () { setInterval(poll, 1200); };
  } else {
    setInterval(poll, 1200);
  }
  document.getElementById('live-btn').onclick = function () {
    fetch('/api/refresh-online', { method: 'POST' }).then(function (r) { return r.json(); }).then(function (d) {
      document.getElementById('status-line').textContent = 'Weather refresh: ' + (d.status || 'done');
    });
  };
  document.getElementById('rerun-btn').onclick = function () {
    fetch('/api/rerun', { method: 'POST' }).then(function (r) { return r.json(); }).then(function () {
      window.__redirected = false;
      poll();
    });
  };
})();
</script>
</body>
</html>
"""


def _safe_join(root: Path, rel: str) -> Optional[Path]:
    root = root.resolve()
    target = (root / rel).resolve()
    try:
        target.relative_to(root)
    except ValueError:
        return None
    return target


def make_handler(cfg, broker: Optional[LiveBroker] = None, rerun_fn: Optional[Callable[[], None]] = None):
    viewer_dir = cfg.viewer_dir
    outputs_dir = cfg.outputs_dir
    drafts_dir = cfg.store_dir / "soil_drafts"
    broker = broker or LiveBroker()

    class Handler(BaseHTTPRequestHandler):
        server_version = "AgriVyaanEngine/1.0"

        def log_message(self, fmt: str, *args: Any) -> None:  # keep console quiet; never log bodies or keys
            return

        # -- helpers ---------------------------------------------------------
        def _send(self, code: int, body: bytes, content_type: str, extra_headers: Optional[Dict[str, str]] = None) -> None:
            self.send_response(code)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            for k, v in (extra_headers or {}).items():
                self.send_header(k, v)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def _json(self, code: int, data: Any) -> None:
            self._send(code, json.dumps(data, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

        def _file(self, path: Optional[Path]) -> None:
            if path is None or not path.is_file():
                self._send(404, b"not found", "text/plain; charset=utf-8")
                return
            ctype = mimetypes.guess_type(str(path))[0] or "application/octet-stream"
            if path.suffix.lower() in {".html", ".htm"}:
                ctype = "text/html; charset=utf-8"
            elif path.suffix.lower() in {".js"}:
                ctype = "application/javascript; charset=utf-8"
            elif path.suffix.lower() in {".css"}:
                ctype = "text/css; charset=utf-8"
            elif path.suffix.lower() in {".json"}:
                ctype = "application/json; charset=utf-8"
            self._send(200, path.read_bytes(), ctype)

        # -- GET -------------------------------------------------------------
        def do_GET(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            path = unquote(parsed.path)
            query = parse_qs(parsed.query)
            if path == "/health":
                self._json(200, {"status": "ok"})
                return
            if path == "/live":
                self._send(200, LIVE_SKELETON_HTML.encode("utf-8"), "text/html; charset=utf-8")
                return
            if path == "/api/live-state":
                self._json(200, broker.snapshot())
                return
            if path == "/events":
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Connection", "keep-alive")
                self.end_headers()
                q = broker.subscribe()
                try:
                    init_payload = json.dumps(broker.snapshot(), ensure_ascii=False)
                    self.wfile.write(f"data: {init_payload}\n\n".encode("utf-8"))
                    self.wfile.flush()
                    while True:
                        try:
                            msg = q.get(timeout=2.0)
                            self.wfile.write(f"data: {msg}\n\n".encode("utf-8"))
                            self.wfile.flush()
                        except queue.Empty:
                            self.wfile.write(b": keepalive\n\n")
                            self.wfile.flush()
                except Exception:
                    pass
                finally:
                    broker.unsubscribe(q)
                return
            if path in ("/", "/index.html"):
                if (outputs_dir / "index.html").is_file():
                    self._file(outputs_dir / "index.html")
                else:
                    self._send(200, b"<!DOCTYPE html><meta charset='utf-8'><title>AgriVyaan engine</title><p>No runs yet. Run: python -m engine.cli analyze</p>", "text/html; charset=utf-8")
                return
            if path == "/api/verifications":
                from ..core import verification as ver_mod
                from ..core.util import read_json

                run_id = (query.get("run_id") or [""])[0]
                scan_id = (query.get("scan_id") or [f"scan_{run_id}" if run_id else ""])[0]
                run_dir = _safe_join(outputs_dir, run_id) if run_id else None
                spot_ids: List[str] = []
                closeup_ids: List[str] = []
                if run_dir and run_dir.is_dir():
                    insp = read_json(run_dir / "inspection.json", {})
                    st2 = read_json(run_dir / "stage2.json", {})
                    spot_ids = [str(s.get("area_id")) for s in (insp.get("spots") or []) if s.get("area_id")]
                    closeup_ids = [str(c.get("closeup_id")) for c in (st2.get("closeups") or []) if c.get("closeup_id")]
                conn = local_db.connect(cfg.db_path)
                try:
                    summary = ver_mod.verification_summary(conn, scan_id, spot_ids=spot_ids, closeup_ids=closeup_ids)
                    self._json(200, summary)
                finally:
                    conn.close()
                return
            if path == "/soil-review":
                self._file(viewer_dir / "soil_review.html")
                return
            if path.startswith("/outputs/"):
                rel = path[len("/outputs/"):]
                self._file(_safe_join(outputs_dir, rel))
                return
            if path.startswith("/api/draft/"):
                draft_id = path[len("/api/draft/"):].strip("/")
                draft = record_mod.load_draft(cfg, draft_id)
                if not draft:
                    self._json(404, {"error": "draft not found"})
                    return
                self._json(200, {"draft": draft, "server_url": f"http://{self.server.server_address[0]}:{self.server.server_address[1]}"})
                return
            if path.startswith("/api/card/") and path.endswith(".png"):
                draft_id = path[len("/api/card/"):-len(".png")].strip("/")
                self._file(_safe_join(drafts_dir, f"{draft_id}/card.png"))
                return
            if path.startswith("/viewer/"):
                rel = path[len("/viewer/"):]
                self._file(_safe_join(viewer_dir, rel))
                return
            self._send(404, b"not found", "text/plain; charset=utf-8")

        def do_HEAD(self) -> None:  # noqa: N802
            self.do_GET()

        # -- POST ------------------------------------------------------------
        def do_POST(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            if parsed.path == "/api/refresh-online":
                try:
                    from ..core import pipeline as pipeline_mod
                    res = pipeline_mod.fetch_online(cfg, include_geocode=True)
                    self._json(200 if res.get("status") in ("ok", "partial") else 503, res)
                except Exception as exc:  # noqa: BLE001
                    self._json(500, {"status": "failed", "error": f"{type(exc).__name__}: {exc}"})
                return
            if parsed.path == "/api/rerun":
                if rerun_fn is not None:
                    threading.Thread(target=rerun_fn, daemon=True).start()
                    self._json(202, {"status": "started"})
                else:
                    self._json(200, {"status": "no rerun handler attached"})
                return
            if parsed.path == "/api/verify":
                from ..core import audit as audit_mod
                from ..core import report as report_mod
                from ..core import verification as ver_mod
                from ..core.util import read_json, write_json

                try:
                    length = int(self.headers.get("Content-Length", "0"))
                    if length <= 0 or length > 500_000:
                        self._json(400, {"error": "empty or oversized body"})
                        return
                    body = json.loads(self.rfile.read(length).decode("utf-8"))
                    if not isinstance(body, dict):
                        raise ValueError("body must be an object")
                    run_id = str(body.get("run_id") or "")
                    scan_id = str(body.get("scan_id") or (f"scan_{run_id}" if run_id else ""))
                    target_type = str(body.get("target_type") or "spot")
                    target_id = str(body.get("target_id") or "")
                    status = str(body.get("status") or "pending")
                    reject_reason = body.get("reject_reason")
                    note = str(body.get("note") or "")
                    actor_name = str(body.get("actor_name") or "local_operator")
                    actor_role = str(body.get("actor_role") or "operator")
                    zone_id = body.get("zone_id")

                    conn = local_db.connect(cfg.db_path)
                    try:
                        rec = ver_mod.record_decision(
                            conn,
                            scan_id=scan_id,
                            target_type=target_type,
                            target_id=target_id,
                            status=status,
                            reject_reason=reject_reason,
                            note=note,
                            actor_name=actor_name,
                            actor_role=actor_role,
                            zone_id=zone_id,
                        )
                        run_dir = _safe_join(outputs_dir, run_id) if run_id else None
                        spot_ids: List[str] = []
                        closeup_ids: List[str] = []
                        if run_dir and run_dir.is_dir():
                            insp = read_json(run_dir / "inspection.json", {})
                            st2 = read_json(run_dir / "stage2.json", {})
                            spot_ids = [str(s.get("area_id")) for s in (insp.get("spots") or []) if s.get("area_id")]
                            closeup_ids = [str(c.get("closeup_id")) for c in (st2.get("closeups") or []) if c.get("closeup_id")]
                        summary = ver_mod.verification_summary(conn, scan_id, spot_ids=spot_ids, closeup_ids=closeup_ids)
                        if run_dir and run_dir.is_dir():
                            write_json(run_dir / "verifications.json", summary)
                            audit_mod.export_audit_json(conn, run_dir / "audit.json")
                            if (run_dir / "run.json").is_file():
                                report_mod.build_report(cfg, run_dir)
                        self._json(200, {"ok": True, "decision": rec, "summary": summary})
                    finally:
                        conn.close()
                except PermissionError as exc:
                    self._json(403, {"error": str(exc)})
                except ValueError as exc:
                    self._json(400, {"error": str(exc)})
                except Exception as exc:  # noqa: BLE001
                    self._json(500, {"error": f"{type(exc).__name__}: {exc}"})
                return
            if parsed.path != "/api/soil-confirm":
                self._json(404, {"error": "unknown endpoint"})
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length <= 0 or length > 2_000_000:
                    self._json(400, {"error": "empty or oversized body"})
                    return
                body = json.loads(self.rfile.read(length).decode("utf-8"))
                if not isinstance(body, dict):
                    raise ValueError("body must be an object")
                draft_id = str(body.get("draft_id") or "")
                conn = local_db.connect(cfg.db_path)
                try:
                    res = record_mod.confirm_draft(
                        cfg, draft_id,
                        rows=body.get("rows"),
                        metadata=body.get("metadata"),
                        acknowledged=list(body.get("acknowledged") or []),
                        checked=bool(body.get("checked", False)),
                        edited=bool(body.get("edited", False)),
                        conn=conn,
                    )
                finally:
                    conn.close()
                self._json(200, res)
            except PermissionError as exc:
                self._json(403, {"error": str(exc)})
            except FileNotFoundError as exc:
                self._json(404, {"error": str(exc)})
            except ValueError as exc:
                self._json(409, {"error": str(exc)})
            except Exception as exc:  # noqa: BLE001
                self._json(500, {"error": f"{type(exc).__name__}: {exc}"})

    return Handler


class QuietThreadingHTTPServer(ThreadingHTTPServer):
    """ThreadingHTTPServer that ignores normal browser socket disconnects."""

    def handle_error(self, request: Any, client_address: Any) -> None:
        import sys
        exc = sys.exc_info()[1]
        if isinstance(exc, (ConnectionAbortedError, ConnectionResetError, BrokenPipeError)):
            return
        super().handle_error(request, client_address)


def make_server(
    cfg,
    host: Optional[str] = None,
    port: Optional[int] = None,
    *,
    broker: Optional[LiveBroker] = None,
    rerun_fn: Optional[Callable[[], None]] = None,
) -> Tuple[ThreadingHTTPServer, str]:
    host = host or str(cfg.get("soil.review.host", "127.0.0.1"))
    port = int(port if port is not None else cfg.get("soil.review.port", 8765))
    server = QuietThreadingHTTPServer((host, port), make_handler(cfg, broker=broker, rerun_fn=rerun_fn))
    base_url = f"http://{host}:{server.server_address[1]}"
    return server, base_url


def serve_forever(cfg, host: Optional[str] = None, port: Optional[int] = None) -> None:
    server, base_url = make_server(cfg, host, port)
    print(f"Local review server: {base_url}/  (soil review: {base_url}/soil-review)")
    print("Press Ctrl+C to stop. Server listens on localhost only.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


def start_background(
    cfg,
    host: Optional[str] = None,
    port: Optional[int] = None,
    *,
    broker: Optional[LiveBroker] = None,
    rerun_fn: Optional[Callable[[], None]] = None,
) -> Tuple[ThreadingHTTPServer, str, threading.Thread]:
    server, base_url = make_server(cfg, host, port, broker=broker, rerun_fn=rerun_fn)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, base_url, thread
