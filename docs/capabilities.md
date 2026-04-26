# CognEye Capabilities

CognEye is an open-source starter platform for observing AI agents. It focuses on the data that makes agent systems hard to debug: model calls, tool use, retrieval context, memory operations, cost, latency, errors, evaluations, and security signals.

## Core Capabilities

### Agent Tracing

- Capture one agent turn, workflow run, or conversation step as a trace.
- Capture model calls, tool calls, retrieval, memory, guardrails, and custom code as spans.
- Preserve parent-child relationships between spans.
- Track status, latency, errors, inputs, outputs, metadata, tags, session IDs, and user IDs.

### Python SDK

- Context managers for traces and spans.
- Background batching for ingestion.
- Offline JSONL spooling when the server is unreachable.
- Recursive redaction before data leaves the application.
- OpenTelemetry GenAI and OpenInference-friendly span attributes.

### Ingestion API

- Native JSON batch ingestion at `POST /v1/traces`.
- Basic OTLP/HTTP JSON trace ingestion through the same endpoint.
- API-key authentication.
- Request size limits.
- Server-side redaction and risk scoring before persistence.

### Local Dashboard

- Trace, span, latency, token, cost, and error summary.
- Recent trace table.
- Recent security alert table.
- Browser-based API-key entry for local testing.

### Storage

- SQLite development store with WAL mode.
- Indexed trace, span, event, eval score, and security alert tables.
- Storage boundary designed to be replaced with ClickHouse for production scale.

### Security And Privacy Signals

- Recursive redaction for API keys, bearer tokens, passwords, secrets, emails, SSNs, phone numbers, and credit-card-like values.
- Prompt injection and jailbreak phrase detection.
- System prompt leakage probe detection.
- Excessive agency detection for high-impact tools without approval metadata.
- Token, cost, latency, and span error alerts.

### Evaluation Data

- Attach human, code-based, or model-judge scores to traces and spans.
- Store score name, numeric value, label, comment, and metadata.
- Designed for future trace-to-dataset and regression-eval workflows.

### Open Standards Alignment

- OpenTelemetry-style trace/span concepts.
- OpenTelemetry GenAI semantic convention attribute helpers.
- OpenInference-friendly span-kind and token/cost attributes.
- OpenTelemetry Collector deployment sketch in `configs/collector.yaml`.

## Current Limitations

- The MVP uses SQLite and is meant for local development or small self-hosted deployments.
- OTLP support covers a practical JSON subset, not OTLP/protobuf.
- The dashboard is intentionally lightweight.
- Authentication is API-key based; production deployments should add scoped keys, OIDC, RBAC, audit logs, and key rotation.
- Risk scoring is heuristic. Production environments should add policy rules, classifiers, allowlists, and human review workflows.

## Production Upgrade Path

- Replace SQLite with ClickHouse for spans, events, evals, and alerts.
- Add Postgres for users, projects, prompts, datasets, API keys, and RBAC.
- Add object storage for large prompts, completions, files, media, and replay bundles.
- Put OpenTelemetry Collectors in front of ingestion.
- Add a durable queue between collectors and ingest workers.
- Add Prometheus metrics for API latency, ingestion lag, dropped spans, queue depth, and storage errors.
- Add tenant-aware retention, encryption, audit logs, and SIEM export.

