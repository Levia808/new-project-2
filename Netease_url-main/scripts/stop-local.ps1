param(
    [int]$Port = 0
)

$scriptPath = Join-Path $PSScriptRoot '..\stop-local.ps1'
& powershell -NoProfile -ExecutionPolicy Bypass -File $scriptPath @PSBoundParameters
