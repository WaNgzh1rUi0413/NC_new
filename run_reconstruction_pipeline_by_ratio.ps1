param(
    [double]$ChangeRatio = 20,
    [int]$MaxWorkers = 8,
    [ValidateRange(1, 10)]
    [int]$RankingOd = 10,
    [ValidateRange(1, 8)]
    [int]$StartStage = 1,
    [switch]$KeepExistingRatioDir,
    [switch]$RunVisualizers
)

$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $repoRoot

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

function Get-RatioPercent {
    param([double]$Value)
    if ($Value -le 1) { return $Value * 100.0 }
    return $Value
}

function Get-RatioLabel {
    param([double]$Percent)
    $text = "{0:g}" -f $Percent
    $text = $text.Replace(".", "_")
    return "${text}pct"
}

function Copy-DirectoryFresh {
    param(
        [string]$Source,
        [string]$Destination
    )
    if (-not (Test-Path $Source)) {
        Write-Warning "Missing source directory, skip copy: $Source"
        return
    }
    if (Test-Path $Destination) {
        Remove-Item -LiteralPath $Destination -Recurse -Force
    }
    New-Item -ItemType Directory -Force -Path (Split-Path -Parent $Destination) | Out-Null
    Copy-Item -LiteralPath $Source -Destination $Destination -Recurse -Force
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

$ratioPercent = Get-RatioPercent $ChangeRatio
$ratioLabel = Get-RatioLabel $ratioPercent
$revisionLabel = "revise_$ratioLabel"
$autoOutputDir = Join-Path $repoRoot "auto_revise\output\$revisionLabel"
$revisedOutputDir = Join-Path $repoRoot "revised_network\$revisionLabel"
$flowOutputDir = Join-Path $repoRoot "flow\$revisionLabel"
$originalFlowDir = Join-Path $repoRoot "flow\original"
$kcenterOutputDir = Join-Path $repoRoot "k_center\results\$revisionLabel"
$carbonOutputDir = Join-Path $repoRoot "carbon_emission_cal\output\$revisionLabel"
$originalCarbonOutputDir = Join-Path $repoRoot "carbon_emission_cal\output\original"
$summaryDir = Join-Path $repoRoot "output\$revisionLabel"
$summaryOutput = Join-Path $summaryDir "carbon_reduction_analysis_neighbor_summary_$ratioLabel.xlsx"
$logDir = Join-Path $repoRoot "logs\$revisionLabel"
$completionMarker = Join-Path $logDir "completed.txt"
$scenarios = @("modified_density", "modified_degree", "modified_capacity", "modified_speed_limit")

New-Item -ItemType Directory -Force -Path $logDir | Out-Null
if ((Test-Path $autoOutputDir) -and (-not $KeepExistingRatioDir) -and $StartStage -le 1) {
    Write-Stage "Clean existing auto_revise ratio directory: $autoOutputDir"
    Remove-Item -LiteralPath $autoOutputDir -Recurse -Force
    New-Item -ItemType Directory -Force -Path $logDir | Out-Null
}
if (Test-Path $completionMarker) {
    Remove-Item -LiteralPath $completionMarker -Force
}

$sensitiveIds = python -c "from auto_revise.move_sensitive_revised_network import load_sensitive_city_ids; print(','.join(map(str, sorted(load_sensitive_city_ids()))))"
Assert-LastExitCode "load sensitive city ids"
if (-not $sensitiveIds) {
    throw "No sensitive city ids found."
}

Write-Stage "Revision label: $revisionLabel"
Write-Stage "Change ratio: $ratioPercent%"
Write-Stage "Auto-revise V/C ranking OD: $RankingOd"
Write-Stage "Sensitive city ids: $sensitiveIds"

if ($StartStage -le 1) {
    Write-Stage "Stage 1/8: clean previous working outputs for four reconstruction scenarios"
    foreach ($group in Get-ChildItem "auto_revise\output" -Directory -Filter "neighbor_seed_*" -ErrorAction SilentlyContinue) {
        foreach ($scenario in $scenarios) {
            $p = Join-Path $group.FullName $scenario
            if (Test-Path $p) { Remove-Item -LiteralPath $p -Recurse -Force }
        }
    }
    foreach ($group in Get-ChildItem "revised_network" -Directory -Filter "neighbor_seed_*" -ErrorAction SilentlyContinue) {
        foreach ($scenario in $scenarios) {
            Get-ChildItem $group.FullName -File -Filter "*-${scenario}_*.csv" -ErrorAction SilentlyContinue |
                Remove-Item -Force
            $taDir = Join-Path $group.FullName "traffic_assignment_input"
            if (Test-Path $taDir) {
                Get-ChildItem $taDir -File -Filter "*-${scenario}new_*.csv" -ErrorAction SilentlyContinue |
                    Remove-Item -Force
            }
        }
    }
    foreach ($group in Get-ChildItem "k_center\results" -Directory -Filter "neighbor_seed_*" -ErrorAction SilentlyContinue) {
        foreach ($scenario in $scenarios) {
            Get-ChildItem $group.FullName -File -Filter "*-${scenario}_kcenter_k10_binary_search_revised.csv" -ErrorAction SilentlyContinue |
                Remove-Item -Force
        }
    }
    foreach ($group in Get-ChildItem "flow" -Directory -Filter "neighbor_seed_*" -ErrorAction SilentlyContinue) {
        foreach ($scenario in $scenarios) {
            Get-ChildItem $group.FullName -Directory -Filter "flow*_${scenario}" -ErrorAction SilentlyContinue |
                Remove-Item -Recurse -Force
        }
    }

    Write-Stage "Stage 1/8: generate revised networks into $autoOutputDir"
    & python -u "auto_revise\revise_network.py" `
        --strategy proportional `
        --city-ids $sensitiveIds `
        --skip-plots `
        --scenarios ($scenarios -join ",") `
        --allow-partial-degree `
        --change-ratio $ratioPercent `
        --output-dir $autoOutputDir `
        --ranking-od $RankingOd
    Assert-LastExitCode "auto_revise"
}

if ($StartStage -le 2) {
    Write-Stage "Stage 2/8: copy sensitive revised networks to working revised_network"
    & python -u "auto_revise\move_sensitive_revised_network.py" `
        --source-root $autoOutputDir `
        --dest-root "revised_network"
    Assert-LastExitCode "sensitive-city sync"
}

if ($StartStage -le 3) {
    Write-Stage "Stage 3/8: recompute K-center for refreshed networks"
    foreach ($scenario in $scenarios) {
        & python -u "k_center\main.py" `
            --mode revised `
            --city-ids $sensitiveIds `
            --scenario $scenario `
            --skip-existing `
            --skip-figures `
            --skip-evaluation
        Assert-LastExitCode "K-center $scenario"
    }
}

if ($StartStage -le 4) {
    Write-Stage "Stage 4/8: run traffic assignment"
    & "traffic_assignment\ncrun_parallel.ps1" `
        -Mode revised `
        -Scenarios $scenarios `
        -MaxWorkers $MaxWorkers
    Assert-LastExitCode "traffic assignment"
}

if ($StartStage -le 5) {
    Write-Stage "Stage 5/8: archive working outputs into ratio-specific module folders"
    Copy-MatchingChildrenFresh -SourceRoot "revised_network" -DestinationRoot $revisedOutputDir -DirectoryFilters @("neighbor_seed_*")
    Copy-MatchingChildrenFresh -SourceRoot "flow" -DestinationRoot $flowOutputDir -DirectoryFilters @("neighbor_seed_*")
    Copy-MatchingChildrenFresh -SourceRoot "k_center\results" -DestinationRoot $kcenterOutputDir -DirectoryFilters @("neighbor_seed_*") -FileFilters @("*.csv")
}

if ($StartStage -le 6) {
    Write-Stage "Stage 6/8: prepare carbon-emission output directory"
    if ((Test-Path $carbonOutputDir) -and (-not $KeepExistingRatioDir)) {
        Remove-Item -LiteralPath $carbonOutputDir -Recurse -Force
    }
    New-Item -ItemType Directory -Force -Path $carbonOutputDir | Out-Null
    $baselineRoot = $originalCarbonOutputDir
    $baselineAnalysis = Join-Path $baselineRoot "analysis_original.xlsx"
    if (-not (Test-Path $baselineAnalysis)) {
        Write-Stage "Baseline analysis_original.xlsx is missing; rebuild original TA/emission baseline"
        if (-not (Test-Path (Join-Path $repoRoot "k_center\results\original\1_kcenter_k10_binary_search.csv"))) {
            Write-Stage "Original K-center results are missing; rebuild into k_center\\results\\original"
            & python -u "k_center\main.py" `
                --mode original `
                --all-cities `
                --skip-existing `
                --skip-figures
            Assert-LastExitCode "original K-center baseline"
        }
        if (-not (Test-Path (Join-Path $originalFlowDir "flow10"))) {
            & "traffic_assignment\ncrun_parallel.ps1" `
                -Mode network `
                -OriginalFlowGroup original `
                -MaxWorkers $MaxWorkers
            Assert-LastExitCode "original traffic assignment baseline"
            foreach ($rootFlow in Get-ChildItem "flow" -Directory -Filter "flow*" -ErrorAction SilentlyContinue) {
                Remove-Item -LiteralPath $rootFlow.FullName -Recurse -Force
            }
        }
        & python -u "carbon_emission_cal\pipeline.py" `
            --flow-root $originalFlowDir `
            --output-root $baselineRoot `
            --suffix original
        Assert-LastExitCode "original carbon emission baseline"
        if (-not (Test-Path $baselineAnalysis)) {
            throw "Failed to rebuild baseline analysis_original.xlsx: $baselineAnalysis"
        }
    }
    Copy-Item -LiteralPath $baselineAnalysis -Destination (Join-Path $carbonOutputDir "analysis_original.xlsx") -Force
    foreach ($od in 1..10) {
        $baselineFlow = Join-Path $baselineRoot "flow$od"
        if (Test-Path $baselineFlow) {
            Copy-DirectoryFresh -Source $baselineFlow -Destination (Join-Path $carbonOutputDir "flow$od")
        }
    }

    Write-Stage "Stage 6/8: calculate carbon emissions into ratio-specific folder"
    foreach ($scenario in $scenarios) {
        & python -u "carbon_emission_cal\pipeline.py" `
            --flow-root $flowOutputDir `
            --output-root $carbonOutputDir `
            --suffix $scenario
        Assert-LastExitCode "carbon emission $scenario"
    }
}

if ($StartStage -le 7) {
    Write-Stage "Stage 7/8: aggregate neighbor effects"
    & python -u "carbon_emission_cal\aggregate_neighbor_effects.py" `
        --input-dir $carbonOutputDir `
        --output $summaryOutput
    Assert-LastExitCode "aggregate neighbor effects"
}

if ($StartStage -le 8 -and $RunVisualizers) {
    Write-Stage "Stage 8/8: run ratio-aware visualizers"
    $env:RECONSTRUCTION_RATIO = "$ratioPercent"
    $env:RECONSTRUCTION_INPUT_DIR = $carbonOutputDir
    if (Get-Command Rscript -ErrorAction SilentlyContinue) {
        & Rscript "visualizers\violin_reduction_1x10.R"
        Assert-LastExitCode "violin visualizer"
    } else {
        Write-Warning "Rscript not found; skipped violin_reduction_1x10.R"
    }
    & python -u "visualizers\reconstruction_flow_comparison.py" --revision-label $revisionLabel --output-group $revisionLabel
    Assert-LastExitCode "flow comparison visualizer"
    & python -u "visualizers\reconstruction_emissions_montage.py" --revision-label $revisionLabel --output-group $revisionLabel
    Assert-LastExitCode "emissions montage visualizer"
}

Write-Stage "Pipeline completed: $revisionLabel"
Set-Content -Path $completionMarker -Value (Get-Date -Format s) -Encoding ascii
