foreach ($seed in 1..10) { $sd = "neighbor_seed_{0:D2}" -f $seed; Get-ChildItem "flow\$sd" -Directory -ErrorAction SilentlyContinue | Remove-Item -Recurse -Force; Remove-Item "carbon_emission_cal\output\$sd" -Recurse -Force -ErrorAction SilentlyContinue }
.\traffic_assignment\ncrun_parallel.ps1 -Mode revised -MaxWorkers 8
foreach ($seed in 1..10) { $sd = "neighbor_seed_{0:D2}" -f $seed; python -u carbon_emission_cal\pipeline.py --flow-root "flow\$sd" --output-root "carbon_emission_cal\output\$sd" }
.\traffic_assignment\ncrun_parallel.ps1 -Mode revised -MaxWorkers 8 -SkipExisting
foreach ($seed in 1..10) { $sd = "neighbor_seed_{0:D2}" -f $seed; python -u carbon_emission_cal\pipeline.py --flow-root "flow\$sd" --output-root "carbon_emission_cal\output\$sd" }