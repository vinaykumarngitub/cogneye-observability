# CognEye Observability

CognEye is a starter observability platform and framework for AI agents. It is built to capture agent turns, LLM calls, tool executions, retrievals, token and cost data, evaluation scores, and security risk signals without locking you into a proprietary telemetry shape.

The first version in this workspace is intentionally lightweight and dependency-free:

- A local ingestion API and dashboard using the Python standard library.
- A Python SDK with trace/span context managers and offline spooling.
- SQLite storage for development with WAL, indexes, and a storage abstraction you can replace with ClickHouse.
- Prompt and payload redaction before persistence.
- Agent security/risk heuristics aligned with OWASP LLM risks.
- OpenTelemetry GenAI and OpenInference attribute mapping helpers.
- OTLP/HTTP JSON trace import support for basic OpenTelemetry compatibility.

## Quick Start

Use Python 3.11 or newer. On Windows, set `COGNEYE_PYTHON` if `python` does not point to a working interpreter.

```powershell
$py = if ($env:COGNEYE_PYTHON) { $env:COGNEYE_PYTHON } else { "python" }
$env:PYTHONPATH = (Resolve-Path .\src).Path
& $py -m unittest discover -s tests
.\scripts\start_local.ps1 -Port 8080 -Python $py
```

Then open:

```text
http://127.0.0.1:8080/ui
```

In another terminal, send a demo trace:

```powershell
& $py examples\demo_agent.py
```

The development API key is `dev-key`. Set `COGNEYE_API_KEYS` in production.

## SDK Example

```python
from cogneye.sdk import CognEyeClient

client = CognEyeClient(endpoint="http://127.0.0.1:8080", api_key="dev-key")

with client.trace("support-agent", user_id="user-123", session_id="session-456") as trace:
    with trace.span("retrieve-policy", kind="retrieval", input={"query": "refund window"}) as span:
        span.set_output({"documents": [{"id": "policy-7", "score": 0.91}]})

    with trace.span(
        "call-model",
        kind="llm",
        attributes={"gen_ai.request.model": "example-model"},
        input={"messages": [{"role": "user", "content": "Can I return this?"}]},
    ) as span:
        span.set_usage(input_tokens=112, output_tokens=48, cost_usd=0.0019)
        span.set_output({"message": "Returns are available for 30 days."})

client.flush()
client.close()
```

## Architecture Direction

This repo is the runnable seed. For production scale, keep the same data model and split it into:

- Edge SDKs and OpenTelemetry instrumentations.
- Regional OpenTelemetry Collectors with memory limits, batching, retries, and persistent queues.
- A durable ingestion service that writes raw events first, then fans out to analytics storage.
- ClickHouse or another columnar OLAP store for traces, spans, logs, evals, and security signals.
- Object storage for large prompt, output, file, video, and replay payloads.
- Policy-based redaction, tenant isolation, RBAC, audit logs, and retention controls.

See [docs/research.md](docs/research.md), [docs/architecture.md](docs/architecture.md), and [docs/security.md](docs/security.md).

## Documentation

- [Capabilities](docs/capabilities.md)
- [Usage guide](docs/usage.md)
- [Publicity and launch guide](docs/publicity.md)
