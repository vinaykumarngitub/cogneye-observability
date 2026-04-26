param(
  [string]$HostName = "127.0.0.1",
  [int]$Port = 8080,
  [string]$Db = ".cogneye\cogneye.db",
  [string]$Python = $env:COGNEYE_PYTHON
)

$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$Root = Split-Path -Parent $ScriptDir

function Resolve-Python {
  param([string]$Candidate)

  if ($Candidate) {
    $candidateCommand = Get-Command $Candidate -ErrorAction SilentlyContinue
    if ($candidateCommand) {
      return $candidateCommand.Source
    }
    if (Test-Path -LiteralPath $Candidate) {
      return (Resolve-Path -LiteralPath $Candidate).Path
    }
  }

  $defaultCommand = Get-Command python -ErrorAction SilentlyContinue
  if ($defaultCommand) {
    return $defaultCommand.Source
  }

  return $null
}

$PythonExe = Resolve-Python $Python
if (-not $PythonExe) {
  throw "Python 3.11 or newer is required. Set COGNEYE_PYTHON to a python executable path."
}

try {
  $Version = & $PythonExe -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"
} catch {
  throw "Unable to run Python at '$PythonExe'. Set COGNEYE_PYTHON to a working Python 3.11+ executable."
}

if ([version]$Version -lt [version]"3.11") {
  throw "Python 3.11 or newer is required. Found Python $Version at '$PythonExe'."
}

$env:PYTHONPATH = Join-Path $Root "src"
if (-not $env:COGNEYE_API_KEYS) {
  $env:COGNEYE_API_KEYS = "dev-key"
}
if (-not $env:COGNEYE_REQUIRE_AUTH) {
  $env:COGNEYE_REQUIRE_AUTH = "true"
}

Set-Location $Root
& $PythonExe -m cogneye.cli serve --host $HostName --port $Port --db $Db
