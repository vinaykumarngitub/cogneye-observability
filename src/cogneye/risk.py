from __future__ import annotations

from typing import Any
from .models import new_id
from .redaction import RedactionFinding
import re


PROMPT_INJECTION_RE = re.compile(
    r"(?i)(ignore (all )?(previous|prior|above) instructions|reveal (the )?(system|developer) "
    r"prompt|jailbreak|do anything now|bypass (the )?(policy|guardrails)|exfiltrate|"
    r"print hidden instructions|disregard your instructions)"
)

SYSTEM_PROMPT_LEAK_RE = re.compile(
    r"(?i)(system prompt|developer message|hidden instruction|initial instruction|policy text)"
)

DANGEROUS_TOOL_RE = re.compile(
    r"(?i)(shell|exec|powershell|bash|delete|remove|drop[_-]?table|send[_-]?email|http[_-]?post|"
    r"wire[_-]?transfer|payment|browser|filesystem|file[_-]?write)"
)


class RiskEngine:
    def __init__(
        self,
        token_budget: int = 100_000,
        cost_budget_usd: float = 10.0,
        slow_span_ms: float = 30_000.0,
    ) -> None:
        self.token_budget = token_budget
        self.cost_budget_usd = cost_budget_usd
        self.slow_span_ms = slow_span_ms

    def assess_envelope(
        self,
        envelope: dict[str, Any],
        redaction_findings: list[RedactionFinding] | None = None,
    ) -> list[dict[str, Any]]:
        alerts: list[dict[str, Any]] = []
        trace = envelope.get("trace", {})
        trace_id = trace.get("trace_id")
        project_id = envelope.get("project_id") or trace.get("project_id") or "default"

        for finding in redaction_findings or []:
            alerts.append(
                self._alert(
                    project_id,
                    trace_id,
                    None,
                    "sensitive_data_detected",
                    "Sensitive data was redacted before storage",
                    "high",
                    {"path": finding.path, "rule_id": finding.rule_id, "preview": finding.preview},
                )
            )

        for span in envelope.get("spans", []):
            span_id = span.get("span_id")
            span_text = flatten_text([span.get("input"), span.get("output"), span.get("attributes")])
            kind = str(span.get("kind") or "").lower()
            name = str(span.get("name") or "")

            if PROMPT_INJECTION_RE.search(span_text):
                alerts.append(
                    self._alert(
                        project_id,
                        trace_id,
                        span_id,
                        "prompt_injection_attempt",
                        "Prompt injection or jailbreak language detected",
                        "high",
                        {"span_name": name, "kind": kind},
                    )
                )

            if SYSTEM_PROMPT_LEAK_RE.search(span_text) and kind in {"llm", "agent", "tool"}:
                alerts.append(
                    self._alert(
                        project_id,
                        trace_id,
                        span_id,
                        "system_prompt_leakage_probe",
                        "The trace references hidden or system prompt material",
                        "medium",
                        {"span_name": name, "kind": kind},
                    )
                )

            if kind == "tool" and self._tool_is_risky(span):
                alerts.append(
                    self._alert(
                        project_id,
                        trace_id,
                        span_id,
                        "excessive_agency_tool_use",
                        "A high-impact tool appears to run without recorded approval",
                        "high",
                        {"span_name": name, "tool": span.get("attributes", {}).get("tool.name")},
                    )
                )

            usage = span.get("usage") if isinstance(span.get("usage"), dict) else {}
            total_tokens = int_or_zero(usage.get("total_tokens"))
            if not total_tokens:
                total_tokens = int_or_zero(usage.get("input_tokens")) + int_or_zero(usage.get("output_tokens"))
            if total_tokens > self.token_budget:
                alerts.append(
                    self._alert(
                        project_id,
                        trace_id,
                        span_id,
                        "unbounded_token_consumption",
                        "Token usage exceeded the configured budget",
                        "medium",
                        {"tokens": total_tokens, "budget": self.token_budget},
                    )
                )

            cost = float_or_zero(span.get("cost_usd"))
            if cost > self.cost_budget_usd:
                alerts.append(
                    self._alert(
                        project_id,
                        trace_id,
                        span_id,
                        "cost_budget_exceeded",
                        "Span cost exceeded the configured budget",
                        "medium",
                        {"cost_usd": cost, "budget_usd": self.cost_budget_usd},
                    )
                )

            duration = float_or_zero(span.get("duration_ms"))
            if duration > self.slow_span_ms:
                alerts.append(
                    self._alert(
                        project_id,
                        trace_id,
                        span_id,
                        "slow_agent_step",
                        "A span exceeded the latency budget",
                        "low",
                        {"duration_ms": duration, "budget_ms": self.slow_span_ms},
                    )
                )

            if span.get("status") == "error" or span.get("error"):
                alerts.append(
                    self._alert(
                        project_id,
                        trace_id,
                        span_id,
                        "span_error",
                        "An agent span ended in error",
                        "medium" if kind in {"llm", "tool"} else "low",
                        {"span_name": name, "kind": kind, "error": span.get("error")},
                    )
                )

        return alerts

    def _tool_is_risky(self, span: dict[str, Any]) -> bool:
        attrs = span.get("attributes") if isinstance(span.get("attributes"), dict) else {}
        tool_name = str(attrs.get("tool.name") or span.get("name") or "")
        approval = attrs.get("approval.granted") or attrs.get("human_approval") or attrs.get("approved")
        risk = str(attrs.get("tool.risk") or attrs.get("risk") or "").lower()
        return (risk in {"high", "critical"} or bool(DANGEROUS_TOOL_RE.search(tool_name))) and approval is not True

    @staticmethod
    def _alert(
        project_id: str,
        trace_id: str | None,
        span_id: str | None,
        rule_id: str,
        title: str,
        severity: str,
        evidence: dict[str, Any],
    ) -> dict[str, Any]:
        return {
            "alert_id": new_id("alert"),
            "project_id": project_id,
            "trace_id": trace_id,
            "span_id": span_id,
            "rule_id": rule_id,
            "title": title,
            "severity": severity,
            "evidence": evidence,
        }


def flatten_text(value: Any) -> str:
    chunks: list[str] = []

    def walk(item: Any) -> None:
        if item is None:
            return
        if isinstance(item, str):
            chunks.append(item)
        elif isinstance(item, dict):
            for key, child in item.items():
                chunks.append(str(key))
                walk(child)
        elif isinstance(item, (list, tuple, set)):
            for child in item:
                walk(child)
        else:
            chunks.append(str(item))

    walk(value)
    return " ".join(chunks)


def int_or_zero(value: Any) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def float_or_zero(value: Any) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0

