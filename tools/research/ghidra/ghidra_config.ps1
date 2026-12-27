# ghidra_config.ps1 - shared setup for decompile.ps1 and apply_labels.ps1 (not run on its own).
#
# What it does:
#   Finds the project folder, reads the "ghidra" paths from config.json and sets $Repo, $Ghidra,
#   $ProjectDir, JAVA_HOME and Ghidra's settings/cache folders. The paths live in config.json
#   (gitignored) so no one's own folders are written into the repo; config.example.json shows them.
#
# Notes:
#   Ghidra's settings/cache are kept out of AppData: when a packaged (Store-type) app starts
#   these scripts, Windows redirects its AppData writes, which breaks Ghidra's script framework.

# The project folder is the first folder above this script that has config.example.json.
$Repo = $PSScriptRoot
while ($Repo -and -not (Test-Path (Join-Path $Repo "config.example.json"))) { $Repo = Split-Path $Repo }
if (-not $Repo) { Write-Error "Can't find the project folder (config.example.json) above $PSScriptRoot"; exit 1 }

$configFile = Join-Path $Repo "config.json"
if (-not (Test-Path $configFile)) { Write-Error "Missing config.json: copy config.example.json and fill in your paths."; exit 1 }
$cfg = (Get-Content -Raw -Encoding UTF8 $configFile | ConvertFrom-Json).ghidra
if ($null -eq $cfg) { Write-Error 'config.json has no "ghidra" paths: copy the "ghidra" part of config.example.json and fill it in.'; exit 1 }

$Ghidra     = $cfg.install_dir
$ProjectDir = $cfg.project_dir
$env:JAVA_HOME       = $cfg.java_home
$env:XDG_CONFIG_HOME = Join-Path $cfg.userdata_dir "config"
$env:XDG_CACHE_HOME  = Join-Path $cfg.userdata_dir "cache"
