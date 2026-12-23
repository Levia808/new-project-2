[CmdletBinding()]
param([switch]$CheckExecution, [switch]$CheckNetwork, [switch]$CheckDocker,
      [ValidatePattern('^\d+\.\d+\.\d+$')][string]$ElectronVersion = '45.6.1')

# Read-only diagnostics by default. No software installation, service start or config changes.
$ErrorActionPreference = 'Stop'
$checks = [ordered]@{}
function Probe([string]$Name, [string]$Command, [string[]]$Arguments) {
  if (-not (Get-Command $Command -ErrorAction SilentlyContinue)) { $checks[$Name] = 'BLOCKED: command unavailable'; return }
  try {
    $result = & $Command @Arguments 2>$null
    if ($LASTEXITCODE -ne 0) { $checks[$Name] = "FAIL: exit $LASTEXITCODE"; return }
    $checks[$Name] = ($result -join ' ').Trim()
  } catch { $checks[$Name] = 'FAIL: command could not run' }
}
Probe 'Node' 'node' @('--version')
Probe 'npm' 'npm.cmd' @('--version')
Probe 'Yarn' 'yarn.cmd' @('--version')
Probe 'Python' 'python' @('--version')
Probe 'Git' 'git' @('--version')
Probe 'Docker CLI' 'docker' @('--version')
Probe 'Compose' 'docker' @('compose','version','--short')
$checks['Proxy variables set (names only)'] = @('HTTP_PROXY','HTTPS_PROXY','ALL_PROXY','NO_PROXY' | Where-Object { [Environment]::GetEnvironmentVariable($_) })
$checks['Electron/install tools on disk'] = [ordered]@{}
$project = Split-Path -Parent $PSScriptRoot
foreach ($tool in 'electron','electron-builder') {
  $file = Join-Path $project "node_modules/$tool/package.json"
  $checks['Electron/install tools on disk'][$tool] = if (Test-Path -LiteralPath $file) {
    (Get-Content -LiteralPath $file -Raw | ConvertFrom-Json).version
  } else { 'BLOCKED: not installed' }
}
if ($CheckExecution) {
  Probe 'Node child' 'node' @('-e',"const r=require('child_process').spawnSync(process.execPath,['-p','42'],{encoding:'utf8',timeout:5000}); console.log(r.error?.code || (r.status === 0 && r.stdout.trim() === '42' ? 'PASS' : 'FAIL'))")
} else { $checks['Node child'] = 'NOT RUN' }
if ($CheckNetwork) {
  Probe 'npm ping' 'npm.cmd' @('ping','--offline=false','--fetch-retries=0','--fetch-timeout=10000','--loglevel=error','--logs-max=0')
  if ($checks['npm ping'] -eq '') { $checks['npm ping'] = 'PASS: registry responded' }
  try {
    $uri = "https://github.com/electron/electron/releases/download/v$ElectronVersion/SHASUMS256.txt"
    $response = Invoke-WebRequest -UseBasicParsing -Uri $uri -Method Head -TimeoutSec 15
    $checks['Electron release metadata'] = "PASS: HTTP $($response.StatusCode) (not a binary download)"
  } catch { $checks['Electron release metadata'] = 'FAIL: official release metadata unavailable; no TLS or proxy settings changed' }
} else { $checks['Network'] = 'NOT RUN' }
if ($CheckDocker) {
  Probe 'Docker context' 'docker' @('context','show')
  Probe 'Docker engine OSType' 'docker' @('info','--format','{{.OSType}}')
  $service = Get-Service -Name 'com.docker.service' -ErrorAction SilentlyContinue
  $checks['Docker Desktop service'] = if ($service) { $service.Status.ToString() } else { 'Not found' }
  # Status text may contain local paths or be UTF-16; only report the exit result.
  if (Get-Command wsl.exe -ErrorAction SilentlyContinue) {
    & wsl.exe --status *> $null
    $checks['WSL status'] = "exit $LASTEXITCODE"
  }
} else { $checks['Docker engine'] = 'NOT RUN' }
$checks | ConvertTo-Json -Depth 4
