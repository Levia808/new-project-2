param(
    [switch]$NoOpen,
    [switch]$Reinstall,
    [switch]$ForceRestart,
    [switch]$Background,
    [int]$Port = 0
)

$ErrorActionPreference = "Stop"

Set-Location $PSScriptRoot
$env:PYTHONIOENCODING = "utf-8"

function Write-Step {
    param([string]$Message)
    Write-Host ""
    Write-Host "==> $Message" -ForegroundColor Cyan
}

function Get-EnvValue {
    param(
        [string]$Name,
        [string]$Default
    )

    $envFile = Join-Path $PSScriptRoot ".env"
    if (-not (Test-Path -LiteralPath $envFile)) {
        return $Default
    }

    $line = Get-Content -LiteralPath $envFile -Encoding UTF8 |
        Where-Object { $_ -match "^\s*$([regex]::Escape($Name))\s*=" } |
        Select-Object -First 1
    if (-not $line) {
        return $Default
    }

    return (($line -split "=", 2)[1]).Trim().Trim('"').Trim("'")
}

function Test-ServiceReady {
    param([string]$Url)

    try {
        $response = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 2
        return ($response.StatusCode -ge 200 -and $response.StatusCode -lt 500)
    }
    catch {
        return $false
    }
}

function Test-CurrentFrontend {
    param([string]$Url)

    try {
        $response = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 3
        $content = $response.Content
        return ($content -like "*data-mode=`"member`"*" -and $content -like "*qr-login-btn*")
    }
    catch {
        return $false
    }
}

function Stop-PortListeners {
    param([int]$LocalPort)

    $pids = @(Get-NetTCPConnection -LocalPort $LocalPort -State Listen -ErrorAction SilentlyContinue |
        Select-Object -ExpandProperty OwningProcess -Unique)
    if (-not $pids -or $pids.Count -eq 0) {
        $pids = @(netstat -ano |
            ForEach-Object {
                if ($_ -match '^\s*TCP\s+\S+:(\d+)\s+\S+\s+LISTENING\s+(\d+)\s*$' -and [int]$matches[1] -eq $LocalPort) {
                    [int]$matches[2]
                }
            } |
            Select-Object -Unique)
    }

    foreach ($listenerPid in $pids) {
        $process = Get-Process -Id $listenerPid -ErrorAction SilentlyContinue
        if ($process) {
            Write-Host "Stopping process $($process.Id) on port $LocalPort ($($process.ProcessName))."
            Stop-Process -Id $process.Id -Force
        }
    }
}

function Get-PortListenerPids {
    param([int]$LocalPort)

    $pids = @(Get-NetTCPConnection -LocalPort $LocalPort -State Listen -ErrorAction SilentlyContinue |
        Select-Object -ExpandProperty OwningProcess -Unique)
    if (-not $pids -or $pids.Count -eq 0) {
        $pids = @(netstat -ano |
            ForEach-Object {
                if ($_ -match '^\s*TCP\s+\S+:(\d+)\s+\S+\s+LISTENING\s+(\d+)\s*$' -and [int]$matches[1] -eq $LocalPort) {
                    [int]$matches[2]
                }
            } |
            Select-Object -Unique)
    }
    return $pids
}

function Start-ServiceProcess {
    param(
        [string]$PythonPath,
        [string]$WorkingDirectory
    )

    $runtimeState = Join-Path $WorkingDirectory "runtime\state"
    $runtimeLogs = Join-Path $WorkingDirectory "runtime\logs"
    New-Item -ItemType Directory -Force -Path $runtimeState, $runtimeLogs | Out-Null
    $outLog = Join-Path $runtimeLogs "server-current.out.log"
    $errLog = Join-Path $runtimeLogs "server-current.err.log"

    $before = @(Get-PortListenerPids -LocalPort $Port)
    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $pythonCmd = '"' + $PythonPath + '" main.py'
    $psi.FileName = 'cmd.exe'
    $psi.Arguments = '/c set PYTHONIOENCODING=utf-8&& set PORT=' + $Port + '&& ' + $pythonCmd
    $psi.WorkingDirectory = $WorkingDirectory
    $psi.UseShellExecute = $false
    $psi.CreateNoWindow = $true
    $psi.RedirectStandardOutput = $true
    $psi.RedirectStandardError = $true

    $process = [System.Diagnostics.Process]::Start($psi)
    if (-not $process) {
        return $null
    }

    $stdoutStream = $process.StandardOutput
    $stderrStream = $process.StandardError
    $stdoutTask = [System.Threading.Tasks.Task]::Run([Action]{
        try {
            $stdoutText = $stdoutStream.ReadToEnd()
            if ($stdoutText) {
                Add-Content -LiteralPath $outLog -Value $stdoutText -Encoding UTF8
            }
        } catch {}
    })
    $stderrTask = [System.Threading.Tasks.Task]::Run([Action]{
        try {
            $stderrText = $stderrStream.ReadToEnd()
            if ($stderrText) {
                Add-Content -LiteralPath $errLog -Value $stderrText -Encoding UTF8
            }
        } catch {}
    })

    for ($i = 0; $i -lt 20; $i++) {
        Start-Sleep -Milliseconds 300
        $after = @(Get-PortListenerPids -LocalPort $Port)
        $newPid = $after | Where-Object { $before -notcontains $_ } | Select-Object -First 1
        if ($newPid) {
            return Get-Process -Id $newPid -ErrorAction SilentlyContinue
        }
        if ($process.HasExited) {
            return $process
        }
    }
    return $process
}

$venvPython = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
$requirements = Join-Path $PSScriptRoot "requirements.txt"
$envFile = Join-Path $PSScriptRoot ".env"
$envExample = Join-Path $PSScriptRoot ".env.example"

if (-not (Test-Path -LiteralPath $envFile) -and (Test-Path -LiteralPath $envExample)) {
    Write-Step "Creating .env from .env.example"
    Copy-Item -LiteralPath $envExample -Destination $envFile
}

if (-not (Test-Path -LiteralPath $venvPython)) {
    Write-Step "Creating Python virtual environment"
    $systemPython = Get-Command python -ErrorAction SilentlyContinue
    if (-not $systemPython) {
        throw "Python was not found. Install Python 3.10+ and rerun this file."
    }
    & $systemPython.Source -m venv ".venv"
}

$depsMarker = Join-Path $PSScriptRoot ".venv\.deps-installed"
$depsReady = $false
if (-not $Reinstall -and (Test-Path -LiteralPath $depsMarker)) {
    $depsReady = $true
}
elseif (-not $Reinstall) {
    & $venvPython -c "import flask, requests, qrcode, cryptography" 2>$null
    $depsReady = ($LASTEXITCODE -eq 0)
    if ($depsReady) {
        Set-Content -LiteralPath $depsMarker -Value (Get-Date).ToString("s") -Encoding UTF8
    }
}

if (-not $depsReady) {
    Write-Step "Installing Python dependencies"
    & $venvPython -m pip install --upgrade pip
    & $venvPython -m pip install -r $requirements
    if ($LASTEXITCODE -ne 0) {
        throw "Dependency installation failed. Check the network or pip output above."
    }
    Set-Content -LiteralPath $depsMarker -Value (Get-Date).ToString("s") -Encoding UTF8
}

if ($Port -le 0) {
    $Port = [int](Get-EnvValue -Name "PORT" -Default "5000")
}
$env:PORT = [string]$Port

$url = "http://127.0.0.1:$Port"
$healthUrl = "$url/health"
$pidFile = Join-Path $PSScriptRoot "runtime\state\server-current.pid"
$outLog = Join-Path $PSScriptRoot "runtime\logs\server-current.out.log"
$errLog = Join-Path $PSScriptRoot "runtime\logs\server-current.err.log"

Write-Step "Checking service on $url"
if (Test-ServiceReady -Url $healthUrl) {
    if (Test-CurrentFrontend -Url $url) {
        Write-Host "Current service is already running."
    }
    elseif ($ForceRestart) {
        Write-Host "Port $Port is serving an old or different frontend. Restarting it." -ForegroundColor Yellow
        Stop-PortListeners -LocalPort $Port
        Start-Sleep -Milliseconds 800
    }
    else {
        $pids = (Get-PortListenerPids -LocalPort $Port) -join ", "
        throw "Port $Port is serving an old or different frontend by process id(s): $pids. Run: .\start-local.ps1 -ForceRestart"
    }
}

if (-not (Test-ServiceReady -Url $healthUrl)) {
    $listeners = @(Get-PortListenerPids -LocalPort $Port)
    if ($listeners.Count -gt 0) {
        $pids = $listeners -join ", "
        throw "Port $Port is already in use by process id(s): $pids. Stop that process or run: .\start-local.ps1 -Port 5001"
    }

    Write-Step "Starting Flask service"
    if ($Background) {
        $process = Start-ServiceProcess `
            -PythonPath $venvPython `
            -WorkingDirectory $PSScriptRoot
        if ($process) {
            Set-Content -LiteralPath $pidFile -Value $process.Id -Encoding ASCII
        }

        $ready = $false
        for ($i = 0; $i -lt 40; $i++) {
            Start-Sleep -Milliseconds 500
            if (Test-ServiceReady -Url $healthUrl) {
                $ready = $true
                break
            }
            if ($process -and $process.HasExited) {
                break
            }
        }

        if (-not $ready) {
            throw "Flask service did not start. Try running without -Background to view the server output."
        }
    }
    else {
        if (-not $NoOpen) {
            Write-Step "Opening frontend page"
            Start-Process $url
        }

        Write-Host ""
        Write-Host "Netease URL service is starting in this window:" -ForegroundColor Green
        Write-Host "  $url"
        Write-Host "Keep this window open. Press Ctrl+C here to stop the service."
        Write-Host ""
        & $venvPython "$PSScriptRoot\main.py"
        exit $LASTEXITCODE
    }
}

if (-not $NoOpen) {
    Write-Step "Opening frontend page"
    Start-Process $url
}

Write-Host ""
Write-Host "Netease URL service is ready:" -ForegroundColor Green
Write-Host "  $url"
Write-Host ""
Write-Host "Useful commands:"
Write-Host "  Stop service:  .\stop-local.ps1"
Write-Host "  View logs:     Get-Content -Wait .\runtime\logs\music_api.log"
