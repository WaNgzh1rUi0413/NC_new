param(
    [string[]]$Panels = @(),
    [string]$Rscript = (Get-Command Rscript -ErrorAction Stop).Source
)

$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot
$python = Join-Path $repoRoot "venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $python)) {
    throw "Missing project Python: $python"
}
$runArgs = @((Join-Path $PSScriptRoot "run_all.py"), "--rscript", $Rscript)
if ($Panels.Count -gt 0) {
    $runArgs += "--panels"
    $runArgs += $Panels
}
& $python @runArgs
exit $LASTEXITCODE
