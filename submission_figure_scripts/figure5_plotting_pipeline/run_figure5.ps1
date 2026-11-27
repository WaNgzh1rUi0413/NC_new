param(
    [string]$Python = 'python',
    [string]$Rscript = 'Rscript'
)

$ErrorActionPreference = 'Stop'

function Invoke-Step {
    param([string]$Program, [string[]]$Arguments)
    Write-Host "Running $Program $($Arguments -join ' ')"
    & $Program @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "Exit code ${LASTEXITCODE}: $Program $($Arguments -join ' ')"
    }
}

$previousRoot = $env:FIGURE5_PROJECT_ROOT
$previousLibrary = $env:R_LIBS_USER
Push-Location -LiteralPath (Join-Path $PSScriptRoot 'scripts')
try {
    $env:FIGURE5_PROJECT_ROOT = $PSScriptRoot
    if ($env:LOCALAPPDATA) {
        $localR = Join-Path $env:LOCALAPPDATA 'R/win-library'
        if (Test-Path -LiteralPath $localR) {
            $version = & $Rscript '--vanilla' '-e' 'cat(paste(R.version$major, strsplit(R.version$minor, ".", fixed = TRUE)[[1]][1], sep = "."))'
            if ($LASTEXITCODE -ne 0) { throw 'Unable to detect R version.' }
            $versionedLibrary = Join-Path $localR $version
            if (-not $env:R_LIBS_USER -and (Test-Path -LiteralPath $versionedLibrary)) {
                $env:R_LIBS_USER = $versionedLibrary
            }
        }
    }
    Invoke-Step $Python @('-B', 'Figure5-1_city_heatmaps.py', '--revision-label', 'revise_10pct', '--muted-heatmaps-only')
    foreach ($script in @(
        'Figure5-2_prepare_strategy_data.R',
        'Figure5-2_match_ggmcf.R',
        'Figure5-2-1_intervention_legend.R',
        'Figure5-2-2_global_intervention_share.R',
        'Figure5-2-3_city_level_intervention.R',
        'Figure5-2_global_intervention_maps.R',
        'Figure5-3_emission_reduction_violin.R'
    )) {
        Invoke-Step $Rscript @('--vanilla', $script)
    }
    Write-Host 'Figure 5 reproduction completed. See scripts/output/.'
} finally {
    Pop-Location
    $env:FIGURE5_PROJECT_ROOT = $previousRoot
    $env:R_LIBS_USER = $previousLibrary
}
