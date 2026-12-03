from __future__ import annotations

import inspect
import io
import json
import mimetypes
import threading
import time
import traceback
import uuid
from collections.abc import Mapping
from functools import lru_cache
from datetime import datetime, timezone
from email import policy
from email.parser import BytesParser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse
from zipfile import ZIP_DEFLATED, ZipFile

from PIL import Image

from .analysis import (
    VALIDATED_PRESET,
    analyze_image,
    neighbourhood_stability,
    to_png_bytes,
    validate_settings,
)
from .calibration import (
    CALIBRATION_KEYS,
    DEFAULT_CALIBRATION,
    apply_quality_gates,
    json_safe,
    parse_calibration,
    quality_view,
)
from .report import build_report_files, safe_report_name
from .sample import synthetic_dendrite_image

ROOT_DIR = Path(__file__).resolve().parent.parent
WEB_DIR = ROOT_DIR / "web"
MAX_UPLOAD_BYTES = 30 * 1024 * 1024
MAX_IMAGE_PIXELS = 40_000_000
MAX_IMAGE_DIMENSION = 20_000
MAX_SOURCE_NAME_CHARS = 200
MAX_SEED = 2**31 - 1
MAX_JOBS = 20
MAX_ACTIVE_JOBS = 8
FINISHED_JOB_TTL_SECONDS = 60 * 60
API_VERSION = 1

JOBS: dict[str, dict[str, Any]] = {}
JOBS_LOCK = threading.Lock()
WORKER_SLOTS = threading.BoundedSemaphore(MAX_ACTIVE_JOBS)


def _new_job_expiry() -> float:
    """Monotonic deadline used to retire finished jobs from memory."""
    return time.monotonic() + FINISHED_JOB_TTL_SECONDS


def _purge_expired_jobs_locked(now: float | None = None) -> None:
    """Delete finished jobs past their retention window.

    The caller must already hold ``JOBS_LOCK``. Queued and running jobs are
    never purged, so an in-flight analysis cannot disappear mid-request.
    """
    cutoff = time.monotonic() if now is None else now
    expired = [
        job_id
        for job_id, job in JOBS.items()
        if job["status"] in {"complete", "error"}
        and job.get("expires_monotonic") is not None
        and job["expires_monotonic"] <= cutoff
    ]
    for job_id in expired:
        del JOBS[job_id]


def _json_safe(value: Any) -> Any:
    """Make numpy scalars/arrays and non-finite floats safe for JSON output."""
    return json_safe(value)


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


@lru_cache(maxsize=128)
def _read_static(candidate: Path, mtime_ns: int) -> bytes:
    """Cache static UI bytes, invalidating automatically when a file changes."""
    return candidate.read_bytes()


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


def parse_json_settings(fields: dict[str, str]) -> dict[str, Any]:
    """Read the optional JSON settings part without validating its keys."""
    raw = fields.get("settings")
    if not raw or not raw.strip():
        return {}
    try:
        settings = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ApiError("invalid_settings", "settings must be valid JSON", 400) from exc
    if not isinstance(settings, dict):
        raise ApiError("invalid_settings", "settings must be a JSON object", 400)
    return settings


def validate_analysis_settings(settings: Mapping[str, Any]) -> dict[str, Any]:
    """Validate analysis settings, ignoring calibration keys handled separately."""
    # um_per_px is both an analysis setting and a calibration input, so keep it
    # here to preserve the documented invalid_settings error for bad values.
    analysis_only = {
        key: value
        for key, value in settings.items()
        if key not in CALIBRATION_KEYS or key == "um_per_px"
    }
    try:
        return validate_settings(analysis_only)
    except (TypeError, ValueError) as exc:
        raise ApiError("invalid_settings", str(exc), 400) from exc


def parse_settings(fields: dict[str, str]) -> dict[str, Any]:
    """Read and validate the optional JSON settings part from a submitted form."""
    return validate_analysis_settings(parse_json_settings(fields))


def parse_calibration_inputs(
    fields: dict[str, str], settings: Mapping[str, Any]
) -> dict[str, Any]:
    """Validate the calibration inputs attached to a submitted form."""
    try:
        return parse_calibration(fields, settings)
    except ValueError as exc:
        raise ApiError("invalid_calibration", str(exc), 400) from exc


@lru_cache(maxsize=1)
def _supported_calibration_kwargs() -> frozenset[str]:
    """Calibration keys the installed analysis core accepts.

    Agent C may add these to ``DEFAULTS`` or to ``analyze_image``'s signature.
    Until then the presentation layer derives the same gates from the result
    metrics and the supplied calibration inputs.
    """
    supported = set(validate_settings()) | set(inspect.signature(analyze_image).parameters)
    return frozenset(set(CALIBRATION_KEYS) & supported)


def analysis_settings_with_calibration(
    settings: dict[str, Any], calibration: Mapping[str, Any]
) -> dict[str, Any]:
    """Merge calibration inputs into settings only when the core accepts them."""
    merged = dict(settings)
    for key in _supported_calibration_kwargs():
        if key in calibration:
            merged[key] = calibration[key]
    return merged


def decode_image(image_bytes: bytes) -> tuple[int, int]:
    """Verify an uploaded image and return (width, height)."""
    try:
        with Image.open(io.BytesIO(image_bytes)) as check:
            check.verify()
        with Image.open(io.BytesIO(image_bytes)) as image:
            width, height = int(image.width), int(image.height)
    except Exception as exc:
        raise ApiError("invalid_image", "Uploaded file is not a valid image", 400) from exc

    if (
        width <= 0
        or height <= 0
        or width > MAX_IMAGE_DIMENSION
        or height > MAX_IMAGE_DIMENSION
        or width * height > MAX_IMAGE_PIXELS
    ):
        raise ApiError("invalid_image", "Image dimensions exceed the supported limit", 400)
    return width, height


def parse_seed(raw: str) -> int:
    """Return a safe sample seed, falling back to 0 for invalid values."""
    try:
        seed = int(raw)
    except (TypeError, ValueError):
        return 0
    return seed if 0 <= seed <= MAX_SEED else 0


def parse_include_uncertainty(fields: Mapping[str, str]) -> bool:
    """Read the opt-in neighbourhood-uncertainty flag from a submitted form."""
    raw = fields.get("include_uncertainty")
    if raw is None or not raw.strip():
        return False
    lowered = raw.strip().lower()
    if lowered in {"true", "1", "yes", "on"}:
        return True
    if lowered in {"false", "0", "no", "off"}:
        return False
    raise ApiError("invalid_request", "include_uncertainty must be a boolean", 400)


@lru_cache(maxsize=128)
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


def _process_job(
    job_id: str,
    image_bytes: bytes,
    settings: dict[str, Any],
    source_name: str,
    calibration: dict[str, Any] | None = None,
    include_uncertainty: bool = False,
) -> None:
    try:
        with JOBS_LOCK:
            if job_id not in JOBS:
                return
            JOBS[job_id]["status"] = "running"

        inputs = calibration or {}
        analysis_settings = analysis_settings_with_calibration(settings, inputs)
        result = analyze_image(image_bytes, **analysis_settings)
        # Stability writes diagnostics onto the primary result, so it must run
        # before quality_view snapshots the detail used by API and reports.
        uncertainty = (
            neighbourhood_stability(
                image_bytes,
                primary_result=result,
                **analysis_settings,
            )
            if include_uncertainty
            else None
        )
        view = quality_view(result, inputs)
        result_payload = apply_quality_gates(result.to_dict(), view)
        result_payload["neighbourhood_uncertainty"] = uncertainty
        files = build_report_files(result, quality=view, uncertainty=uncertainty)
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
            job["result"] = result_payload
            job["files"] = files
            job["report"] = report
            job["artifacts"] = {
                name: f"/api/jobs/{job_id}/artifacts/{name}" for name in files
            }
            job["report_url"] = f"/api/jobs/{job_id}/report"
            job["status"] = "complete"
            job["expires_monotonic"] = _new_job_expiry()
    except Exception:
        # Log the details locally; never send raw exception text to a client.
        traceback.print_exc()
        with JOBS_LOCK:
            if job_id in JOBS:
                JOBS[job_id]["status"] = "error"
                JOBS[job_id]["error"] = {
                    "code": "internal_error",
                    "message": "Analysis failed unexpectedly",
                }
                JOBS[job_id]["expires_monotonic"] = _new_job_expiry()
    finally:
        WORKER_SLOTS.release()


def job_snapshot(job_id: str) -> dict[str, Any]:
    with JOBS_LOCK:
        _purge_expired_jobs_locked()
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

        try:
            modified_ns = candidate.stat().st_mtime_ns
        except OSError:
            self._send_error("not_found", "Not found", 404)
            return
        if not candidate.is_file():
            self._send_error("not_found", "Not found", 404)
            return

        self._send_bytes(
            _read_static(candidate, modified_ns), _content_type(candidate.name)
        )

    def do_GET(self) -> None:  # noqa: N802 - BaseHTTPRequestHandler API
        parsed = urlparse(self.path)
        path = parsed.path

        try:
            if path == "/api/health":
                self._send_json({"status": "ok", "version": API_VERSION})
                return
            if path == "/api/defaults":
                self._send_json(
                    {
                        "version": API_VERSION,
                        "defaults": validate_settings(),
                        "default_preset": "validated",
                        "presets": {"validated": VALIDATED_PRESET},
                        "calibration": DEFAULT_CALIBRATION,
                    }
                )
                return
            if path == "/api/sample.png":
                query = parse_qs(parsed.query)
                seed = parse_seed(query.get("seed", ["0"])[0])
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
        except Exception:
            traceback.print_exc()
            self._send_error("internal_error", "Unexpected server error", 500)

    def _handle_job_get(self, path: str) -> None:
        remainder = path[len("/api/jobs/") :]
        job_id, separator, rest = remainder.partition("/")

        if not job_id:
            raise ApiError("not_found", "Job not found", 404)

        if rest.startswith("artifacts/"):
            artifact_name = unquote(rest[len("artifacts/") :])
            # Validate and copy the bytes under one lock so eviction cannot
            # remove the job between the status check and the artifact read.
            with JOBS_LOCK:
                _purge_expired_jobs_locked()
                job = JOBS.get(job_id)
                if not job:
                    raise ApiError("not_found", "Job not found", 404)
                if job["status"] != "complete":
                    raise ApiError("not_complete", "Analysis is not complete", 409)
                content = job["files"].get(artifact_name)
            if content is None:
                raise ApiError("not_found", "Artifact not found", 404)
            self._send_bytes(content, _content_type(artifact_name))
            return

        if rest == "report":
            with JOBS_LOCK:
                _purge_expired_jobs_locked()
                job = JOBS.get(job_id)
                if not job:
                    raise ApiError("not_found", "Job not found", 404)
                if job["status"] != "complete":
                    raise ApiError("not_complete", "Analysis is not complete", 409)
                report = job["report"]
                source_name = job["source_name"]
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
            # This value is interpolated into synthetic MIME headers below.
            if (
                len(content_type) > 512
                or "\r" in content_type
                or "\n" in content_type
            ):
                raise ApiError("invalid_request", "Invalid Content-Type", 400)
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
            if len(body) != content_length:
                raise ApiError("invalid_request", "Incomplete request body", 400)
            fields, files = parse_multipart(body, content_type)
            if "image" not in files:
                raise ApiError("invalid_request", "No image was uploaded", 400)

            filename, image_bytes = files["image"]
            if not image_bytes:
                raise ApiError("invalid_image", "Uploaded image is empty", 400)
            decode_image(image_bytes)

            raw_settings = parse_json_settings(fields)
            settings = validate_analysis_settings(raw_settings)
            calibration = parse_calibration_inputs(fields, raw_settings)
            include_uncertainty = parse_include_uncertainty(fields)
            source_name = (
                fields.get("source_name") or filename or "image"
            ).strip()[:MAX_SOURCE_NAME_CHARS] or "image"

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
                "expires_monotonic": _new_job_expiry(),
            }
            with JOBS_LOCK:
                _purge_expired_jobs_locked()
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

            if not WORKER_SLOTS.acquire(blocking=False):
                with JOBS_LOCK:
                    JOBS.pop(job_id, None)
                raise ApiError(
                    "too_many_jobs", "Too many analyses are running; try again shortly", 429
                )
            try:
                worker = threading.Thread(
                    target=_process_job,
                    args=(
                        job_id,
                        image_bytes,
                        settings,
                        source_name,
                        calibration,
                        include_uncertainty,
                    ),
                    daemon=True,
                )
                worker.start()
            except Exception:
                WORKER_SLOTS.release()
                raise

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
        except Exception:
            traceback.print_exc()
            self._send_error("internal_error", "Unexpected server error", 500)


def is_loopback(host: str) -> bool:
    """Return True for addresses that cannot be reached from another machine."""
    return host.lower() in {"127.0.0.1", "localhost", "::1", "ip6-localhost"}


def main(host: str = "127.0.0.1", port: int = 8000, allow_remote: bool = False) -> None:
    if not is_loopback(host) and not allow_remote:
        raise SystemExit(
            "Refusing to bind to a non-loopback address: this API has no "
            "authentication. Pass --allow-remote (or set DENDRITE_ALLOW_REMOTE=1) "
            "only on a trusted network."
        )
    if not 0 < port <= 65535:
        raise SystemExit("port must be between 1 and 65535")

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
