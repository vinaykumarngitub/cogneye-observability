# CognEye Architecture

## MVP Runtime

```mermaid
flowchart LR
  A["Agent app / SDK"] --> B["CognEye ingestion API"]
  C["OTLP/HTTP JSON producer"] --> B
  B --> D["Redaction"]
  D --> E["Risk engine"]
  E --> F["SQLite dev store"]
  F --> G["Dashboard and query API"]
```

The MVP is one process so it can run locally and in small self-hosted deployments. It still keeps the boundaries explicit: ingestion, redaction, risk scoring, storage, analytics, and UI.

## Production Target

```mermaid
flowchart LR
  SDK["SDKs and auto-instrumentation"] --> EDGE["Regional OTel Collectors"]
  EDGE --> BUS["Durable queue or log"]
  BUS --> INGEST["Ingestion workers"]
  INGEST --> RAW["Object storage raw payloads"]
  INGEST --> OLAP["ClickHouse trace/eval/security tables"]
  INGEST --> TSDB["Prometheus/Mimir metrics"]
  OLAP --> API["Query API"]
  TSDB --> API
  RAW --> API
  API --> UI["Dashboard, evals, replay, alerts"]
```

## Data Model

Core entities:

- `trace`: agent turn, workflow run, batch job, or conversation step.
- `span`: LLM call, tool call, retrieval, memory operation, guardrail decision, sub-agent invocation, custom code.
- `event`: point-in-time signal inside a trace or span.
- `eval_score`: human, code, or model-judge score connected to traces and spans.
- `security_alert`: normalized risk finding connected to traces and spans.

Important dimensions:

- `project_id`, environment, service, deployment, region, tenant.
- `session_id`, `user_id`, conversation, agent name, prompt version.
- `model`, provider, tool name, retrieval index, cost, token counts.
- `risk rule`, severity, data classification, retention class.

## Storage Strategy

SQLite is suitable for local development and test environments. Production should move to:

- ClickHouse for spans, events, eval scores, and security alerts.
- Postgres for users, organizations, API keys, RBAC, prompts, datasets, and configuration.
- Redis/Valkey for API key and prompt caches.
- Kafka/Redpanda/NATS JetStream/S3 event files for durable ingestion.
- S3/MinIO/Azure Blob/GCS for raw payloads and large multimodal content.

## Reliability

Reliability controls to keep:

- SDK background batching and offline spooling.
- API request size limits.
- Idempotent writes using trace/span/event IDs.
- WAL mode in SQLite for the MVP.
- Collector memory limiter, batch processor, retry, and sending queues in production.
- Raw event durability before expensive downstream processing.
- Health, readiness, and ingestion lag metrics.

## Scalability

Scale axes:

- High cardinality: keep indexed dimensions intentional and move analytics to columnar storage.
- Large payloads: store references in spans and payload bodies in object storage.
- Bursty agents: buffer at SDK, collector, queue, and worker layers.
- Query isolation: separate ingestion writes from UI analytical reads.
- Multi-tenant growth: shard by project or organization when needed.

## Security

Security model:

- API-key auth in the MVP, OIDC/RBAC in production.
- Constant-time key comparison.
- Redaction at SDK and server.
- Sensitive keys and detected secrets are never stored in clear text by default.
- Security findings for prompt injection, excessive agency, leakage, and unbounded consumption.
- Audit logs for administration and data access in production.

