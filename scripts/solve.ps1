# Solve one 3MF without the viewer: scripts\solve.ps1 model.3mf out [-Choice p1] [-KeepCopies]
# Choice: o<object id>, p<plate>, all, or asm (Assembly View). Empty means the first plate.
param([Parameter(Mandatory)][string]$Model, [Parameter(Mandatory)][string]$OutDir, [string]$Choice = '', [switch]$KeepCopies)
. "$PSScriptRoot\_common.ps1"
Assert-Setup
# paths are made full first, so they mean what they meant where you typed them
$Model = (Resolve-Path $Model).Path
$OutDir = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutDir)
$run = @('-m', 'jointlab', 'analyze', $Model, $OutDir)
if ($Choice) { $run += $Choice }
if ($KeepCopies) { $run += '--keep-copies' }
Set-Location $Root
& $VenvPython @run
exit $LASTEXITCODE
