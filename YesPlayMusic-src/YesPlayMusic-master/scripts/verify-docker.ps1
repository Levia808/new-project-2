[CmdletBinding()]
param(
  [ValidatePattern('^[A-Za-z0-9_-]+$')][string]$Context = 'desktop-linux',
  [string]$EvidenceDirectory
)

$ErrorActionPreference = 'Stop'
function Invoke-DockerCheck([string]$Label, [string[]]$Arguments) {
  Write-Host "== $Label =="
  & docker --context $Context @Arguments
  if ($LASTEXITCODE -ne 0) { throw "$Label failed (exit $LASTEXITCODE). Subsequent checks were not run." }
}

# A crashed Desktop can keep its named pipe open without answering. Bound the
# read-only version probe; terminate only the CLI process created here.
Write-Host '== Client and Server =='
$dockerExe = Get-Command docker -CommandType Application | Select-Object -First 1
$probe = [Diagnostics.Process]::new()
$probe.StartInfo.FileName = $dockerExe.Source
$probe.StartInfo.Arguments = "--context $Context version"
$probe.StartInfo.UseShellExecute = $false
$probe.StartInfo.CreateNoWindow = $true
$probe.StartInfo.RedirectStandardOutput = $true
$probe.StartInfo.RedirectStandardError = $true
try {
  if (-not $probe.Start()) { throw 'Could not launch Docker CLI.' }
  $stdout = $probe.StandardOutput.ReadToEndAsync()
  $stderr = $probe.StandardError.ReadToEndAsync()
  if (-not $probe.WaitForExit(20000)) {
    if (-not $probe.HasExited) { $probe.Kill() }
    throw 'Docker version did not finish within 20 seconds; no containers started.'
  }
  Write-Host ($stdout.GetAwaiter().GetResult().TrimEnd())
  if ($probe.ExitCode -ne 0) {
    throw "Docker version failed (exit $($probe.ExitCode)): $($stderr.GetAwaiter().GetResult().TrimEnd())"
  }
} finally { $probe.Dispose() }
Invoke-DockerCheck 'Contexts' @('context','ls')
Invoke-DockerCheck 'Compose' @('compose','version')
$os = Invoke-DockerCheck 'Engine OS' @('info','--format','{{.OSType}}')
if ($os -ne 'linux') { throw "Expected a Linux engine, got $os." }
Write-Host "Engine OS: $os"
if (-not $EvidenceDirectory) { $EvidenceDirectory = Join-Path ([IO.Path]::GetTempPath()) ("aria-docker-verify-" + [guid]::NewGuid().ToString('N')) }
$path = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($EvidenceDirectory)
if (Test-Path -LiteralPath $path) { throw "Evidence directory must not exist: $path" }
$null = New-Item -ItemType Directory -Path $path
Write-Host "Evidence and bind mount: $path"
Invoke-DockerCheck 'hello-world' @('run','--rm','--pull=always','hello-world')
Invoke-DockerCheck 'Ubuntu Linux kernel' @('run','--rm','--pull=always','ubuntu:24.04','uname','-a')
Invoke-DockerCheck 'Ubuntu userspace' @('run','--rm','ubuntu:24.04','cat','/etc/os-release')
Set-Content -LiteralPath (Join-Path $path 'host.txt') -Value 'aria-host-ok' -Encoding ASCII -NoNewline
Set-Content -LiteralPath (Join-Path $path 'compose.yaml') -Encoding ASCII -Value @"
services:
  build-network-probe:
    image: node:24.11.1-bookworm
    network_mode: bridge
    volumes:
      - ./:/probe
    command: ["node", "-e", "const fs = require('node:fs'); if (fs.readFileSync('/probe/host.txt','utf8') !== 'aria-host-ok') throw Error('host file mismatch'); Promise.all(process.argv.slice(1).map(async url => { const result = await fetch(url, {signal: AbortSignal.timeout(15000)}); if (!result.ok) throw Error('HTTP ' + result.status + ' for ' + url); console.log('HTTPS OK: ' + url); })).then(() => fs.writeFileSync('/probe/container.txt','aria-container-ok')).catch(error => {console.error(error); process.exitCode = 1;})", "https://registry.npmjs.org/electron/45.6.1", "https://github.com/electron/electron/releases/download/v45.6.1/SHASUMS256.txt", "https://pypi.org/pypi/aiohttp/3.12.15/json"]
"@
$project = 'aria-docker-verify-' + [guid]::NewGuid().ToString('N').Substring(0,12)
Invoke-DockerCheck 'Compose bind-mount and dependency network' @('compose','--file',(Join-Path $path 'compose.yaml'), '--project-name',$project,'run','--rm','--no-deps','--pull','always','build-network-probe')
if ((Get-Content -LiteralPath (Join-Path $path 'container.txt') -Raw) -ne 'aria-container-ok') { throw 'Container did not write the expected bind-mount marker.' }
Write-Host 'PASS: Linux Engine, hello-world, Ubuntu, Compose, host read/write bind mount and build registry HTTPS.'
