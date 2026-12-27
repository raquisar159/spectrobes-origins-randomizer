# decompile.ps1 - print the decompiled C (and nearby disassembly) of the function in
# Spectrobes: Origins' main.dol that contains each given address.
#
# How to run (from the project folder):
#   powershell -ExecutionPolicy Bypass -File tools\research\ghidra\decompile.ps1 0x80036140 [0x8006f1a0 ...]
# Optional: -OutFile <path> to keep the result (default: a temp file, printed then deleted).
#
# Needs: Ghidra 12.2 + GameCube loader, JDK 25 and the analysed project, at the paths in
# config.json's "ghidra" part (see config.example.json).
# Uses -readOnly, so the analysed project is never changed. Only one Ghidra process can open
# the project at a time: if it says the project is locked, wait or close the Ghidra GUI.
param(
    [Parameter(Mandatory = $true, Position = 0, ValueFromRemainingArguments = $true)]
    [string[]]$Address,
    [string]$OutFile = ""
)

. (Join-Path $PSScriptRoot "ghidra_config.ps1")   # sets $Ghidra, $ProjectDir, JAVA_HOME (config.json)

$keep = $OutFile -ne ""
if (-not $keep) { $OutFile = [System.IO.Path]::GetTempFileName() }
$logFile = [System.IO.Path]::GetTempFileName()

& "$Ghidra\support\analyzeHeadless.bat" $ProjectDir spectrobes `
    -process main.dol -noanalysis -readOnly `
    -scriptPath $PSScriptRoot -postScript DecompileAt.java $OutFile @Address *> $logFile

if ((Test-Path $OutFile) -and (Get-Item $OutFile).Length -gt 0) {
    Get-Content -Encoding UTF8 $OutFile
    if (-not $keep) { Remove-Item $OutFile }
    Remove-Item $logFile
    exit 0
} else {
    Write-Host "Decompile failed. Last lines of the Ghidra log ($logFile):"
    Get-Content $logFile -Tail 25
    exit 1
}
