# Security Policy

CognEye handles sensitive agent telemetry, including prompts, tool arguments, outputs, and user metadata. Treat security issues carefully.

## Supported Versions

The project is currently pre-1.0. Security fixes should target the latest main branch until versioned releases are introduced.

## Reporting A Vulnerability

If you discover a vulnerability, do not open a public issue with exploit details. Use a private reporting channel in the public repository once one is configured.

Useful report details:

- Affected version or commit.
- Steps to reproduce.
- Impact and affected data.
- Suggested mitigation, if known.

## Security Expectations

- Do not store production secrets in examples.
- Set strong `COGNEYE_API_KEYS` values for deployed instances.
- Keep the local default API key for development only.
- Use TLS, network isolation, and stronger identity controls in production.

