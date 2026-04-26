# Roadmap

## Phase 1: Local Framework

- Native Python SDK.
- Local API, dashboard, SQLite storage.
- Redaction and basic security/risk scoring.
- Basic OTLP/HTTP JSON trace ingestion.
- Demo agent and tests.

## Phase 2: Production Ingestion

- OpenTelemetry Collector deployment recipe.
- ClickHouse storage adapter.
- Durable queue adapter.
- Prometheus metrics endpoint.
- API-key management and scoped project keys.
- Background worker process.

## Phase 3: Agent Workflows

- Trace replay bundles.
- Dataset creation from traces.
- Code-based and LLM-as-judge eval jobs.
- Prompt registry and prompt version linking.
- Conversation timeline and user journey views.

## Phase 4: Security Operations

- Policy engine for tools and agents.
- Prompt injection classifier hooks.
- Sensitive data policy by project.
- Alert routing and SIEM export.
- Retention and legal deletion workflows.

## Phase 5: Ecosystem

- LangChain, LangGraph, CrewAI, OpenAI Agents SDK, LlamaIndex, and MCP adapters.
- TypeScript SDK.
- OTLP/protobuf receiver or Collector exporter.
- Helm charts and Terraform examples.

