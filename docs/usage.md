# CognEye Usage Guide

## Requirements

- Python 3.11 or newer.
- PowerShell for the provided Windows launcher, or any shell capable of running `python -m cogneye.cli`.
- No Python package installation is required for the MVP.

## Run Locally

```powershell
$py = if ($env:COGNEYE_PYTHON) { $env:COGNEYE_PYTHON } else { "python" }
$env:PYTHONPATH = (Resolve-Path .\src).Path
& $py -m unittest discover -s tests
.\scripts\start_local.ps1 -Port 8080 -Python $py
```

Open:

```text
http://127.0.0.1:8080/ui
```

The default local API key is:

```text
dev-key
```

For real deployments, set a stronger key:

```powershell
$env:COGNEYE_API_KEYS = "replace-with-a-long-random-secret"
```

## Send A Demo Trace

```powershell
$env:COGNEYE_ENDPOINT = "http://127.0.0.1:8080"
$env:COGNEYE_API_KEY = "dev-key"
& $py examples\demo_agent.py
```

## Instrument An Agent

```python
from cogneye.sdk import CognEyeClient

client = CognEyeClient(
    endpoint="http://127.0.0.1:8080",
    api_key="dev-key",
    project_id="support-prod",
)

with client.trace("refund-agent", session_id="session-123", user_id="user-456") as trace:
    with trace.span("retrieve-policy", kind="retrieval", input={"query": "refund window"}) as span:
        span.set_output({"documents": [{"id": "policy-7", "score": 0.91}]})

    with trace.span("model-response", kind="llm", input={"question": "Can I return this?"}) as span:
        span.set_usage(input_tokens=120, output_tokens=52, cost_usd=0.002)
        span.set_output({"answer": "The product is inside the return window."})

    with trace.span(
        "send-email",
        kind="tool",
        input={"template": "return_instructions"},
        attributes={"tool.name": "send_email", "tool.risk": "high", "approval.granted": True},
    ) as span:
        span.set_output({"status": "queued"})

    trace.score("answer_quality", value=0.94, label="pass")

client.flush()
client.close()
```

## Native Ingestion API

Endpoint:

```text
POST /v1/traces
Authorization: Bearer <api-key>
Content-Type: application/json
```

Example:

```powershell
$headers = @{ Authorization = "Bearer dev-key"; "Content-Type" = "application/json" }
$body = @{
  project_id = "demo"
  trace = @{ trace_id = "trace-demo-1"; name = "agent-turn"; status = "ok" }
  spans = @(
    @{
      span_id = "span-demo-1"
      trace_id = "trace-demo-1"
      name = "call-model"
      kind = "llm"
      input = @{ message = "Hello" }
      output = @{ message = "Hi" }
      usage = @{ input_tokens = 4; output_tokens = 2 }
      cost_usd = 0.0001
    }
  )
} | ConvertTo-Json -Depth 10

Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8080/v1/traces -Headers $headers -Body $body
```

## Query API

```text
GET /health
GET /v1/metrics/summary
GET /v1/traces?limit=50
GET /v1/traces/<trace_id>
GET /v1/security/alerts?limit=100
POST /v1/eval-scores
```

Authenticated endpoints require:

```text
Authorization: Bearer <api-key>
```

## Configuration

| Variable | Default | Purpose |
| --- | --- | --- |
| `COGNEYE_HOST` | `127.0.0.1` | Server bind host |
| `COGNEYE_PORT` | `8080` | Server port |
| `COGNEYE_DB` | `.cogneye/cogneye.db` | SQLite database path |
| `COGNEYE_API_KEYS` | `dev-key` | Comma-separated API keys |
| `COGNEYE_REQUIRE_AUTH` | `true` | Require API authentication |
| `COGNEYE_MAX_BODY_BYTES` | `5242880` | Maximum JSON request size |
| `COGNEYE_PYTHON` | unset | Optional Python executable for the launcher |

## Docker

```powershell
$env:COGNEYE_API_KEYS = "replace-with-a-long-random-secret"
docker compose up --build
```

Open:

```text
http://127.0.0.1:8080/ui
```

## Troubleshooting

- If `python` opens the Microsoft Store or fails to run, install Python 3.11+ and set `COGNEYE_PYTHON`.
- If port `8080` is busy, use `.\scripts\start_local.ps1 -Port 8081`.
- If the dashboard shows unauthorized errors, enter the same key configured in `COGNEYE_API_KEYS`.
- If traces do not appear, check `client.flush()` and confirm the endpoint URL.
- If you run without the server, the SDK writes failed sends to `.cogneye_spool/traces.jsonl`.

