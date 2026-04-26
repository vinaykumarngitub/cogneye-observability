# Contributing

Thanks for considering a contribution to CognEye.

## Good First Contributions

- Improve examples for agent frameworks.
- Add dashboard filters.
- Add new risk rules.
- Add OpenTelemetry/OpenInference mapping tests.
- Improve documentation and troubleshooting notes.

## Development

```powershell
$py = if ($env:COGNEYE_PYTHON) { $env:COGNEYE_PYTHON } else { "python" }
$env:PYTHONPATH = (Resolve-Path .\src).Path
& $py -m unittest discover -s tests
```

## Pull Request Expectations

- Keep changes focused.
- Add or update tests for behavior changes.
- Update documentation for user-facing changes.
- Avoid committing local databases, spool files, caches, or generated logs.

