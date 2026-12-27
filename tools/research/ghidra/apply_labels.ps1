# apply_labels.ps1 - put our names for the game's functions and data (docs/game/game-code.md) into the
# analysed Ghidra project, so decompile.ps1 and the Ghidra window show e.g. StageMgr_SetPending
# instead of FUN_8018bc0c.
#
# How to run (from the project folder):
#   powershell -ExecutionPolicy Bypass -File tools\research\ghidra\apply_labels.ps1
# Optional: -NoBackup to skip the backup copy (only if you made one yourself just now).
#
# What it does:
#   1. Copies the Ghidra project to <project_dir>-backup-<date-time> (this script changes it).
#   2. python tools/research/game_code.py labels -> output/ghidra_labels.tsv (the table as name lines).
#   3. Runs ApplyLabels.java on main.dol in the project (no -readOnly: the names are saved).
#   4. Prints the report: what was renamed, made or skipped.
# Run it again after adding rows to docs/game/game-code.md. Needs the same setup as decompile.ps1
# (Ghidra 12.2, JDK 25, the analysed project; paths in config.json). Close the
# Ghidra window first: only one Ghidra can open the project at a time.
param([switch]$NoBackup)

. (Join-Path $PSScriptRoot "ghidra_config.ps1")   # sets $Repo, $Ghidra, $ProjectDir, JAVA_HOME (config.json)

if (-not $NoBackup) {
    $backup = "$ProjectDir-backup-" + (Get-Date -Format "yyyy-MM-dd-HHmm")
    Copy-Item -Recurse $ProjectDir $backup
    Write-Output "Backup: $backup"
}

$tsv = Join-Path $Repo "output\ghidra_labels.tsv"
python (Join-Path $Repo "tools\research\game_code.py") labels $tsv
if ($LASTEXITCODE -ne 0) { exit 1 }

$report  = [System.IO.Path]::GetTempFileName()
$logFile = [System.IO.Path]::GetTempFileName()
& "$Ghidra\support\analyzeHeadless.bat" $ProjectDir spectrobes `
    -process main.dol -noanalysis `
    -scriptPath $PSScriptRoot -postScript ApplyLabels.java $tsv $report *> $logFile

if ((Test-Path $report) -and (Get-Item $report).Length -gt 0) {
    Get-Content -Encoding UTF8 $report
    Remove-Item $report, $logFile
    exit 0
} else {
    Write-Output "Ghidra produced no report. Last lines of its log ($logFile):"
    Get-Content $logFile -Tail 30
    exit 1
}
