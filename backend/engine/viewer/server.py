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
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, Optional, Tuple
from urllib.parse import parse_qs, unquote, urlparse

from ..core.util import read_json
from ..soil import record as record_mod
from ..store import local_db


def _safe_join(root: Path, rel: str) -> Optional[Path]:
    root = root.resolve()
    target = (root / rel).resolve()
    try:
        target.relative_to(root)
    except ValueError:
        return None
    return target


def make_handler(cfg):
    viewer_dir = cfg.viewer_dir
    outputs_dir = cfg.outputs_dir
    drafts_dir = cfg.store_dir / "soil_drafts"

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
            if path in ("/", "/index.html"):
                if (outputs_dir / "index.html").is_file():
                    self._file(outputs_dir / "index.html")
                else:
                    self._send(200, b"<!DOCTYPE html><meta charset='utf-8'><title>AgriVyaan engine</title><p>No runs yet. Run: python -m engine.cli analyze</p>", "text/html; charset=utf-8")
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


def make_server(cfg, host: Optional[str] = None, port: Optional[int] = None) -> Tuple[ThreadingHTTPServer, str]:
    host = host or str(cfg.get("soil.review.host", "127.0.0.1"))
    port = int(port if port is not None else cfg.get("soil.review.port", 8765))
    server = ThreadingHTTPServer((host, port), make_handler(cfg))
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


def start_background(cfg, host: Optional[str] = None, port: Optional[int] = None) -> Tuple[ThreadingHTTPServer, str, threading.Thread]:
    server, base_url = make_server(cfg, host, port)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, base_url, thread
