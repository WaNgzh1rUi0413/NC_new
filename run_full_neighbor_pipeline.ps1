param(
    [int]$MaxWorkers = 8,
    [ValidateRange(1, 5)]
    [int]$StartStage = 1
)

$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$logDir = Join-Path $repoRoot "traffic_assignment\logs\full_neighbor_pipeline"
$completionMarker = Join-Path $logDir "completed.txt"

New-Item -ItemType Directory -Force -Path $logDir | Out-Null
if (Test-Path $completionMarker) {
    Remove-Item -LiteralPath $completionMarker -Force
}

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

if ($StartStage -le 1) {
    Write-Stage "Stage 1/5: generate all revised networks for 10 neighbor-seed groups"
    & python -u (Join-Path $repoRoot "auto_revise\revise_network.py") --strategy congested_edges --all-cities --skip-plots
    Assert-LastExitCode "auto_revise"
}

if ($StartStage -le 2) {
    Write-Stage "Stage 2/5: copy sensitive-city revised networks"
    & python -u (Join-Path $repoRoot "auto_revise\move_sensitive_revised_network.py")
    Assert-LastExitCode "sensitive-city sync"
}

Write-Stage "Verify revised_network group counts"
$experimentDirs = @(Get-ChildItem -Path (Join-Path $repoRoot "revised_network") -Directory -Filter "neighbor_seed_*" | Sort-Object Name)
if ($experimentDirs.Count -ne 10) {
    throw "Expected 10 revised_network neighbor-seed groups, found $($experimentDirs.Count)"
}
foreach ($experimentDir in $experimentDirs) {
    $nodeCount = @(Get-ChildItem -Path $experimentDir.FullName -File -Filter "*_node.csv").Count
    $linkCount = @(Get-ChildItem -Path $experimentDir.FullName -File -Filter "*_link.csv").Count
    Write-Stage "$($experimentDir.Name): $nodeCount node files, $linkCount link files"
    if ($nodeCount -ne 416 -or $linkCount -ne 416) {
        throw "Expected 416 node and 416 link files in $($experimentDir.Name)"
    }
}

if ($StartStage -le 3) {
    Write-Stage "Stage 3/5: reuse K-center results for static-node scenarios"
    & python -u (Join-Path $repoRoot "k_center\prepare_revised_static_centers.py")
    Assert-LastExitCode "static-node K-center reuse"

    Write-Stage "Stage 3/5: solve modified_degree K-center networks for the first seed group"
    & python -u (Join-Path $repoRoot "k_center\main.py") --mode revised --all-cities --scenario modified_degree --experiment-group neighbor_seed_01 --skip-figures --skip-evaluation --skip-existing
    Assert-LastExitCode "first-seed modified_degree K-center"

    Write-Stage "Stage 3/5: reuse equivalent modified_degree results for modified_density"
    & python -u (Join-Path $repoRoot "k_center\prepare_revised_static_centers.py")
    Assert-LastExitCode "equivalent modified_density K-center reuse"

    Write-Stage "Stage 3/5: solve modified_density K-center networks for the first seed group"
    & python -u (Join-Path $repoRoot "k_center\main.py") --mode revised --all-cities --scenario modified_density --experiment-group neighbor_seed_01 --skip-figures --skip-evaluation --skip-existing
    Assert-LastExitCode "first-seed modified_density K-center"

    Write-Stage "Stage 3/5: propagate equivalent K-center results across seed groups"
    & python -u (Join-Path $repoRoot "k_center\prepare_revised_static_centers.py")
    Assert-LastExitCode "cross-group K-center reuse"

    Write-Stage "Stage 3/5: solve any non-equivalent modified_degree K-center networks"
    & python -u (Join-Path $repoRoot "k_center\main.py") --mode revised --all-cities --scenario modified_degree --skip-figures --skip-evaluation --skip-existing
    Assert-LastExitCode "remaining modified_degree K-center"

    Write-Stage "Stage 3/5: solve any non-equivalent modified_density K-center networks"
    & python -u (Join-Path $repoRoot "k_center\main.py") --mode revised --all-cities --scenario modified_density --skip-figures --skip-evaluation --skip-existing
    Assert-LastExitCode "remaining modified_density K-center"
}

if ($StartStage -le 4) {
    Write-Stage "Stage 4/5: run revised traffic assignment with $MaxWorkers workers"
    & (Join-Path $repoRoot "traffic_assignment\ncrun_parallel.ps1") -Mode revised -MaxWorkers $MaxWorkers
    Assert-LastExitCode "traffic assignment"
}

if ($StartStage -le 5) {
    Write-Stage "Stage 5/5: calculate carbon emissions for every neighbor-seed group"
    $flowRoot = Join-Path $repoRoot "flow"
    $carbonRoot = Join-Path $repoRoot "carbon_emission_cal\output"
    foreach ($experimentDir in Get-ChildItem -Path $flowRoot -Directory -Filter "neighbor_seed_*" | Sort-Object Name) {
        $outputDir = Join-Path $carbonRoot $experimentDir.Name
        Write-Stage "Carbon emission calculation: $($experimentDir.Name)"
        & python -u (Join-Path $repoRoot "carbon_emission_cal\pipeline.py") --flow-root $experimentDir.FullName --output-root $outputDir
        Assert-LastExitCode "carbon emission calculation for $($experimentDir.Name)"
    }
}

Write-Stage "Full neighbor-seed pipeline completed"
Set-Content -Path $completionMarker -Value (Get-Date -Format s) -Encoding ascii
