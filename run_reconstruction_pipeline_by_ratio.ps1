param(
    [double]$ChangeRatio = 20,
    [int]$MaxWorkers = 8,
    [string]$CityIds = "",
    [ValidateRange(1, 10)]
    [int]$RankingOd = 10,
    [ValidateRange(1, 8)]
    [int]$StartStage = 1,
    [switch]$RunVisualizers
)

$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $repoRoot

$pythonExe = Join-Path $repoRoot "venv\Scripts\python.exe"
if (-not (Test-Path $pythonExe)) {
    $pythonExe = "python"
}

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

function Remove-PathFresh {
    param([string]$Path)
    if (Test-Path $Path) {
        Remove-Item -LiteralPath $Path -Recurse -Force
    }
}

function Copy-DirectoryFresh {
    param(
        [string]$Source,
        [string]$Destination
    )
    if (-not (Test-Path $Source)) {
        throw "Missing source directory: $Source"
    }
    Remove-PathFresh $Destination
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
    Remove-PathFresh $DestinationRoot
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

function Copy-StaticScenarioArtifacts {
    param(
        [string]$Root,
        [string[]]$Scenarios,
        [string]$ReferenceGroup = "neighbor_seed_01",
        [string[]]$DirectoryFilters = @(),
        [string[]]$FileFilters = @(),
        [object[]]$NestedFileFilters = @()
    )

    if (-not (Test-Path $Root)) {
        throw "Missing artifact root: $Root"
    }
    $referenceDir = Join-Path $Root $ReferenceGroup
    if (-not (Test-Path $referenceDir)) {
        throw "Missing static reference group: $referenceDir"
    }

    $targetGroups = @(Get-ChildItem -Path $Root -Directory -Filter "neighbor_seed_*" -ErrorAction SilentlyContinue |
        Where-Object { $_.Name -ne $ReferenceGroup } |
        Sort-Object Name)
    foreach ($targetGroup in $targetGroups) {
        foreach ($scenario in $Scenarios) {
            foreach ($filterTemplate in $DirectoryFilters) {
                $filter = $filterTemplate.Replace("{scenario}", $scenario)
                foreach ($srcDir in Get-ChildItem -Path $referenceDir -Directory -Filter $filter -ErrorAction SilentlyContinue) {
                    $dstDir = Join-Path $targetGroup.FullName $srcDir.Name
                    Copy-DirectoryFresh -Source $srcDir.FullName -Destination $dstDir
                }
            }

            foreach ($filterTemplate in $FileFilters) {
                $filter = $filterTemplate.Replace("{scenario}", $scenario)
                foreach ($srcFile in Get-ChildItem -Path $referenceDir -File -Filter $filter -ErrorAction SilentlyContinue) {
                    Copy-Item -LiteralPath $srcFile.FullName -Destination (Join-Path $targetGroup.FullName $srcFile.Name) -Force
                }
            }

            foreach ($spec in $NestedFileFilters) {
                $relativeDir = [string]$spec.RelativeDir
                $filter = ([string]$spec.Filter).Replace("{scenario}", $scenario)
                $srcNested = Join-Path $referenceDir $relativeDir
                if (-not (Test-Path $srcNested)) { continue }
                $dstNested = Join-Path $targetGroup.FullName $relativeDir
                New-Item -ItemType Directory -Force -Path $dstNested | Out-Null
                foreach ($srcFile in Get-ChildItem -Path $srcNested -File -Filter $filter -ErrorAction SilentlyContinue) {
                    Copy-Item -LiteralPath $srcFile.FullName -Destination (Join-Path $dstNested $srcFile.Name) -Force
                }
            }
        }
    }
}

function Remove-WorkingVariantDirs {
    foreach ($root in @("revised_network", "flow", "k_center\results")) {
        foreach ($group in Get-ChildItem $root -Directory -Filter "neighbor_seed_*" -ErrorAction SilentlyContinue) {
            Remove-Item -LiteralPath $group.FullName -Recurse -Force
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
$staticScenarios = @("modified_capacity", "modified_speed_limit")
$referenceExperimentGroup = "neighbor_seed_01"
$cityScope = if ($CityIds) { $CityIds } else { "all" }

New-Item -ItemType Directory -Force -Path $logDir | Out-Null
if (Test-Path $completionMarker) {
    Remove-Item -LiteralPath $completionMarker -Force
}

Write-Stage "Revision label: $revisionLabel"
Write-Stage "Change ratio: $ratioPercent%"
Write-Stage "City scope: $cityScope"
Write-Stage "Auto-revise V/C ranking OD: $RankingOd"

if ($StartStage -le 1) {
    Write-Stage "Stage 1/8: overwrite auto_revise outputs in $autoOutputDir"
    Remove-PathFresh $autoOutputDir

    Write-Stage "Stage 1/8: clean working outputs for four reconstruction scenarios"
    foreach ($group in Get-ChildItem "auto_revise\output" -Directory -Filter "neighbor_seed_*" -ErrorAction SilentlyContinue) {
        foreach ($scenario in $scenarios) {
            Remove-PathFresh (Join-Path $group.FullName $scenario)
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

    Write-Stage "Stage 1/8: generate revised networks"
    $reviseArgs = @(
        "-u", "auto_revise\revise_network.py",
        "--strategy", "proportional",
        "--skip-plots",
        "--scenarios", ($scenarios -join ","),
        "--allow-partial-degree",
        "--change-ratio", $ratioPercent,
        "--output-dir", $autoOutputDir,
        "--ranking-od", $RankingOd
    )
    if ($CityIds) {
        $reviseArgs += @("--city-ids", $CityIds)
    } else {
        $reviseArgs += "--all-cities"
    }
    & $pythonExe @reviseArgs
    Assert-LastExitCode "auto_revise"
}

if ($StartStage -le 2) {
    Write-Stage "Stage 2/8: copy revised networks to working revised_network"
    $moveArgs = @(
        "-u", "auto_revise\move_sensitive_revised_network.py",
        "--source-root", $autoOutputDir,
        "--dest-root", "revised_network"
    )
    if ($CityIds) {
        $moveArgs += @("--city-ids", $CityIds)
    } else {
        $moveArgs += "--all-cities"
    }
    & $pythonExe @moveArgs
    Assert-LastExitCode "revised-network sync"
}

if ($StartStage -le 3) {
    Write-Stage "Stage 3/8: overwrite K-center for revised networks"
    foreach ($scenario in $scenarios) {
        $kcenterArgs = @(
            "-u", "k_center\main.py",
            "--mode", "revised",
            "--scenario", $scenario,
            "--skip-figures",
            "--skip-evaluation"
        )
        if ($CityIds) {
            $kcenterArgs += @("--city-ids", $CityIds)
        } else {
            $kcenterArgs += "--all-cities"
        }
        & $pythonExe @kcenterArgs
        Assert-LastExitCode "K-center $scenario"
    }
}

if ($StartStage -le 4) {
    Write-Stage "Stage 4/8: overwrite revised traffic assignment"
    $taArgs = @{
        Mode = "revised"
        Scenarios = $scenarios
        MaxWorkers = $MaxWorkers
    }
    if ($CityIds) {
        $taArgs.CityIds = $CityIds
    }
    & "traffic_assignment\ncrun_parallel.ps1" @taArgs
    Assert-LastExitCode "traffic assignment"

    Write-Stage "Stage 4/8: copy static capacity/speed-limit TA results from $referenceExperimentGroup"
    Copy-StaticScenarioArtifacts `
        -Root (Join-Path $repoRoot "flow") `
        -Scenarios $staticScenarios `
        -ReferenceGroup $referenceExperimentGroup `
        -DirectoryFilters @("flow*_{scenario}")
}

if ($StartStage -le 5) {
    Write-Stage "Stage 5/8: archive working outputs into ratio-specific module folders"
    Copy-MatchingChildrenFresh -SourceRoot "revised_network" -DestinationRoot $revisedOutputDir -DirectoryFilters @("neighbor_seed_*")
    Copy-MatchingChildrenFresh -SourceRoot "flow" -DestinationRoot $flowOutputDir -DirectoryFilters @("neighbor_seed_*")
    Copy-MatchingChildrenFresh -SourceRoot "k_center\results" -DestinationRoot $kcenterOutputDir -DirectoryFilters @("neighbor_seed_*") -FileFilters @("*.csv")
    Write-Stage "Stage 5/8: complete static capacity/speed-limit artifacts in ratio folders"
    Copy-StaticScenarioArtifacts `
        -Root $revisedOutputDir `
        -Scenarios $staticScenarios `
        -ReferenceGroup $referenceExperimentGroup `
        -FileFilters @("*-{scenario}_*.csv") `
        -NestedFileFilters @(@{ RelativeDir = "traffic_assignment_input"; Filter = "*-{scenario}new_*.csv" })
    Copy-StaticScenarioArtifacts `
        -Root $flowOutputDir `
        -Scenarios $staticScenarios `
        -ReferenceGroup $referenceExperimentGroup `
        -DirectoryFilters @("flow*_{scenario}")
    Copy-StaticScenarioArtifacts `
        -Root $kcenterOutputDir `
        -Scenarios $staticScenarios `
        -ReferenceGroup $referenceExperimentGroup `
        -FileFilters @("*-{scenario}_*.csv")
    Write-Stage "Stage 5/8: clean temporary neighbor_seed_* working directories"
    Remove-WorkingVariantDirs
}

if ($StartStage -le 6) {
    Write-Stage "Stage 6/8: overwrite carbon-emission output directory"
    $baselineAnalysis = Join-Path $originalCarbonOutputDir "analysis_original.xlsx"
    if (-not (Test-Path $baselineAnalysis)) {
        throw "Missing original baseline: $baselineAnalysis. Run .\run_original_pipeline.ps1 first."
    }
    foreach ($od in 1..10) {
        $baselineFlow = Join-Path $originalFlowDir "flow$od"
        if (-not (Test-Path $baselineFlow)) {
            throw "Missing original flow baseline: $baselineFlow. Run .\run_original_pipeline.ps1 first."
        }
    }

    Remove-PathFresh $carbonOutputDir
    New-Item -ItemType Directory -Force -Path $carbonOutputDir | Out-Null
    Copy-Item -LiteralPath $baselineAnalysis -Destination (Join-Path $carbonOutputDir "analysis_original.xlsx") -Force
    foreach ($od in 1..10) {
        Copy-DirectoryFresh -Source (Join-Path $originalFlowDir "flow$od") -Destination (Join-Path $carbonOutputDir "flow$od")
    }

    Write-Stage "Stage 6/8: calculate carbon emissions into ratio-specific folder"
    foreach ($scenario in $scenarios) {
        & $pythonExe -u "carbon_emission_cal\pipeline.py" `
            --flow-root $flowOutputDir `
            --output-root $carbonOutputDir `
            --suffix $scenario
        Assert-LastExitCode "carbon emission $scenario"
    }
    Write-Stage "Stage 6/8: complete static capacity/speed-limit carbon outputs"
    Copy-StaticScenarioArtifacts `
        -Root $carbonOutputDir `
        -Scenarios $staticScenarios `
        -ReferenceGroup $referenceExperimentGroup `
        -DirectoryFilters @("flow*_{scenario}") `
        -FileFilters @("analysis_{scenario}.xlsx")
}

if ($StartStage -le 7) {
    Write-Stage "Stage 7/8: aggregate neighbor effects"
    New-Item -ItemType Directory -Force -Path $summaryDir | Out-Null
    & $pythonExe -u "carbon_emission_cal\aggregate_neighbor_effects.py" `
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
    & $pythonExe -u "visualizers\reconstruction_flow_comparison.py" --revision-label $revisionLabel --output-group $revisionLabel
    Assert-LastExitCode "flow comparison visualizer"
    & $pythonExe -u "visualizers\reconstruction_emissions_montage.py" --revision-label $revisionLabel --output-group $revisionLabel
    Assert-LastExitCode "emissions montage visualizer"
}

Write-Stage "Pipeline completed: $revisionLabel"
Set-Content -Path $completionMarker -Value (Get-Date -Format s) -Encoding ascii
