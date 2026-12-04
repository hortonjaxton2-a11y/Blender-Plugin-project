<#
.SYNOPSIS
    Create or refresh the Python environment for the CoMaya reproduction.
.DESCRIPTION
    Creates <project>\.venv from Python 3.11 (or -PythonExe), installs the pinned
    packages in study\env\requirements.txt, optionally matplotlib, then runs
    study\env\check_env.py and returns its exit code.
.EXAMPLE
    .\study\env\setup_env.ps1
.EXAMPLE
    .\study\env\setup_env.ps1 -WithPlot -IndexUrl https://pypi.tuna.tsinghua.edu.cn/simple
#>
[CmdletBinding()]
param(
    [string]$PythonExe = "",
    [string]$PythonVersion = "3.11",
    [string]$VenvPath = ".venv",
    [switch]$WithPlot,
    [string]$IndexUrl = ""
)

$ErrorActionPreference = "Stop"
$projectRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)

function Find-Python {
    if ($PythonExe) {
        if (-not (Test-Path $PythonExe)) { throw "PythonExe not found: $PythonExe" }
        return $PythonExe
    }
    $launcher = Get-Command py -ErrorAction SilentlyContinue
    if ($launcher) {
        $resolved = & py "-$PythonVersion" -c "import sys; print(sys.executable)" 2>$null
        if ($LASTEXITCODE -eq 0 -and $resolved) { return $resolved.Trim() }
    }
    $fallbacks = @(
        (Join-Path $env:LOCALAPPDATA "Programs\Python\Python311\python.exe"),
        "C:\Python311\python.exe",
        (Join-Path $env:LOCALAPPDATA "Programs\Python\Python312\python.exe")
    )
    foreach ($candidate in $fallbacks) {
        if (Test-Path $candidate) { return $candidate }
    }
    throw "No Python $PythonVersion found. Install Python 3.11 or pass -PythonExe <path>."
}

Write-Host "project : $projectRoot"
$python = Find-Python
Write-Host "base py : $python"

$venvDir = Join-Path $projectRoot $VenvPath
$venvPython = Join-Path $venvDir "Scripts\python.exe"

if (-not (Test-Path $venvPython)) {
    Write-Host "creating venv: $venvDir"
    & $python -m venv $venvDir
    if ($LASTEXITCODE -ne 0) { throw "venv creation failed (exit $LASTEXITCODE)" }
} else {
    Write-Host "reusing venv: $venvDir"
}

$requirements = Join-Path $projectRoot "study\env\requirements.txt"
$pipArgs = @("-m", "pip", "install", "--disable-pip-version-check", "-r", $requirements)
if ($IndexUrl) { $pipArgs += @("--index-url", $IndexUrl) }
Write-Host "installing core requirements"
& $venvPython @pipArgs
if ($LASTEXITCODE -ne 0) { throw "pip install failed (exit $LASTEXITCODE); check network or pass -IndexUrl" }

if ($WithPlot) {
    $plotArgs = @("-m", "pip", "install", "--disable-pip-version-check", "-r",
                  (Join-Path $projectRoot "study\env\requirements-plot.txt"))
    if ($IndexUrl) { $plotArgs += @("--index-url", $IndexUrl) }
    Write-Host "installing plot requirements"
    & $venvPython @plotArgs
    if ($LASTEXITCODE -ne 0) { throw "plot requirements failed (exit $LASTEXITCODE)" }
}

Write-Host ""
& $venvPython (Join-Path $projectRoot "study\env\check_env.py")
exit $LASTEXITCODE
