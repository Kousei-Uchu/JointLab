# Shared by the other scripts. Not meant to be run by itself.
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
$Win = $env:OS -eq 'Windows_NT'
$VenvPython = Join-Path $Root $(if ($Win) { '.venv\Scripts\python.exe' } else { '.venv/bin/python' })

function Invoke-Checked([string]$Program) {
    & $Program @args
    if ($LASTEXITCODE -ne 0) { throw "$Program failed with code $LASTEXITCODE" }
}
function Assert-Setup { if (-not (Test-Path $VenvPython)) { throw 'JointLab is not set up yet. Run scripts\setup.ps1 first.' } }
