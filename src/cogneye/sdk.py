from __future__ import annotations

from contextlib import AbstractContextManager
from pathlib import Path
from queue import Empty, Full, Queue
from threading import Event, Lock, Thread
from time import perf_counter
from typing import Any
from urllib import request
from urllib.error import URLError, HTTPError
from .models import TRACE_STATUS_ERROR, TRACE_STATUS_OK, new_id, utc_now_iso
from .otel import to_otel_attributes
from .redaction import Redactor
import json
import traceback


class HttpTransport:
    def __init__(self, endpoint: str, api_key: str, timeout: float = 5.0) -> None:
        self.endpoint = endpoint.rstrip("/")
        self.api_key = api_key
        self.timeout = timeout

    def send(self, envelope: dict[str, Any]) -> None:
        body = json.dumps(envelope, ensure_ascii=True, default=str).encode("utf-8")
        req = request.Request(
            f"{self.endpoint}/v1/traces",
            data=body,
            method="POST",
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
                "User-Agent": "cogneye-python-sdk/0.1",
            },
        )
        with request.urlopen(req, timeout=self.timeout) as response:
            if response.status >= 300:
                raise RuntimeError(f"ingestion failed: HTTP {response.status}")


class OfflineSpool:
    def __init__(self, path: str | Path = ".cogneye_spool/traces.jsonl") -> None:
        self.path = Path(path)
        self.lock = Lock()

    def write(self, envelope: dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        line = json.dumps(envelope, ensure_ascii=True, default=str)
        with self.lock, self.path.open("a", encoding="utf-8") as handle:
            handle.write(line + "\n")

    def replay(self, transport: HttpTransport) -> int:
        if not self.path.exists():
            return 0
        sent = 0
        keep: list[str] = []
        with self.lock:
            lines = self.path.read_text(encoding="utf-8").splitlines()
            for line in lines:
                if not line.strip():
                    continue
                try:
                    envelope = json.loads(line)
                    transport.send(envelope)
                    sent += 1
                except Exception:
                    keep.append(line)
            if keep:
                self.path.write_text("\n".join(keep) + "\n", encoding="utf-8")
            else:
                self.path.unlink(missing_ok=True)
        return sent


class CognEyeClient:
    def __init__(
        self,
        endpoint: str = "http://127.0.0.1:8080",
        api_key: str = "dev-key",
        project_id: str = "default",
        async_mode: bool = True,
        max_queue: int = 1000,
        spool_path: str | Path = ".cogneye_spool/traces.jsonl",
        redact: bool = True,
        transport: HttpTransport | None = None,
    ) -> None:
        self.project_id = project_id
        self.transport = transport or HttpTransport(endpoint, api_key)
        self.redactor = Redactor(enabled=redact)
        self.spool = OfflineSpool(spool_path)
        self.async_mode = async_mode
        self.queue: Queue[dict[str, Any] | None] = Queue(maxsize=max_queue)
        self.closed = Event()
        self.worker: Thread | None = None
        if async_mode:
            self.worker = Thread(target=self._worker, name="cogneye-sdk", daemon=True)
            self.worker.start()

    def trace(
        self,
        name: str,
        session_id: str | None = None,
        user_id: str | None = None,
        tags: list[str] | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> "TraceRecorder":
        return TraceRecorder(
            client=self,
            name=name,
            session_id=session_id,
            user_id=user_id,
            tags=tags or [],
            metadata=metadata or {},
        )

    def submit(self, envelope: dict[str, Any]) -> None:
        safe = self.redactor.redact(envelope).value
        if self.async_mode:
            try:
                self.queue.put_nowait(safe)
            except Full:
                self.spool.write(safe)
        else:
            self._send_or_spool(safe)

    def flush(self) -> None:
        if self.async_mode:
            self.queue.join()
        try:
            self.spool.replay(self.transport)
        except Exception:
            pass

    def close(self) -> None:
        if self.closed.is_set():
            return
        self.flush()
        self.closed.set()
        if self.async_mode:
            self.queue.put(None)
            if self.worker:
                self.worker.join(timeout=2)

    def _worker(self) -> None:
        while not self.closed.is_set():
            try:
                envelope = self.queue.get(timeout=0.2)
            except Empty:
                continue
            if envelope is None:
                self.queue.task_done()
                break
            try:
                self._send_or_spool(envelope)
            finally:
                self.queue.task_done()

    def _send_or_spool(self, envelope: dict[str, Any]) -> None:
        try:
            self.transport.send(envelope)
        except (HTTPError, URLError, TimeoutError, OSError, RuntimeError):
            self.spool.write(envelope)


class TraceRecorder(AbstractContextManager["TraceRecorder"]):
    def __init__(
        self,
        client: CognEyeClient,
        name: str,
        session_id: str | None,
        user_id: str | None,
        tags: list[str],
        metadata: dict[str, Any],
    ) -> None:
        self.client = client
        self.trace_id = new_id("trace")
        self.name = name
        self.session_id = session_id
        self.user_id = user_id
        self.tags = tags
        self.metadata = metadata
        self.started_at = utc_now_iso()
        self.ended_at: str | None = None
        self.status = TRACE_STATUS_OK
        self.spans: list[dict[str, Any]] = []
        self.events: list[dict[str, Any]] = []
        self.eval_scores: list[dict[str, Any]] = []
        self._span_stack: list[SpanRecorder] = []

    def __enter__(self) -> "TraceRecorder":
        return self

    def __exit__(self, exc_type: Any, exc: BaseException | None, tb: Any) -> bool:
        self.ended_at = utc_now_iso()
        if exc is not None:
            self.status = TRACE_STATUS_ERROR
            self.event(
                "trace.exception",
                severity="error",
                attributes={"exception.type": exc.__class__.__name__, "exception.message": str(exc)},
            )
        self.client.submit(self.to_envelope())
        return False

    def span(
        self,
        name: str,
        kind: str = "custom",
        input: Any = None,
        attributes: dict[str, Any] | None = None,
    ) -> "SpanRecorder":
        parent = self._span_stack[-1].span_id if self._span_stack else None
        return SpanRecorder(self, name=name, kind=kind, parent_span_id=parent, input=input, attributes=attributes or {})

    def event(self, name: str, severity: str = "info", attributes: dict[str, Any] | None = None) -> None:
        self.events.append(
            {
                "event_id": new_id("event"),
                "trace_id": self.trace_id,
                "project_id": self.client.project_id,
                "name": name,
                "timestamp": utc_now_iso(),
                "severity": severity,
                "attributes": attributes or {},
            }
        )

    def score(
        self,
        name: str,
        value: float | int | None = None,
        label: str | None = None,
        comment: str | None = None,
        span_id: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        self.eval_scores.append(
            {
                "score_id": new_id("score"),
                "trace_id": self.trace_id,
                "span_id": span_id,
                "project_id": self.client.project_id,
                "name": name,
                "value": value,
                "label": label,
                "comment": comment,
                "metadata": metadata or {},
                "created_at": utc_now_iso(),
            }
        )

    def to_envelope(self) -> dict[str, Any]:
        return {
            "project_id": self.client.project_id,
            "trace": {
                "trace_id": self.trace_id,
                "project_id": self.client.project_id,
                "name": self.name,
                "session_id": self.session_id,
                "user_id": self.user_id,
                "started_at": self.started_at,
                "ended_at": self.ended_at,
                "status": self.status,
                "tags": self.tags,
                "metadata": self.metadata,
            },
            "spans": self.spans,
            "events": self.events,
            "eval_scores": self.eval_scores,
        }


class SpanRecorder(AbstractContextManager["SpanRecorder"]):
    def __init__(
        self,
        trace: TraceRecorder,
        name: str,
        kind: str,
        parent_span_id: str | None,
        input: Any,
        attributes: dict[str, Any],
    ) -> None:
        self.trace = trace
        self.span_id = new_id("span")
        self.name = name
        self.kind = kind
        self.parent_span_id = parent_span_id
        self.input = input
        self.output: Any = None
        self.attributes = attributes
        self.usage: dict[str, Any] = {}
        self.cost_usd: float | None = None
        self.error: Any = None
        self.status = TRACE_STATUS_OK
        self.started_at = utc_now_iso()
        self.ended_at: str | None = None
        self._timer = perf_counter()

    def __enter__(self) -> "SpanRecorder":
        self.trace._span_stack.append(self)
        return self

    def __exit__(self, exc_type: Any, exc: BaseException | None, tb: Any) -> bool:
        self.ended_at = utc_now_iso()
        duration_ms = (perf_counter() - self._timer) * 1000
        if exc is not None:
            self.status = TRACE_STATUS_ERROR
            self.error = {
                "type": exc.__class__.__name__,
                "message": str(exc),
                "stacktrace": "".join(traceback.format_exception(exc_type, exc, tb)),
            }
            self.trace.status = TRACE_STATUS_ERROR
        while self.trace._span_stack and self.trace._span_stack[-1] is not self:
            self.trace._span_stack.pop()
        if self.trace._span_stack:
            self.trace._span_stack.pop()
        span = {
            "span_id": self.span_id,
            "trace_id": self.trace.trace_id,
            "project_id": self.trace.client.project_id,
            "parent_span_id": self.parent_span_id,
            "name": self.name,
            "kind": self.kind,
            "started_at": self.started_at,
            "ended_at": self.ended_at,
            "duration_ms": duration_ms,
            "status": self.status,
            "input": self.input,
            "output": self.output,
            "attributes": self.attributes,
            "usage": self.usage,
            "cost_usd": self.cost_usd,
            "error": self.error,
        }
        span["attributes"] = to_otel_attributes(span)
        self.trace.spans.append(span)
        return False

    def set_output(self, output: Any) -> None:
        self.output = output

    def set_usage(
        self,
        input_tokens: int | None = None,
        output_tokens: int | None = None,
        total_tokens: int | None = None,
        cost_usd: float | None = None,
        **extra: Any,
    ) -> None:
        if input_tokens is not None:
            self.usage["input_tokens"] = input_tokens
        if output_tokens is not None:
            self.usage["output_tokens"] = output_tokens
        if total_tokens is not None:
            self.usage["total_tokens"] = total_tokens
        elif input_tokens is not None or output_tokens is not None:
            self.usage["total_tokens"] = (input_tokens or 0) + (output_tokens or 0)
        if cost_usd is not None:
            self.cost_usd = cost_usd
        self.usage.update(extra)

    def set_attribute(self, key: str, value: Any) -> None:
        self.attributes[key] = value

    def mark_error(self, message: str, error_type: str = "error") -> None:
        self.status = TRACE_STATUS_ERROR
        self.error = {"type": error_type, "message": message}
        self.trace.status = TRACE_STATUS_ERROR

