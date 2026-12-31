# Set up a standalone JointLab (Forge does not need this). Safe to run again.
. "$PSScriptRoot\_common.ps1"
Set-Location $Root
if (-not (Test-Path $VenvPython)) {
    if (Get-Command python -ErrorAction SilentlyContinue) { Invoke-Checked python -m venv .venv }
    elseif (Get-Command py -ErrorAction SilentlyContinue) { Invoke-Checked py -3 -m venv .venv }
    else { throw 'Python 3.10 or newer was not found. Install it from python.org.' }
}
Invoke-Checked $VenvPython -m pip install -r requirements.txt
Write-Host 'Done. Next: scripts\start.ps1'
