# pack.ps1: zips the project this script sits in.
# Left out: data folders, any folder with "3mf" in its name, backups, zips and __pycache__.
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.IO.Compression
Add-Type -AssemblyName System.IO.Compression.FileSystem

$root = $PSScriptRoot
$target = Join-Path $root ('{0}_{1}.zip' -f (Split-Path $root -Leaf), (Get-Date -Format 'yyyy-MM-dd_HHmmss'))

# -like patterns, matched against a single folder or file name (case does not matter)
$skipFolders = 'data', 'scenes', '*3mf*', '*backup*', '__pycache__', '.git', '.venv', 'venv', 'logs'
$skipFiles = '*.zip', '*.bak', '*.old', '*.orig', '*.before-*', '*backup*', '*.pyc'

function Test-Skip([string]$name, [string[]]$patterns) {
    foreach ($pattern in $patterns) {
        if ($name -like $pattern) { return $true }
    }
    return $false
}

# Walks the tree by hand so that skipped folders are never opened at all.
function Get-ProjectFiles([string]$folder) {
    foreach ($item in Get-ChildItem -LiteralPath $folder -Force) {
        if ($item.PSIsContainer) {
            if (-not (Test-Skip $item.Name $skipFolders)) { Get-ProjectFiles $item.FullName }
        }
        elseif (-not (Test-Skip $item.Name $skipFiles)) {
            $item
        }
    }
}

$files = @(Get-ProjectFiles $root)
$zip = [IO.Compression.ZipFile]::Open($target, 'Create')
try {
    foreach ($file in $files) {
        # Path inside the zip, relative to the project root, with forward slashes
        $entry = $file.FullName.Substring($root.Length).TrimStart('\', '/').Replace('\', '/')
        [void][IO.Compression.ZipFileExtensions]::CreateEntryFromFile($zip, $file.FullName, $entry)
    }
}
finally {
    $zip.Dispose()
}

Write-Host ('Zipped {0} files into {1}' -f $files.Count, $target)
