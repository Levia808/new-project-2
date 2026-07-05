param(
    [int]$Port = 0
)

$ErrorActionPreference = "Stop"

Set-Location $PSScriptRoot

function Get-EnvPort {
    $envFile = Join-Path $PSScriptRoot ".env"
    if (-not (Test-Path -LiteralPath $envFile)) {
        return 5000
    }
    $line = Get-Content -LiteralPath $envFile -Encoding UTF8 |
        Where-Object { $_ -match '^\s*PORT\s*=' } |
        Select-Object -First 1
    if (-not $line) {
        return 5000
    }
    return [int](($line -split '=', 2)[1].Trim().Trim('"').Trim("'"))
}

if ($Port -le 0) {
    $Port = Get-EnvPort
}

$stopped = $false

$pidFile = Join-Path $PSScriptRoot "runtime\state\server-current.pid"
if (Test-Path -LiteralPath $pidFile) {
    $processIdText = (Get-Content -LiteralPath $pidFile -Raw -Encoding UTF8).Trim()
    if ($processIdText -match '^\d+$') {
        $process = Get-Process -Id ([int]$processIdText) -ErrorAction SilentlyContinue
        if ($process) {
            Stop-Process -Id $process.Id -Force
            Write-Host "Stopped service process $($process.Id)."
            $stopped = $true
        }
    }
    Remove-Item -LiteralPath $pidFile -Force
}

$listenerPids = @(Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue |
    Select-Object -ExpandProperty OwningProcess -Unique)
if (-not $listenerPids -or $listenerPids.Count -eq 0) {
    $listenerPids = @(netstat -ano |
        ForEach-Object {
            if ($_ -match '^\s*TCP\s+\S+:(\d+)\s+\S+\s+LISTENING\s+(\d+)\s*$' -and [int]$matches[1] -eq $Port) {
                [int]$matches[2]
            }
        } |
        Select-Object -Unique)
}

foreach ($listenerPid in $listenerPids) {
    $process = Get-Process -Id $listenerPid -ErrorAction SilentlyContinue
    if ($process) {
        Stop-Process -Id $process.Id -Force
        Write-Host "Stopped process $($process.Id) listening on port $Port."
        $stopped = $true
    }
}

if (-not $stopped) {
    Write-Host "No local service was running on port $Port."
}
