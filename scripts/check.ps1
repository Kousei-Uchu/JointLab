# Compare joint counts on reference models. -Update records models not yet listed.
param([switch]$Update)
. "$PSScriptRoot\_common.ps1"
Assert-Setup
Set-Location $Root
$run = @('check.py'); if ($Update) { $run += '--update' }
& $VenvPython @run
exit $LASTEXITCODE
