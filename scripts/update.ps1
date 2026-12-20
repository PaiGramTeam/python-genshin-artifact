$ErrorActionPreference = "Stop"
Push-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
try {
    uv run --no-sync maturin develop
    if ($LASTEXITCODE -ne 0) { throw "Failed to build the Mona extension" }
    uv run --no-sync python -I tools/generate_mappings.py @args
    if ($LASTEXITCODE -ne 0) { throw "Failed to refresh Enka mappings" }
} finally {
    Pop-Location
}
