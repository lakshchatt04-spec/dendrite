from __future__ import annotations

import io
import json
import math
import mimetypes
import threading
import traceback
import uuid
from datetime import datetime, timezone
from email import policy
from email.parser import BytesParser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse
from zipfile import ZIP_DEFLATED, ZipFile

from PIL import Image

from .analysis import analyze_image, to_png_bytes, validate_settings
from .report import build_report_files, safe_report_name
from .sample import synthetic_dendrite_image

ROOT_DIR = Path(__file__).resolve().parent.parent
WEB_DIR = ROOT_DIR / "web"
MAX_UPLOAD_BYTES = 30 * 1024 * 1024
MAX_JOBS = 20
API_VERSION = 1

JOBS: dict[str, dict[str, Any]] = {}
JOBS_LOCK = threading.Lock()


def _json_safe(value: Any) -> Any:
    """Make numpy scalars/arrays and non-finite floats safe for JSON output."""
    if isinstance(value, dict):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    if hasattr(value, "tolist") and not isinstance(value, (str, bytes)):
        return _json_safe(value.tolist())
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


CONTENT_TYPES = {
    ".csv": "text/csv",
    ".css": "text/css",
    ".html": "text/html",
    ".js": "text/javascript",
    ".json": "application/json",
    ".png": "image/png",
    ".txt": "text/plain",
    ".zip": "application/zip",
}


def _content_type(name: str) -> str:
    suffix = Path(name).suffix.lower()
    content_type = CONTENT_TYPES.get(suffix) or mimetypes.guess_type(name)[0] or "application/octet-stream"
    if content_type.startswith("text/") or content_type in {
        "application/javascript",
        "application/json",
    }:
        content_type += "; charset=utf-8"
    return content_type


def _zip_files(files: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with ZipFile(buffer, "w", compression=ZIP_DEFLATED) as archive:
        for name, content in sorted(files.items()):
            archive.writestr(name, content)
    return buffer.getvalue()


class ApiError(Exception):
    """An API error with a documented code and HTTP status."""

    def __init__(self, code: str, message: str, status: int) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status


def parse_multipart(
    body: bytes, content_type: str
) -> tuple[dict[str, str], dict[str, tuple[str | None, bytes]]]:
    """Parse multipart/form-data using the standard-library email parser."""
    header = (
        f"Content-Type: {content_type}\r\nMIME-Version: 1.0\r\n\r\n"
    ).encode("latin-1")
    try:
        message = BytesParser(policy=policy.default).parsebytes(header + body)
    except Exception as exc:
        raise ApiError("invalid_request", "Malformed multipart body", 400) from exc
    if not message.is_multipart():
        raise ApiError("invalid_request", "Expected multipart/form-data body", 400)

    fields: dict[str, str] = {}
    files: dict[str, tuple[str | None, bytes]] = {}
    for part in message.iter_parts():
        name = part.get_param("name", header="content-disposition")
        if not name:
            continue
        payload = part.get_payload(decode=True)
        if payload is None:
            payload = b""
        filename = part.get_filename()
        if filename is not None:
            files[name] = (filename, payload)
        else:
            fields[name] = payload.decode("utf-8", errors="replace")
    return fields, files


def parse_settings(fields: dict[str, str]) -> dict[str, Any]:
    """Read the optional JSON settings part from a submitted form."""
    raw = fields.get("settings")
    if not raw or not raw.strip():
        return {}
    try:
        settings = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ApiError("invalid_settings", "settings must be valid JSON", 400) from exc
    if not isinstance(settings, dict):
        raise ApiError("invalid_settings", "settings must be a JSON object", 400)
    try:
        return validate_settings(settings)
    except (TypeError, ValueError) as exc:
        raise ApiError("invalid_settings", str(exc), 400) from exc


def decode_image(image_bytes: bytes) -> tuple[int, int]:
    """Verify an uploaded image and return (width, height)."""
    try:
        with Image.open(io.BytesIO(image_bytes)) as check:
            check.verify()
        with Image.open(io.BytesIO(image_bytes)) as image:
            return int(image.width), int(image.height)
    except Exception as exc:
        raise ApiError("invalid_image", "Uploaded file is not a valid image", 400) from exc


def sample_png(seed: int = 0) -> bytes:
    """Return a deterministic synthetic dendrite image as PNG bytes."""
    image, _ = synthetic_dendrite_image(
        shape=(256, 256),
        seed=seed,
        width=6,
        spacing=48,
        illumination=0.18,
        noise=0.01,
    )
    return to_png_bytes(image)


def _created_at() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _process_job(job_id: str, image_bytes: bytes, settings: dict[str, Any], source_name: str) -> None:
    with JOBS_LOCK:
        if job_id not in JOBS:
            return
        JOBS[job_id]["status"] = "running"

    try:
        result = analyze_image(image_bytes, **settings)
        files = build_report_files(result)
        report = _zip_files(files)

        with JOBS_LOCK:
            if job_id not in JOBS:
                return
            job = JOBS[job_id]
            job["image"] = {
                "name": source_name,
                "width": result.metrics["image_width_px"],
                "height": result.metrics["image_height_px"],
                "bytes": len(image_bytes),
            }
            job["result"] = result.to_dict()
            job["files"] = files
            job["report"] = report
            job["artifacts"] = {
                name: f"/api/jobs/{job_id}/artifacts/{name}" for name in files
            }
            job["report_url"] = f"/api/jobs/{job_id}/report"
            job["status"] = "complete"
    except Exception as exc:  # pragma: no cover - defensive terminal state
        traceback.print_exc()
        with JOBS_LOCK:
            if job_id in JOBS:
                JOBS[job_id]["status"] = "error"
                JOBS[job_id]["error"] = {
                    "code": "internal_error",
                    "message": str(exc),
                }


def job_snapshot(job_id: str) -> dict[str, Any]:
    with JOBS_LOCK:
        job = JOBS.get(job_id)
        if not job:
            raise ApiError("not_found", "Job not found", 404)
        return {
            "job_id": job_id,
            "status": job["status"],
            "created_at": job["created_at"],
            "error": job["error"],
            "image": job["image"],
            "result": job["result"],
            "artifacts": job["artifacts"],
            "report_url": job["report_url"],
        }


class DendriteHandler(BaseHTTPRequestHandler):
    """Serves the static UI and the documented local analysis API."""

    server_version = "Dendrite/1.0"

    def _send_bytes(
        self,
        data: bytes,
        content_type: str,
        filename: str | None = None,
    ) -> None:
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        if filename:
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.end_headers()
        try:
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            self.close_connection = True

    def _send_json(self, payload: Any, status: int = 200) -> None:
        data = json.dumps(_json_safe(payload), indent=2, allow_nan=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            self.close_connection = True

    def _send_error(self, code: str, message: str, status: int) -> None:
        self._send_json(
            {"error": {"code": code, "message": message}},
            status=status,
        )

    def _handle_api_error(self, exc: ApiError) -> None:
        self._send_error(exc.code, exc.message, exc.status)

    def _serve_static(self, relative_path: str) -> None:
        relative = relative_path.lstrip("/") or "index.html"
        root = WEB_DIR.resolve()
        candidate = (WEB_DIR / relative).resolve()
        try:
            candidate.relative_to(root)
        except ValueError:
            self._send_error("not_found", "Not found", 404)
            return

        if not candidate.is_file():
            self._send_error("not_found", "Not found", 404)
            return

        self._send_bytes(candidate.read_bytes(), _content_type(candidate.name))

    def do_GET(self) -> None:  # noqa: N802 - BaseHTTPRequestHandler API
        parsed = urlparse(self.path)
        path = parsed.path

        try:
            if path == "/api/health":
                self._send_json({"status": "ok", "version": API_VERSION})
                return
            if path == "/api/defaults":
                self._send_json({"version": API_VERSION, "defaults": validate_settings()})
                return
            if path == "/api/sample.png":
                query = parse_qs(parsed.query)
                try:
                    seed = int(query.get("seed", ["0"])[0])
                except (TypeError, ValueError):
                    seed = 0
                self._send_bytes(sample_png(seed), "image/png")
                return
            if path.startswith("/api/jobs/"):
                self._handle_job_get(path)
                return
            if path.startswith("/api/"):
                raise ApiError("not_found", "Not found", 404)

            self._serve_static(path)
        except ApiError as exc:
            self._handle_api_error(exc)

    def _handle_job_get(self, path: str) -> None:
        remainder = path[len("/api/jobs/") :]
        job_id, separator, rest = remainder.partition("/")

        if not job_id:
            raise ApiError("not_found", "Job not found", 404)

        if rest.startswith("artifacts/"):
            artifact_name = unquote(rest[len("artifacts/") :])
            snapshot = job_snapshot(job_id)
            if snapshot["status"] != "complete":
                raise ApiError("not_complete", "Analysis is not complete", 409)
            with JOBS_LOCK:
                files = JOBS[job_id]["files"]
            if artifact_name not in files:
                raise ApiError("not_found", "Artifact not found", 404)
            self._send_bytes(files[artifact_name], _content_type(artifact_name))
            return

        if rest == "report":
            snapshot = job_snapshot(job_id)
            if snapshot["status"] != "complete":
                raise ApiError("not_complete", "Analysis is not complete", 409)
            with JOBS_LOCK:
                report = JOBS[job_id]["report"]
                source_name = JOBS[job_id]["source_name"]
            filename = f"{safe_report_name(source_name)}_dendrite_report.zip"
            self._send_bytes(report, "application/zip", filename=filename)
            return

        if rest:
            raise ApiError("not_found", "Not found", 404)

        self._send_json(job_snapshot(job_id))

    def do_POST(self) -> None:  # noqa: N802 - BaseHTTPRequestHandler API
        path = urlparse(self.path).path
        if path.startswith("/api/") and path != "/api/analyze":
            self._send_error("method_not_allowed", "Method not allowed", 405)
            return
        if path != "/api/analyze":
            self._send_error("method_not_allowed", "Method not allowed", 405)
            return

        try:
            content_type = self.headers.get("Content-Type", "")
            if not content_type.lower().startswith("multipart/form-data"):
                raise ApiError(
                    "invalid_request", "Expected multipart/form-data", 400
                )

            raw_length = self.headers.get("Content-Length")
            if raw_length is None:
                raise ApiError("length_required", "Content-Length is required", 411)
            try:
                content_length = int(raw_length)
            except ValueError as exc:
                raise ApiError("invalid_request", "Invalid Content-Length", 400) from exc
            if content_length <= 0:
                raise ApiError("invalid_request", "Empty request", 400)
            if content_length > MAX_UPLOAD_BYTES:
                raise ApiError(
                    "payload_too_large", "Uploaded image is too large", 413
                )

            body = self.rfile.read(content_length)
            fields, files = parse_multipart(body, content_type)
            if "image" not in files:
                raise ApiError("invalid_request", "No image was uploaded", 400)

            filename, image_bytes = files["image"]
            if not image_bytes:
                raise ApiError("invalid_image", "Uploaded image is empty", 400)
            decode_image(image_bytes)

            settings = parse_settings(fields)
            source_name = (
                fields.get("source_name") or filename or "image"
            ).strip() or "image"

            job_id = uuid.uuid4().hex
            job = {
                "status": "queued",
                "created_at": _created_at(),
                "error": None,
                "image": None,
                "result": None,
                "artifacts": None,
                "report_url": None,
                "source_name": source_name,
                "files": None,
                "report": None,
            }
            with JOBS_LOCK:
                while len(JOBS) >= MAX_JOBS:
                    stale = next(
                        (
                            existing_id
                            for existing_id, existing in JOBS.items()
                            if existing["status"] in {"complete", "error"}
                        ),
                        None,
                    )
                    if stale is None:
                        break
                    del JOBS[stale]
                JOBS[job_id] = job

            worker = threading.Thread(
                target=_process_job,
                args=(job_id, image_bytes, settings, source_name),
                daemon=True,
            )
            worker.start()

            self._send_json(
                {
                    "job_id": job_id,
                    "status": "queued",
                    "status_url": f"/api/jobs/{job_id}",
                    "poll_ms": 400,
                },
                status=202,
            )
        except ApiError as exc:
            self._handle_api_error(exc)
        except Exception as exc:
            traceback.print_exc()
            self._send_error("internal_error", str(exc), 500)


def main(host: str = "127.0.0.1", port: int = 8000) -> None:
    server = ThreadingHTTPServer((host, port), DendriteHandler)
    print(f"Dendrite is running at http://{host}:{port}")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping Dendrite.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
