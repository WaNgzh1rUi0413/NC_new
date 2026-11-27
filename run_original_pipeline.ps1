param(
    [int]$MaxWorkers = 8,
    [string]$CityIds = "",
    [ValidateRange(1, 3)]
    [int]$StartStage = 1
)

$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $repoRoot

$pythonExe = Join-Path $repoRoot "venv\Scripts\python.exe"
if (-not (Test-Path $pythonExe)) {
    $pythonExe = "python"
}
$originalFlowDir = Join-Path $repoRoot "flow\original"
$originalCarbonDir = Join-Path $repoRoot "carbon_emission_cal\output\original"
$originalKCenterDir = Join-Path $repoRoot "k_center\results\original"
$logDir = Join-Path $repoRoot "logs\original"
$completionMarker = Join-Path $logDir "completed.txt"
$cityScope = if ($CityIds) { $CityIds } else { "all" }

function Write-Stage {
    param([string]$Message)
    Write-Host "[$(Get-Date -Format s)] $Message"
}

function Assert-LastExitCode {
    param([string]$Stage)
    if ($null -ne $LASTEXITCODE -and $LASTEXITCODE -ne 0) {
        throw "$Stage failed with exit code $LASTEXITCODE"
    }
}

function Remove-PathFresh {
    param([string]$Path)
    if (Test-Path $Path) {
        Remove-Item -LiteralPath $Path -Recurse -Force
    }
}

New-Item -ItemType Directory -Force -Path $logDir | Out-Null
if (Test-Path $completionMarker) {
    Remove-Item -LiteralPath $completionMarker -Force
}

Write-Stage "Original pipeline city scope: $cityScope"

if ($StartStage -le 1) {
    Write-Stage "Stage 1/3: overwrite original K-center into k_center\results\original"
    New-Item -ItemType Directory -Force -Path $originalKCenterDir | Out-Null
    $kcenterArgs = @(
        "-u", "k_center\main.py",
        "--mode", "original",
        "--skip-figures"
    )
    if ($CityIds) {
        $kcenterArgs += @("--city-ids", $CityIds)
    } else {
        $kcenterArgs += "--all-cities"
    }
    & $pythonExe @kcenterArgs
    Assert-LastExitCode "original K-center"
}

if ($StartStage -le 2) {
    Write-Stage "Stage 2/3: overwrite original traffic assignment into flow\original"
    Remove-PathFresh $originalFlowDir
    foreach ($rootFlow in Get-ChildItem "flow" -Directory -Filter "flow*" -ErrorAction SilentlyContinue) {
        Remove-Item -LiteralPath $rootFlow.FullName -Recurse -Force
    }
    $taArgs = @{
        Mode = "network"
        OriginalFlowGroup = "original"
        MaxWorkers = $MaxWorkers
    }
    if ($CityIds) {
        $taArgs.CityIds = $CityIds
    }
    & "traffic_assignment\ncrun_parallel.ps1" @taArgs
    Assert-LastExitCode "original traffic assignment"

    if (-not (Test-Path (Join-Path $originalFlowDir "flow10"))) {
        throw "Original TA flow output was not created under: $originalFlowDir"
    }
}

if ($StartStage -le 3) {
    Write-Stage "Stage 3/3: overwrite original carbon emissions"
    Remove-PathFresh $originalCarbonDir
    & $pythonExe -u "carbon_emission_cal\pipeline.py" `
        --flow-root $originalFlowDir `
        --output-root $originalCarbonDir `
        --suffix original
    Assert-LastExitCode "original carbon emission"

    if (-not (Test-Path (Join-Path $originalCarbonDir "analysis_original.xlsx"))) {
        throw "Original carbon analysis was not created under: $originalCarbonDir"
    }
}

Write-Stage "Original pipeline completed"
Set-Content -Path $completionMarker -Value (Get-Date -Format s) -Encoding ascii
