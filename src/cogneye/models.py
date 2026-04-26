from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import uuid4
import json


TRACE_STATUS_OK = "ok"
TRACE_STATUS_ERROR = "error"
TRACE_STATUS_RUNNING = "running"


SPAN_KIND_AGENT = "agent"
SPAN_KIND_LLM = "llm"
SPAN_KIND_TOOL = "tool"
SPAN_KIND_RETRIEVAL = "retrieval"
SPAN_KIND_MEMORY = "memory"
SPAN_KIND_GUARDRAIL = "guardrail"
SPAN_KIND_EVAL = "eval"
SPAN_KIND_CUSTOM = "custom"


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid4().hex}"


def json_dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=True, sort_keys=True, default=str, separators=(",", ":"))


def json_loads(value: str | None, default: Any = None) -> Any:
    if value is None or value == "":
        return default
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return default


def coerce_mapping(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def coerce_list(value: Any) -> list[Any]:
    return value if isinstance(value, list) else []


def iso_to_epoch_ms(value: str | None) -> float | None:
    if not value:
        return None
    try:
        normalized = value.replace("Z", "+00:00")
        return datetime.fromisoformat(normalized).timestamp() * 1000
    except (TypeError, ValueError):
        return None


def duration_ms(started_at: str | None, ended_at: str | None) -> float | None:
    start = iso_to_epoch_ms(started_at)
    end = iso_to_epoch_ms(ended_at)
    if start is None or end is None:
        return None
    return max(0.0, end - start)


def normalize_envelope(payload: dict[str, Any], default_project_id: str = "default") -> dict[str, Any]:
    """Normalize a native CognEye ingestion payload.

    The function is deliberately permissive at the boundary and strict in what it stores:
    missing identifiers are generated, timestamps are filled, and nested data is kept JSON-safe.
    """

    project_id = (
        payload.get("project_id")
        or payload.get("projectId")
        or coerce_mapping(payload.get("trace")).get("project_id")
        or default_project_id
    )
    project_id = str(project_id)

    trace_in = coerce_mapping(payload.get("trace"))
    trace_id = str(trace_in.get("trace_id") or payload.get("trace_id") or new_id("trace"))
    now = utc_now_iso()
    trace = {
        "trace_id": trace_id,
        "project_id": project_id,
        "name": str(trace_in.get("name") or payload.get("name") or "agent-trace"),
        "session_id": trace_in.get("session_id") or payload.get("session_id"),
        "user_id": trace_in.get("user_id") or payload.get("user_id"),
        "started_at": trace_in.get("started_at") or payload.get("started_at") or now,
        "ended_at": trace_in.get("ended_at") or payload.get("ended_at"),
        "status": trace_in.get("status") or payload.get("status") or TRACE_STATUS_OK,
        "tags": coerce_list(trace_in.get("tags") or payload.get("tags")),
        "metadata": coerce_mapping(trace_in.get("metadata") or payload.get("metadata")),
    }

    spans: list[dict[str, Any]] = []
    for raw_span in coerce_list(payload.get("spans")):
        if not isinstance(raw_span, dict):
            continue
        span_id = str(raw_span.get("span_id") or raw_span.get("spanId") or new_id("span"))
        started_at = raw_span.get("started_at") or raw_span.get("startedAt") or trace["started_at"]
        ended_at = raw_span.get("ended_at") or raw_span.get("endedAt")
        span = {
            "span_id": span_id,
            "trace_id": str(raw_span.get("trace_id") or raw_span.get("traceId") or trace_id),
            "project_id": str(raw_span.get("project_id") or raw_span.get("projectId") or project_id),
            "parent_span_id": raw_span.get("parent_span_id") or raw_span.get("parentSpanId"),
            "name": str(raw_span.get("name") or "span"),
            "kind": str(raw_span.get("kind") or SPAN_KIND_CUSTOM).lower(),
            "started_at": started_at,
            "ended_at": ended_at,
            "duration_ms": raw_span.get("duration_ms") or duration_ms(started_at, ended_at),
            "status": raw_span.get("status") or TRACE_STATUS_OK,
            "input": raw_span.get("input"),
            "output": raw_span.get("output"),
            "attributes": coerce_mapping(raw_span.get("attributes")),
            "usage": coerce_mapping(raw_span.get("usage")),
            "cost_usd": raw_span.get("cost_usd") or raw_span.get("costUsd"),
            "error": raw_span.get("error"),
        }
        spans.append(span)

    events: list[dict[str, Any]] = []
    for raw_event in coerce_list(payload.get("events")):
        if not isinstance(raw_event, dict):
            continue
        events.append(
            {
                "event_id": str(raw_event.get("event_id") or raw_event.get("eventId") or new_id("event")),
                "trace_id": str(raw_event.get("trace_id") or raw_event.get("traceId") or trace_id),
                "span_id": raw_event.get("span_id") or raw_event.get("spanId"),
                "project_id": str(raw_event.get("project_id") or raw_event.get("projectId") or project_id),
                "name": str(raw_event.get("name") or "event"),
                "timestamp": raw_event.get("timestamp") or now,
                "severity": str(raw_event.get("severity") or "info").lower(),
                "attributes": coerce_mapping(raw_event.get("attributes")),
            }
        )

    eval_scores: list[dict[str, Any]] = []
    for raw_score in coerce_list(payload.get("eval_scores") or payload.get("scores")):
        if not isinstance(raw_score, dict):
            continue
        eval_scores.append(
            {
                "score_id": str(raw_score.get("score_id") or raw_score.get("scoreId") or new_id("score")),
                "trace_id": str(raw_score.get("trace_id") or raw_score.get("traceId") or trace_id),
                "span_id": raw_score.get("span_id") or raw_score.get("spanId"),
                "project_id": str(raw_score.get("project_id") or raw_score.get("projectId") or project_id),
                "name": str(raw_score.get("name") or "score"),
                "value": raw_score.get("value"),
                "label": raw_score.get("label"),
                "comment": raw_score.get("comment"),
                "metadata": coerce_mapping(raw_score.get("metadata")),
                "created_at": raw_score.get("created_at") or now,
            }
        )

    return {"project_id": project_id, "trace": trace, "spans": spans, "events": events, "eval_scores": eval_scores}


def normalize_native_payload(payload: dict[str, Any], default_project_id: str = "default") -> list[dict[str, Any]]:
    if isinstance(payload.get("batch"), list):
        return [normalize_envelope(item, default_project_id) for item in payload["batch"] if isinstance(item, dict)]
    return [normalize_envelope(payload, default_project_id)]

