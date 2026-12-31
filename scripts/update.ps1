# Get the newest code and its requirements.
. "$PSScriptRoot\_common.ps1"
Assert-Setup
Set-Location $Root
Invoke-Checked git pull --ff-only
Invoke-Checked $VenvPython -m pip install -r requirements.txt
