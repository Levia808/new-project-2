param(
    [switch]$NoOpen,
    [switch]$Reinstall,
    [switch]$ForceRestart,
    [switch]$Background,
    [int]$Port = 0
)

$scriptPath = Join-Path $PSScriptRoot '..\start-local.ps1'
& powershell -NoProfile -ExecutionPolicy Bypass -File $scriptPath @PSBoundParameters
