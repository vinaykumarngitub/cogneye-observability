from __future__ import annotations

from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlparse
from .auth import AuthConfig, parse_auth_header
from .models import normalize_native_payload, utc_now_iso
from .otel import parse_otlp_json
from .redaction import Redactor
from .risk import RiskEngine
from .storage import TelemetryStore
from .ui import dashboard_html
import json
import os


DEFAULT_MAX_BODY_BYTES = 5 * 1024 * 1024


class CognEyeHandler(BaseHTTPRequestHandler):
    store: TelemetryStore
    auth: AuthConfig
    redactor: Redactor
    risk_engine: RiskEngine
    max_body_bytes: int = DEFAULT_MAX_BODY_BYTES

    server_version = "CognEye/0.1"

    def do_OPTIONS(self) -> None:
        self.send_response(HTTPStatus.NO_CONTENT)
        self._cors()
        self.end_headers()

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"
        query = parse_qs(parsed.query)

        if path == "/health":
            self._send_json({"status": "ok", "time": utc_now_iso()})
            return
        if path == "/ui":
            self._send_html(dashboard_html())
            return
        if path == "/":
            self.send_response(HTTPStatus.FOUND)
            self.send_header("Location", "/ui")
            self.end_headers()
            return

        if not self._authorized():
            self._send_json({"error": "unauthorized"}, HTTPStatus.UNAUTHORIZED)
            return

        if path == "/v1/traces":
            project_id = _one(query, "project_id")
            limit = _int(_one(query, "limit"), 50)
            self._send_json(self.store.list_traces(project_id=project_id, limit=limit))
            return
        if path.startswith("/v1/traces/"):
            trace_id = path.removeprefix("/v1/traces/")
            trace = self.store.get_trace(trace_id)
            if trace is None:
                self._send_json({"error": "trace not found"}, HTTPStatus.NOT_FOUND)
                return
            self._send_json(trace)
            return
        if path == "/v1/security/alerts":
            project_id = _one(query, "project_id")
            severity = _one(query, "severity")
            limit = _int(_one(query, "limit"), 100)
            self._send_json(self.store.list_alerts(project_id=project_id, severity=severity, limit=limit))
            return
        if path == "/v1/metrics/summary":
            project_id = _one(query, "project_id")
            self._send_json(self.store.summary(project_id=project_id))
            return

        self._send_json({"error": "not found"}, HTTPStatus.NOT_FOUND)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"

        if not self._authorized():
            self._send_json({"error": "unauthorized"}, HTTPStatus.UNAUTHORIZED)
            return

        if path == "/v1/traces":
            payload = self._read_json()
            if payload is None:
                return
            if "resourceSpans" in payload:
                envelopes = parse_otlp_json(payload)
            else:
                envelopes = normalize_native_payload(payload)

            totals = {"traces": 0, "spans": 0, "events": 0, "eval_scores": 0, "security_alerts": 0}
            for envelope in envelopes:
                redacted = self.redactor.redact(envelope)
                safe_envelope = redacted.value
                alerts = self.risk_engine.assess_envelope(safe_envelope, redacted.findings)
                counts = self.store.ingest_envelope(safe_envelope, alerts)
                for key, value in counts.items():
                    totals[key] = totals.get(key, 0) + value
            self._send_json({"accepted": True, "counts": totals}, HTTPStatus.ACCEPTED)
            return

        if path == "/v1/eval-scores":
            payload = self._read_json()
            if payload is None:
                return
            if not payload.get("trace_id"):
                self._send_json({"error": "trace_id is required"}, HTTPStatus.BAD_REQUEST)
                return
            envelope = normalize_native_payload({"trace": {"trace_id": payload.get("trace_id")}, "eval_scores": [payload]})[0]
            self.store.add_eval_score(envelope["eval_scores"][0])
            self._send_json({"accepted": True}, HTTPStatus.ACCEPTED)
            return

        self._send_json({"error": "not found"}, HTTPStatus.NOT_FOUND)

    def log_message(self, fmt: str, *args: Any) -> None:
        if os.getenv("COGNEYE_ACCESS_LOG", "false").lower() in {"1", "true", "yes"}:
            super().log_message(fmt, *args)

    def _read_json(self) -> dict[str, Any] | None:
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self._send_json({"error": "invalid content-length"}, HTTPStatus.BAD_REQUEST)
            return None
        if length <= 0:
            self._send_json({"error": "empty body"}, HTTPStatus.BAD_REQUEST)
            return None
        if length > self.max_body_bytes:
            self._send_json({"error": "request body too large"}, HTTPStatus.REQUEST_ENTITY_TOO_LARGE)
            return None
        raw = self.rfile.read(length)
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._send_json({"error": "invalid json"}, HTTPStatus.BAD_REQUEST)
            return None
        if not isinstance(payload, dict):
            self._send_json({"error": "json object required"}, HTTPStatus.BAD_REQUEST)
            return None
        return payload

    def _authorized(self) -> bool:
        key = parse_auth_header(dict(self.headers.items()))
        return self.auth.verify(key)

    def _send_json(self, payload: Any, status: HTTPStatus = HTTPStatus.OK) -> None:
        body = json.dumps(payload, ensure_ascii=True, default=str).encode("utf-8")
        self.send_response(status)
        self._cors()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_html(self, html: str, status: HTTPStatus = HTTPStatus.OK) -> None:
        body = html.encode("utf-8")
        self.send_response(status)
        self._cors()
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _cors(self) -> None:
        self.send_header("Access-Control-Allow-Origin", os.getenv("COGNEYE_CORS_ORIGIN", "*"))
        self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type, X-Cogneye-Api-Key")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")


def make_handler(
    store: TelemetryStore,
    auth: AuthConfig | None = None,
    redactor: Redactor | None = None,
    risk_engine: RiskEngine | None = None,
    max_body_bytes: int | None = None,
) -> type[CognEyeHandler]:
    class ConfiguredHandler(CognEyeHandler):
        pass

    ConfiguredHandler.store = store
    ConfiguredHandler.auth = auth or AuthConfig.from_env()
    ConfiguredHandler.redactor = redactor or Redactor(enabled=True)
    ConfiguredHandler.risk_engine = risk_engine or RiskEngine()
    ConfiguredHandler.max_body_bytes = max_body_bytes or int(
        os.getenv("COGNEYE_MAX_BODY_BYTES", str(DEFAULT_MAX_BODY_BYTES))
    )
    return ConfiguredHandler


def run_server(
    host: str = "127.0.0.1",
    port: int = 8080,
    db_path: str = ".cogneye/cogneye.db",
    auth: AuthConfig | None = None,
) -> None:
    store = TelemetryStore(db_path)
    handler = make_handler(store=store, auth=auth)
    httpd = ThreadingHTTPServer((host, port), handler)
    print(f"CognEye listening on http://{host}:{port}/ui")
    httpd.serve_forever()


def _one(query: dict[str, list[str]], key: str) -> str | None:
    values = query.get(key)
    return values[0] if values else None


def _int(value: str | None, default: int) -> int:
    try:
        return int(value) if value is not None else default
    except ValueError:
        return default
