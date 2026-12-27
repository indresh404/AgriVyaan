"""Online soil card OCR through Sarvam Document AI (job based REST API).

Endpoints were checked against the public Sarvam docs on 2026-12-24 and are
overridable with environment variables so they can be corrected without code
changes (TO VERIFY against the current Sarvam docs):

  SARVAM_DOCAI_BASE            default https://api.sarvam.ai
  SARVAM_DOCAI_PARSE_PATH      default /doc-ai/v1/job/parse         (markdown job)
  SARVAM_DOCAI_EXTRACT_PATH    default /doc-ai/v1/job/extract       (JSON job with a schema)
  SARVAM_DOCAI_STATUS_PATH     default /doc-ai/v1/job/{job_id}/status
  SARVAM_DOCAI_DOWNLOAD_PATH   default /doc-ai/v1/job/{job_id}/download-url (parse result ZIP with markdown)
  SARVAM_DOCAI_RESULTS_PATH    default /doc-ai/v1/job/{job_id}/results     (extract result JSON)

The API key comes only from SARVAM_API_KEY (environment or untracked .env)
and is sent only in the ``api-subscription-key`` header. It is never logged
or written to any file. Nothing is sent without explicit consent, only the
card image is sent (no personal text is sent), and the original photo is
kept untouched.
"""
from __future__ import annotations

import io
import json
import time
import zipfile
from pathlib import Path
from typing import Any, Callable, Dict, Optional

import httpx

from ..core.util import now_iso

CHECKED_DATE = "2026-12-24"
TERMINAL_OK = {"completed", "partially_completed"}
TERMINAL_BAD = {"failed", "rejected"}
TERMINAL_STATES = TERMINAL_OK | TERMINAL_BAD

DEFAULT_BASE = "https://api.sarvam.ai"
DEFAULT_PARSE_PATH = "/doc-ai/v1/job/parse"
DEFAULT_EXTRACT_PATH = "/doc-ai/v1/job/extract"
DEFAULT_STATUS_PATH = "/doc-ai/v1/job/{job_id}/status"
DEFAULT_DOWNLOAD_PATH = "/doc-ai/v1/job/{job_id}/download-url"
DEFAULT_RESULTS_PATH = "/doc-ai/v1/job/{job_id}/results"


def endpoints(cfg) -> Dict[str, str]:
    return {
        "base": cfg.env("SARVAM_DOCAI_BASE", DEFAULT_BASE).rstrip("/"),
        "parse_path": cfg.env("SARVAM_DOCAI_PARSE_PATH", DEFAULT_PARSE_PATH),
        "extract_path": cfg.env("SARVAM_DOCAI_EXTRACT_PATH", DEFAULT_EXTRACT_PATH),
        "status_path": cfg.env("SARVAM_DOCAI_STATUS_PATH", DEFAULT_STATUS_PATH),
        "download_path": cfg.env("SARVAM_DOCAI_DOWNLOAD_PATH", DEFAULT_DOWNLOAD_PATH),
        "results_path": cfg.env("SARVAM_DOCAI_RESULTS_PATH", DEFAULT_RESULTS_PATH),
    }


def api_key(cfg) -> str:
    return cfg.env("SARVAM_API_KEY", "")


def sarvam_available(cfg) -> bool:
    return bool(api_key(cfg))


def _dig(data: Any, *keys: str) -> Any:
    if not isinstance(data, dict):
        return None
    for k in keys:
        if k in data and data[k] not in (None, ""):
            return data[k]
    for holder in ("data", "result", "job"):
        sub = data.get(holder)
        if isinstance(sub, dict):
            for k in keys:
                if k in sub and sub[k] not in (None, ""):
                    return sub[k]
    return None


def _http_error(resp: httpx.Response) -> str:
    if resp.status_code == 401:
        return "Sarvam rejected the API key (HTTP 401). Check SARVAM_API_KEY; not retried."
    if resp.status_code == 402:
        return "Sarvam reports no credit for this account (HTTP 402). Top up or use offline mode."
    body = ""
    try:
        body = resp.text[:160].replace("\n", " ")
    except Exception:  # noqa: BLE001
        body = ""
    return f"Sarvam request failed (HTTP {resp.status_code}): {body}"


def _read_markdown_from_response(resp: httpx.Response) -> str:
    content_type = (resp.headers.get("content-type") or "").lower()
    content = resp.content
    if "zip" in content_type or content[:2] == b"PK":
        texts = []
        with zipfile.ZipFile(io.BytesIO(content)) as zf:
            for name in sorted(zf.namelist()):
                if name.lower().endswith((".md", ".markdown", ".txt")):
                    texts.append(zf.read(name).decode("utf-8", errors="replace"))
        return "\n\n".join(texts)
    if "json" in content_type:
        data = resp.json()
        text = _dig(data, "markdown", "text", "content")
        if isinstance(text, str):
            return text
    return content.decode("utf-8", errors="replace")


def run_sarvam(
    cfg,
    image_path: Path | str,
    *,
    consent: bool,
    mode: str = "parse",
    schema: Optional[Dict[str, Any]] = None,
    transport: Optional[httpx.BaseTransport] = None,
    sleep: Callable[[float], None] = time.sleep,
) -> Dict[str, Any]:
    """Submit a Document AI job, poll it, and return markdown or extracted JSON."""
    if mode not in ("parse", "extract"):
        raise ValueError("mode must be 'parse' or 'extract'")
    if not consent:
        raise PermissionError("Consent is required before any cloud call. Re-run with --consent after the operator agrees.")
    key = api_key(cfg)
    if not key:
        raise RuntimeError("SARVAM_API_KEY is not set. Use offline mode (Tesseract or manual entry) or set the key in the environment.")
    image_path = Path(image_path)
    if not image_path.is_file():
        raise FileNotFoundError(f"image not found: {image_path.name}")
    ep = endpoints(cfg)
    ocfg = cfg.section("soil").get("ocr", {})
    poll_interval = float(ocfg.get("poll_interval_s", 5.0))
    poll_timeout = float(ocfg.get("poll_timeout_s", 300.0))
    request_timeout = float(cfg.get("network.request_timeout_s", 20.0))
    language = (ocfg.get("languages") or ["hi-IN"])[0]
    headers = {"api-subscription-key": key, "Accept": "application/json"}
    mime = "image/png" if image_path.suffix.lower() == ".png" else "image/jpeg"
    client_kwargs: Dict[str, Any] = {"timeout": request_timeout, "follow_redirects": True, "headers": headers}
    if transport is not None:
        client_kwargs["transport"] = transport
    with httpx.Client(**client_kwargs) as client:
        submit_path = ep["parse_path"] if mode == "parse" else ep["extract_path"]
        files = {"file": (image_path.name, image_path.read_bytes(), mime)}
        if mode == "parse":
            data = {"language": language, "output_format": str(ocfg.get("output_format", "md"))}
        else:
            data = {"language": language, "schema": json.dumps(schema or {}, ensure_ascii=False)}
        resp = client.post(ep["base"] + submit_path, files=files, data=data)
        if resp.status_code >= 400:
            raise RuntimeError(_http_error(resp))
        submitted = resp.json()
        job_id = _dig(submitted, "job_id", "id", "request_id")
        if not job_id:
            raise RuntimeError("Sarvam response did not include a job id (TO VERIFY response shape)")
        status_url = ep["base"] + ep["status_path"].format(job_id=job_id)
        started = time.monotonic()
        status = "pending"
        last_body: Dict[str, Any] = submitted
        while True:
            sresp = client.get(status_url)
            if sresp.status_code >= 400:
                raise RuntimeError(_http_error(sresp))
            last_body = sresp.json()
            status = str(_dig(last_body, "status", "job_status", "state") or "pending").strip().lower()
            if status in TERMINAL_STATES:
                break
            if time.monotonic() - started > poll_timeout:
                raise TimeoutError(f"Sarvam job {job_id} did not finish within {poll_timeout:g} s (last status {status})")
            sleep(max(0.0, poll_interval))
        if status in TERMINAL_BAD:
            reason = _dig(last_body, "error", "reason", "message") or status
            raise RuntimeError(f"Sarvam job {job_id} ended as {status}: {reason}")

        result: Dict[str, Any] = {
            "provider": "sarvam_document_ai",
            "mode": mode,
            "job_id": str(job_id),
            "status": status,
            "origin": "fetched",
            "endpoint_date_checked": CHECKED_DATE,
            "endpoints": {"base": ep["base"], "submit": submit_path},
            "consent": True,
            "sent": {"image_only": True, "bytes": image_path.stat().st_size, "personal_text_sent": False},
            "received_at": now_iso(),
            "note": "Sarvam Document AI job endpoints checked 2026-12-24 (TO VERIFY). Image sent only after consent; original kept.",
            "text": None,
            "data": None,
        }
        if mode == "parse":
            durl = ep["base"] + ep["download_path"].format(job_id=job_id)
            dresp = client.get(durl)
            if dresp.status_code >= 400:
                raise RuntimeError(_http_error(dresp))
            dl = _dig(dresp.json(), "download_url", "url", "downloadUrl")
            if not dl:
                raise RuntimeError("Sarvam download-url response did not include a link (TO VERIFY response shape)")
            fresp = client.get(dl)
            if fresp.status_code >= 400:
                raise RuntimeError(f"Sarvam result download failed (HTTP {fresp.status_code})")
            result["text"] = _read_markdown_from_response(fresp)
        else:
            rurl = ep["base"] + ep["results_path"].format(job_id=job_id)
            rresp = client.get(rurl)
            if rresp.status_code >= 400:
                raise RuntimeError(_http_error(rresp))
            body = rresp.json()
            result["data"] = _dig(body, "result", "data", "extracted", "output") or body
        return result
