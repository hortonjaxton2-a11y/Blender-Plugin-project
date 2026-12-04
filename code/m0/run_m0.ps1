<#
.SYNOPSIS
    Run code/m0/blender_m0.py under every Blender found under D:\Blender.
.EXAMPLE
    powershell -NoProfile -ExecutionPolicy Bypass -File .\code\m0\run_m0.ps1
#>
[CmdletBinding()]
param(
    [string]$BlenderRoot = "D:\Blender",
    [string]$ProjectRoot = ""
)

$ErrorActionPreference = "Continue"
if (-not $ProjectRoot) {
    $ProjectRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
}
$script = Join-Path $ProjectRoot "code\m0\blender_m0.py"
$logDir = Join-Path $ProjectRoot "results\m0"
New-Item -ItemType Directory -Force -Path $logDir | Out-Null

# Keep Blender's user dirs inside the workspace so the run does not depend on
# %APPDATA% permissions and leaves no traces outside the project.
$userRoot = Join-Path $ProjectRoot "tmp\blender-user"
$env:BLENDER_USER_CONFIG = Join-Path $userRoot "config"
$env:BLENDER_USER_SCRIPTS = Join-Path $userRoot "scripts"
$env:BLENDER_USER_DATAFILES = Join-Path $userRoot "datafiles"
$env:BLENDER_USER_EXTENSIONS = Join-Path $userRoot "extensions"
foreach ($dir in @($env:BLENDER_USER_CONFIG, $env:BLENDER_USER_SCRIPTS, $env:BLENDER_USER_DATAFILES, $env:BLENDER_USER_EXTENSIONS)) {
    New-Item -ItemType Directory -Force -Path $dir | Out-Null
}

if (-not (Test-Path $script)) { throw "missing script: $script" }
if (-not (Test-Path $BlenderRoot)) { throw "missing Blender root: $BlenderRoot" }

$executables = Get-ChildItem -Path $BlenderRoot -Filter "blender.exe" -Recurse -Depth 3 -ErrorAction SilentlyContinue |
    Where-Object { $_.FullName -match 'blender-\d+\.\d+' } |
    Sort-Object FullName

if (-not $executables) { throw "no blender.exe found under $BlenderRoot" }

$summary = @()
foreach ($item in $executables) {
    $exe = $item.FullName
    $label = if ($exe -match 'blender-(\d+\.\d+\.\d+)') { $Matches[1] } else { "unknown" }
    $log = Join-Path $logDir ("run-" + $label + ".log")
    Write-Host ""
    Write-Host ("=== Blender " + $label + " ===")
    & $exe --background --factory-startup --python $script 2>&1 | Tee-Object -FilePath $log | Select-String -Pattern '^(PASS|FAIL|ENV|RESULT_WRITTEN|SUMMARY)'
    $code = $LASTEXITCODE
    $summary += [pscustomobject]@{ version = $label; exe = $exe; exit_code = $code; log = $log }
}

Write-Host ""
Write-Host "=== summary ==="
$summary | Format-Table -AutoSize
if ($summary.Where({ $_.exit_code -ne 0 })) { exit 1 }
exit 0
