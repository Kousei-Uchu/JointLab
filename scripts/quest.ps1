# Let a Quest on its USB cable reach the standalone viewer. With Forge, use Forge's quest-usb.ps1 instead.
param([int]$Port = 8765)
. "$PSScriptRoot\_common.ps1"
if (-not (Get-Command adb -ErrorAction SilentlyContinue)) { throw 'adb was not found. Install Android Platform Tools.' }
Invoke-Checked adb reverse "tcp:$Port" "tcp:$Port"
Write-Host "In the Quest browser open http://localhost:$Port"
