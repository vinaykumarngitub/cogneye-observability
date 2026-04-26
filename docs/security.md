# Security Model

## Threats CognEye Should Observe

- Prompt injection and jailbreak attempts.
- Sensitive information disclosure in prompts, tool arguments, model outputs, and retrieved documents.
- Excessive agency: powerful tool calls without approval, scope, or policy.
- System prompt leakage attempts.
- Vector and embedding weaknesses: low-quality retrieval, untrusted sources, poisoned context.
- Improper output handling: generated code, commands, URLs, or HTML passed downstream.
- Unbounded consumption: runaway loops, token spikes, retry storms, and cost anomalies.

## MVP Controls

- Bearer API-key authentication.
- Constant-time API-key comparison.
- Request body limits.
- Recursive redaction for secrets, bearer tokens, passwords, API keys, emails, SSNs, credit cards, and phone numbers.
- Risk scoring during ingestion.
- Local-only default host.
- SQLite parameterized statements.
- No external telemetry from CognEye itself.

## Production Controls To Add

- OIDC/SAML SSO and fine-grained RBAC.
- Per-tenant KMS keys and encryption at rest.
- mTLS between collectors, ingest workers, and storage.
- Signed SDK configuration and prompt manifests.
- Audit logs for reads, exports, deletes, key creation, and policy changes.
- Retention policies by project, environment, data class, and user region.
- Data subject deletion workflows.
- Field-level access policies for prompt and completion content.
- SIEM export for high-severity alerts.
- Supply-chain hardening: pinned dependencies, SBOM, container scanning, provenance signatures.

