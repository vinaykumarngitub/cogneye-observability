# Research Notes: Open Observability for AI Agents

Research date: 2026-04-26.

## What The Strongest Open Systems Have In Common

The open-source observability ecosystem has converged on OpenTelemetry as the instrumentation and wire-format foundation. OpenTelemetry provides APIs, SDKs, collectors, and exporters for traces, metrics, and logs, but it is explicitly not a storage or visualization backend. That means a new agent observability platform should speak OpenTelemetry and still own its AI-specific product workflows.

Key sources:

- OpenTelemetry docs: https://opentelemetry.io/docs/
- OpenTelemetry Collector docs: https://opentelemetry.io/docs/collector/
- OpenTelemetry GenAI semantic conventions: https://opentelemetry.io/docs/specs/semconv/gen-ai/
- OpenTelemetry GenAI agent spans: https://opentelemetry.io/docs/specs/semconv/gen-ai/gen-ai-agent-spans/
- OpenInference specification: https://arize-ai.github.io/openinference/spec/

## General Observability Platforms

### OpenTelemetry

OpenTelemetry is the neutral instrumentation layer. It standardizes how telemetry is generated, collected, processed, and exported. The Collector is the production choke point for batching, retries, memory limits, filtering, enrichment, and multi-backend export.

Design lesson for CognEye: build on OTel-compatible concepts, provide a native SDK for agent ergonomics, and support Collector-based deployments for scale.

### Prometheus

Prometheus remains the metrics standard with a dimensional model, PromQL, alerting, and independent server operation.

Source: https://prometheus.io/

Design lesson: expose system and ingestion metrics in a Prometheus-friendly shape, even if traces and AI payloads live elsewhere.

### Grafana LGTM and Pyroscope

Grafana's open stack separates concerns:

- Loki for logs with label indexing and object-store chunks.
- Tempo for traces with low operational cost and object storage.
- Mimir for horizontally scalable Prometheus-compatible metrics.
- Pyroscope for continuous profiling.

Sources:

- Tempo: https://grafana.com/docs/tempo/latest/
- Loki: https://grafana.com/docs/loki/latest/
- Mimir: https://grafana.com/docs/mimir/latest/
- Pyroscope: https://grafana.com/docs/pyroscope/latest/

Design lesson: separation by signal scales well. For an agent platform, traces are the primary workflow, but metrics, logs, evals, and profiles must correlate by trace, session, user, tenant, model, prompt version, and deployment.

### SigNoz

SigNoz is a full-stack OpenTelemetry-native APM using ClickHouse for analytics. It combines traces, logs, metrics, dashboards, exceptions, and alerts.

Sources:

- Docs: https://signoz.io/docs/
- Architecture: https://signoz.io/docs/architecture/
- GitHub: https://github.com/SigNoz/signoz

Design lesson: ClickHouse is a strong default for high-cardinality telemetry. Use an OTel Collector, a write-optimized ingestion path, and an OLAP store for query-heavy UI workflows.

### HyperDX / ClickStack

HyperDX focuses on fast production debugging across logs, traces, metrics, session replay, and errors on ClickHouse. It emphasizes schema flexibility, search, alerting, and OpenTelemetry support.

Sources:

- Website: https://www.hyperdx.io/
- GitHub: https://github.com/hyperdxio/hyperdx
- ClickStack: https://clickhouse.com/use-cases/observability

Design lesson: a useful observability product must make search and correlation feel simple. SQL should be available, but common investigations should not require users to write SQL.

### OpenObserve

OpenObserve is a Rust-based, OpenTelemetry-native observability platform for logs, metrics, traces, RUM, dashboards, alerts, and pipelines. It uses Parquet and object storage to reduce storage cost and supports stateless horizontal scaling.

Sources:

- GitHub: https://github.com/openobserve/openobserve
- Website: https://openobserve.ai/resources/observability-platforms/

Design lesson: object storage plus columnar formats is attractive for long retention and lower cost. CognEye should separate hot query storage from durable raw payload storage.

## AI And Agent Observability Platforms

### Langfuse

Langfuse is an open-source LLM engineering platform with observability, prompt management, evaluations, datasets, and experiments. Its self-hosted architecture uses web and worker containers, Postgres, ClickHouse, Redis/Valkey, and S3/blob storage. It highlights async ingestion, API-key caching, OLAP storage, blob storage for large payloads, and recoverability by writing incoming events to blob storage first.

Sources:

- Docs: https://langfuse.com/docs
- Observability overview: https://langfuse.com/docs/observability/overview
- Self-hosting architecture: https://langfuse.com/self-hosting
- GitHub: https://github.com/langfuse/langfuse

Design lesson: for production agent observability, async ingestion and raw-event durability matter as much as the UI.

### Arize Phoenix

Phoenix is an open-source AI observability and evaluation platform built on OpenTelemetry and powered by OpenInference instrumentation. It supports tracing, evaluation, prompt engineering, datasets, and experiments.

Sources:

- Docs: https://arize.com/docs/phoenix
- Website: https://phoenix.arize.com/

Design lesson: the trace-to-dataset-to-evaluation workflow is essential. Debugging a trace should become a regression test with minimal friction.

### OpenInference

OpenInference defines AI-specific semantic conventions on top of OpenTelemetry. It covers LLM calls, embeddings, retrieval, tools, token economics, structured inputs and outputs, privacy controls, and span-kind taxonomy.

Sources:

- Specification: https://arize-ai.github.io/openinference/spec/
- Semantic conventions: https://arize-ai.github.io/openinference/spec/semantic_conventions.html
- GitHub: https://github.com/Arize-ai/openinference

Design lesson: emit both OpenTelemetry GenAI and OpenInference-compatible attributes where possible. This protects portability while improving AI-specific analysis.

### OpenLLMetry / Traceloop

OpenLLMetry is a set of OpenTelemetry-based extensions and instrumentations for LLM providers, vector databases, frameworks, agents, and MCP. It supports exporting to existing observability stacks.

Sources:

- Docs: https://www.traceloop.com/docs/openllmetry/introduction
- GitHub: https://github.com/traceloop/openllmetry

Design lesson: users will not instrument everything manually. CognEye should support framework adapters and auto-instrumentation over time.

### Laminar

Laminar is an open-source observability platform purpose-built for AI agents. It emphasizes tracing, replay from a step, natural-language pattern detection across traces, SQL access, dashboards, evals, and self-hosting.

Sources:

- Docs: https://docs.laminar.sh/
- Website: https://laminar.sh/

Design lesson: agent debugging needs replay and state reconstruction, not just spans.

### LangWatch

LangWatch combines observability, simulations, evaluations, prompt optimization, and OpenTelemetry-native tracing for LLM apps and agents.

Sources:

- Docs: https://langwatch.ai/docs/
- GitHub: https://github.com/langwatch/langwatch

Design lesson: pre-production simulations and production traces should share one data model.

### Helicone

Helicone is an open-source LLM observability and gateway platform focused on request logging, cost/latency tracking, routing, fallbacks, prompts, datasets, and experiments.

Sources:

- Open-source docs: https://docs.helicone.ai/references/open-source
- GitHub: https://github.com/helicone/helicone

Design lesson: gateway-mode observability is powerful for model calls, but agent observability still needs internal spans for reasoning, tools, retrieval, memory, and policy decisions.

### AgentOps

AgentOps focuses on testing, debugging, deployment, cost tracking, benchmarking, and session replays for agents with quick SDK integration.

Sources:

- Docs: https://docs.agentops.ai/
- GitHub: https://github.com/agentops-ai/agentops

Design lesson: developer experience matters. The SDK must make good telemetry the easy path.

## Security And Privacy Requirements

The OWASP GenAI Security Project and OWASP Top 10 for LLM Applications identify risks such as prompt injection, sensitive information disclosure, supply chain issues, data/model poisoning, improper output handling, excessive agency, system prompt leakage, vector/embedding weaknesses, misinformation, and unbounded consumption.

Sources:

- OWASP project page: https://owasp.org/www-project-top-10-for-large-language-model-applications/
- 2025 resource page: https://genai.owasp.org/resource/owasp-top-10-for-llm-applications-2025/

Design lesson: agent observability is also a security control plane. The platform should detect and trend prompt injection attempts, tool misuse, secrets in payloads, retrieval quality issues, unsafe output handling, and runaway token/cost usage.

## CognEye Product Principles

1. Open by default: OTLP, OpenTelemetry GenAI, and OpenInference-compatible attributes.
2. Trace-first for agents: every agent turn is a trace, every model/tool/retrieval/memory operation is a span.
3. Async and durable ingestion: write raw events first, process later, and make retries explicit.
4. Privacy before storage: redaction should happen at the SDK, collector, and server layers.
5. Eval loop built in: any trace should be promotable to a dataset example.
6. Security-aware observability: first-class risk signals, not just logs.
7. Cost visibility: token, model, provider, prompt version, cache, and retry economics.
8. Multi-tenant from day one: project IDs, tenant keys, retention, RBAC, and audit logs.
9. Progressive storage: SQLite for local dev, ClickHouse/object storage for production.
10. Operable platform: health checks, metrics, backups, migrations, and clear runbooks.

