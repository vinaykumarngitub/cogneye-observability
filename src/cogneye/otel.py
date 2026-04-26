from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from .models import normalize_envelope, new_id


OTEL_TO_COGNEYE_KIND = {
    "llm": "llm",
    "agent": "agent",
    "tool": "tool",
    "retriever": "retrieval",
    "retrieval": "retrieval",
    "embedding": "retrieval",
    "chain": "agent",
}


def to_otel_attributes(span: dict[str, Any]) -> dict[str, Any]:
    """Return a dual OpenTelemetry GenAI and OpenInference-friendly attribute set."""

    attrs = dict(span.get("attributes") or {})
    kind = str(span.get("kind") or "custom").lower()
    usage = span.get("usage") if isinstance(span.get("usage"), dict) else {}

    if kind == "llm":
        attrs.setdefault("gen_ai.operation.name", attrs.get("gen_ai.operation.name", "chat"))
        attrs.setdefault("gen_ai.provider.name", attrs.get("gen_ai.provider.name", "unknown"))
        attrs.setdefault("openinference.span.kind", "LLM")
    elif kind == "tool":
        attrs.setdefault("gen_ai.operation.name", "execute_tool")
        attrs.setdefault("openinference.span.kind", "TOOL")
    elif kind == "retrieval":
        attrs.setdefault("gen_ai.operation.name", "retrieval")
        attrs.setdefault("openinference.span.kind", "RETRIEVER")
    elif kind == "agent":
        attrs.setdefault("gen_ai.operation.name", "invoke_agent")
        attrs.setdefault("openinference.span.kind", "AGENT")
    else:
        attrs.setdefault("openinference.span.kind", "CHAIN")

    if "input_tokens" in usage:
        attrs.setdefault("gen_ai.usage.input_tokens", usage["input_tokens"])
        attrs.setdefault("llm.token_count.prompt", usage["input_tokens"])
    if "output_tokens" in usage:
        attrs.setdefault("gen_ai.usage.output_tokens", usage["output_tokens"])
        attrs.setdefault("llm.token_count.completion", usage["output_tokens"])
    if "total_tokens" in usage:
        attrs.setdefault("llm.token_count.total", usage["total_tokens"])
    if span.get("cost_usd") is not None:
        attrs.setdefault("llm.cost.total", span["cost_usd"])

    return attrs


def parse_otlp_json(payload: dict[str, Any], default_project_id: str = "default") -> list[dict[str, Any]]:
    """Parse a useful subset of OTLP/HTTP JSON trace payloads.

    This is not a protobuf receiver. It supports the JSON shape produced by OTLP/HTTP:
    resourceSpans -> scopeSpans -> spans. Unknown fields are preserved as span attributes.
    """

    envelopes: dict[str, dict[str, Any]] = {}
    for resource_span in payload.get("resourceSpans", []):
        resource_attrs = _attrs_to_dict(resource_span.get("resource", {}).get("attributes", []))
        project_id = str(
            resource_attrs.get("cogneye.project_id")
            or resource_attrs.get("service.name")
            or default_project_id
        )
        for scope_span in resource_span.get("scopeSpans", []):
            scope_attrs = _attrs_to_dict(scope_span.get("scope", {}).get("attributes", []))
            for raw_span in scope_span.get("spans", []):
                trace_id = raw_span.get("traceId") or new_id("trace")
                trace = envelopes.setdefault(
                    trace_id,
                    {
                        "project_id": project_id,
                        "trace": {
                            "trace_id": trace_id,
                            "project_id": project_id,
                            "name": resource_attrs.get("service.name") or "otlp-trace",
                            "session_id": resource_attrs.get("session.id"),
                            "user_id": resource_attrs.get("enduser.id") or resource_attrs.get("user.id"),
                            "started_at": _nanos_to_iso(raw_span.get("startTimeUnixNano")),
                            "ended_at": _nanos_to_iso(raw_span.get("endTimeUnixNano")),
                            "status": "ok",
                            "tags": ["otlp"],
                            "metadata": {"resource": resource_attrs},
                        },
                        "spans": [],
                        "events": [],
                    },
                )
                span_attrs = {}
                span_attrs.update(resource_attrs)
                span_attrs.update(scope_attrs)
                span_attrs.update(_attrs_to_dict(raw_span.get("attributes", [])))
                status = _status(raw_span.get("status"))
                if status == "error":
                    trace["trace"]["status"] = "error"
                span = {
                    "span_id": raw_span.get("spanId") or new_id("span"),
                    "trace_id": trace_id,
                    "project_id": project_id,
                    "parent_span_id": raw_span.get("parentSpanId") or None,
                    "name": raw_span.get("name") or "otlp-span",
                    "kind": _kind_from_attrs(span_attrs),
                    "started_at": _nanos_to_iso(raw_span.get("startTimeUnixNano")),
                    "ended_at": _nanos_to_iso(raw_span.get("endTimeUnixNano")),
                    "status": status,
                    "attributes": span_attrs,
                    "usage": _usage_from_attrs(span_attrs),
                    "cost_usd": span_attrs.get("llm.cost.total") or span_attrs.get("gen_ai.usage.cost_usd"),
                    "error": raw_span.get("status") if status == "error" else None,
                }
                trace["spans"].append(span)
                for raw_event in raw_span.get("events", []):
                    trace["events"].append(
                        {
                            "event_id": new_id("event"),
                            "trace_id": trace_id,
                            "span_id": span["span_id"],
                            "project_id": project_id,
                            "name": raw_event.get("name") or "event",
                            "timestamp": _nanos_to_iso(raw_event.get("timeUnixNano")),
                            "severity": "info",
                            "attributes": _attrs_to_dict(raw_event.get("attributes", [])),
                        }
                    )

    return [normalize_envelope(envelope, default_project_id) for envelope in envelopes.values()]


def _attrs_to_dict(attributes: list[dict[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for attr in attributes or []:
        key = attr.get("key")
        if key:
            result[str(key)] = _otlp_value(attr.get("value", {}))
    return result


def _otlp_value(value: dict[str, Any]) -> Any:
    for key in ("stringValue", "boolValue", "intValue", "doubleValue", "bytesValue"):
        if key in value:
            raw = value[key]
            if key == "intValue":
                try:
                    return int(raw)
                except (TypeError, ValueError):
                    return raw
            if key == "doubleValue":
                try:
                    return float(raw)
                except (TypeError, ValueError):
                    return raw
            return raw
    if "arrayValue" in value:
        return [_otlp_value(item) for item in value.get("arrayValue", {}).get("values", [])]
    if "kvlistValue" in value:
        return _attrs_to_dict(value.get("kvlistValue", {}).get("values", []))
    return None


def _nanos_to_iso(value: Any) -> str:
    try:
        seconds = int(value) / 1_000_000_000
        return datetime.fromtimestamp(seconds, tz=timezone.utc).isoformat(timespec="milliseconds")
    except (TypeError, ValueError, OSError):
        return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def _status(value: dict[str, Any] | None) -> str:
    if not isinstance(value, dict):
        return "ok"
    code = value.get("code")
    if code in {2, "2", "STATUS_CODE_ERROR", "ERROR"}:
        return "error"
    return "ok"


def _kind_from_attrs(attrs: dict[str, Any]) -> str:
    openinference_kind = str(attrs.get("openinference.span.kind") or "").lower()
    genai_operation = str(attrs.get("gen_ai.operation.name") or "").lower()
    if openinference_kind in OTEL_TO_COGNEYE_KIND:
        return OTEL_TO_COGNEYE_KIND[openinference_kind]
    if genai_operation in OTEL_TO_COGNEYE_KIND:
        return OTEL_TO_COGNEYE_KIND[genai_operation]
    if genai_operation == "execute_tool":
        return "tool"
    return "custom"


def _usage_from_attrs(attrs: dict[str, Any]) -> dict[str, int]:
    usage: dict[str, int] = {}
    mappings = {
        "input_tokens": ("gen_ai.usage.input_tokens", "llm.token_count.prompt"),
        "output_tokens": ("gen_ai.usage.output_tokens", "llm.token_count.completion"),
        "total_tokens": ("llm.token_count.total", "gen_ai.usage.total_tokens"),
    }
    for target, source_keys in mappings.items():
        for source_key in source_keys:
            if source_key in attrs:
                try:
                    usage[target] = int(attrs[source_key])
                    break
                except (TypeError, ValueError):
                    pass
    return usage

