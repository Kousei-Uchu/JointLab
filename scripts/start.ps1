# Start the viewer on its own (not needed with Forge). Ctrl+C stops it.
param([int]$Port = 8765, [switch]$NoBrowser)
. "$PSScriptRoot\_common.ps1"
Assert-Setup
Set-Location $Root
$run = @('-m', 'jointlab', 'serve', '--port', $Port)
if ($NoBrowser) { $run += '--no-browser' }
& $VenvPython @run
