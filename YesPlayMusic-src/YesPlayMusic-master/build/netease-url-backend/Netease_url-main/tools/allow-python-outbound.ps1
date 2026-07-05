$ErrorActionPreference = "Stop"

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$projectRoot = Split-Path -Parent $scriptDir
$python = Join-Path $projectRoot ".venv\Scripts\python.exe"
$ruleName = "Netease_url Python outbound"

function Test-Administrator {
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = New-Object Security.Principal.WindowsPrincipal($identity)
    return $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

if (-not (Test-Path -LiteralPath $python)) {
    throw "Python virtual environment was not found: $python. Create it first with: python -m venv .venv"
}

if (-not (Test-Administrator)) {
    Write-Host "Administrator PowerShell is required to add a Windows Defender Firewall rule."
    Write-Host "Run this command from an elevated PowerShell window:"
    Write-Host "powershell -NoProfile -ExecutionPolicy Bypass -File `"$PSCommandPath`""
    exit 1
}

$existingRules = Get-NetFirewallRule -DisplayName $ruleName -ErrorAction SilentlyContinue
if ($existingRules) {
    $existingRules | Remove-NetFirewallRule
}

New-NetFirewallRule `
    -DisplayName $ruleName `
    -Direction Outbound `
    -Program $python `
    -Action Allow `
    -Profile Any `
    -Protocol TCP `
    -RemotePort 443 `
    | Out-Null

Write-Host "Added outbound HTTPS firewall allow rule:"
Write-Host "  Rule: $ruleName"
Write-Host "  Program: $python"
Write-Host ""
Write-Host "Now verify NetEase connectivity:"
Write-Host "  Set-Location `"$projectRoot`""
Write-Host "  .\.venv\Scripts\python.exe tools\parse_self_check.py --level standard"
