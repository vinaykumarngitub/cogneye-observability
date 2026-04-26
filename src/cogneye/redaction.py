from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any
import re


REDACTION = "[REDACTED]"

SENSITIVE_KEY_RE = re.compile(
    r"(?i)(api[_-]?key|authorization|bearer|client[_-]?secret|cookie|credential|password|"
    r"private[_-]?key|refresh[_-]?token|access[_-]?token|id[_-]?token|session[_-]?token|secret)"
)

STRING_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("bearer_token", re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._\-~+/]+=*")),
    ("openai_key", re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b")),
    ("aws_access_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("email", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")),
    ("ssn", re.compile(r"\b\d{3}-\d{2}-\d{4}\b")),
    ("phone", re.compile(r"(?<!\d)(?:\+?\d{1,3}[-.\s]?)?(?:\(?\d{3}\)?[-.\s]?){2}\d{4}(?!\d)")),
]

CREDIT_CARD_RE = re.compile(r"(?<!\d)(?:\d[ -]*?){13,19}(?!\d)")


@dataclass
class RedactionFinding:
    rule_id: str
    path: str
    preview: str = ""


@dataclass
class RedactionResult:
    value: Any
    findings: list[RedactionFinding] = field(default_factory=list)


def _luhn_valid(candidate: str) -> bool:
    digits = [int(ch) for ch in candidate if ch.isdigit()]
    if len(digits) < 13 or len(digits) > 19:
        return False
    checksum = 0
    parity = len(digits) % 2
    for index, digit in enumerate(digits):
        if index % 2 == parity:
            digit *= 2
            if digit > 9:
                digit -= 9
        checksum += digit
    return checksum % 10 == 0


class Redactor:
    def __init__(self, enabled: bool = True) -> None:
        self.enabled = enabled

    def redact(self, value: Any) -> RedactionResult:
        if not self.enabled:
            return RedactionResult(value=value)
        findings: list[RedactionFinding] = []
        redacted = self._redact_value(value, "$", findings)
        return RedactionResult(value=redacted, findings=findings)

    def _redact_value(self, value: Any, path: str, findings: list[RedactionFinding]) -> Any:
        if isinstance(value, dict):
            result: dict[str, Any] = {}
            for key, child in value.items():
                key_text = str(key)
                child_path = f"{path}.{key_text}"
                if SENSITIVE_KEY_RE.search(key_text):
                    findings.append(RedactionFinding("sensitive_key", child_path, preview=key_text))
                    result[key_text] = REDACTION
                else:
                    result[key_text] = self._redact_value(child, child_path, findings)
            return result
        if isinstance(value, list):
            return [self._redact_value(child, f"{path}[{index}]", findings) for index, child in enumerate(value)]
        if isinstance(value, tuple):
            return [self._redact_value(child, f"{path}[{index}]", findings) for index, child in enumerate(value)]
        if isinstance(value, str):
            return self._redact_string(value, path, findings)
        return value

    def _redact_string(self, value: str, path: str, findings: list[RedactionFinding]) -> str:
        redacted = value
        for rule_id, pattern in STRING_PATTERNS:
            if pattern.search(redacted):
                findings.append(RedactionFinding(rule_id, path, preview=_preview(redacted)))
                redacted = pattern.sub(REDACTION, redacted)

        def replace_card(match: re.Match[str]) -> str:
            candidate = match.group(0)
            if _luhn_valid(candidate):
                findings.append(RedactionFinding("credit_card", path, preview=_preview(candidate)))
                return REDACTION
            return candidate

        return CREDIT_CARD_RE.sub(replace_card, redacted)


def _preview(value: str, limit: int = 48) -> str:
    clean = " ".join(value.split())
    if len(clean) <= limit:
        return clean
    return clean[: limit - 3] + "..."
