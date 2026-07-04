param(
    [int]$MaxWorkers = 8,
    [ValidateRange(1, 3)]
    [int]$StartStage = 1,
    [switch]$KeepExistingOriginal
)

$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $repoRoot

$originalFlowDir = Join-Path $repoRoot "flow\original"
$originalCarbonDir = Join-Path $repoRoot "carbon_emission_cal\output\original"
$originalKCenterDir = Join-Path $repoRoot "k_center\results\original"
$logDir = Join-Path $repoRoot "logs\original"
$completionMarker = Join-Path $logDir "completed.txt"

function Write-Stage {
    param([string]$Message)
    Write-Host "[$(Get-Date -Format s)] $Message"
}

function Assert-LastExitCode {
    param([string]$Stage)
    if ($LASTEXITCODE -ne 0) {
        throw "$Stage failed with exit code $LASTEXITCODE"
    }
}

function Copy-MatchingChildrenFresh {
    param(
        [string]$SourceRoot,
        [string]$DestinationRoot,
        [string[]]$DirectoryFilters,
        [string[]]$FileFilters = @()
    )
    if (Test-Path $DestinationRoot) {
        Remove-Item -LiteralPath $DestinationRoot -Recurse -Force
    }
    New-Item -ItemType Directory -Force -Path $DestinationRoot | Out-Null
    foreach ($filter in $DirectoryFilters) {
        foreach ($child in Get-ChildItem -Path $SourceRoot -Directory -Filter $filter -ErrorAction SilentlyContinue) {
            Copy-Item -LiteralPath $child.FullName -Destination (Join-Path $DestinationRoot $child.Name) -Recurse -Force
        }
    }
    foreach ($filter in $FileFilters) {
        foreach ($child in Get-ChildItem -Path $SourceRoot -File -Filter $filter -ErrorAction SilentlyContinue) {
            Copy-Item -LiteralPath $child.FullName -Destination (Join-Path $DestinationRoot $child.Name) -Force
        }
    }
}

New-Item -ItemType Directory -Force -Path $logDir | Out-Null
if (Test-Path $completionMarker) {
    Remove-Item -LiteralPath $completionMarker -Force
}

if (-not $KeepExistingOriginal -and $StartStage -le 1) {
    foreach ($path in @($originalFlowDir, $originalCarbonDir)) {
        if (Test-Path $path) {
            Write-Stage "Clean original output: $path"
            Remove-Item -LiteralPath $path -Recurse -Force
        }
    }
}

if ($StartStage -le 1) {
    $existingOriginalCenters = @(
        Get-ChildItem -Path $originalKCenterDir -File -Filter "*_kcenter_k10_binary_search.csv" -ErrorAction SilentlyContinue
    ).Count
    if ($existingOriginalCenters -ge 140) {
        Write-Stage "Stage 1/3: original K-center already exists ($existingOriginalCenters files), skip"
    } else {
        Write-Stage "Stage 1/3: solve original K-center into k_center\\results\\original"
        & python -u "k_center\main.py" `
            --mode original `
            --all-cities `
            --skip-existing `
            --skip-figures
        Assert-LastExitCode "original K-center"
    }

    if (-not (Test-Path (Join-Path $originalKCenterDir "1_kcenter_k10_binary_search.csv"))) {
        throw "Original K-center result was not created under: $originalKCenterDir"
    }
}

if ($StartStage -le 2) {
    Write-Stage "Stage 2/3: run original traffic assignment"
    foreach ($rootFlow in Get-ChildItem "flow" -Directory -Filter "flow*" -ErrorAction SilentlyContinue) {
        Remove-Item -LiteralPath $rootFlow.FullName -Recurse -Force
    }
    & "traffic_assignment\ncrun_parallel.ps1" `
        -Mode network `
        -OriginalFlowGroup original `
        -MaxWorkers $MaxWorkers
    Assert-LastExitCode "original traffic assignment"

    if (-not (Test-Path (Join-Path $originalFlowDir "flow10"))) {
        throw "Original TA flow output was not archived under: $originalFlowDir"
    }
}

if ($StartStage -le 3) {
    Write-Stage "Stage 3/3: calculate original carbon emissions"
    if (-not $KeepExistingOriginal -and (Test-Path $originalCarbonDir)) {
        Remove-Item -LiteralPath $originalCarbonDir -Recurse -Force
    }
    & python -u "carbon_emission_cal\pipeline.py" `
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
