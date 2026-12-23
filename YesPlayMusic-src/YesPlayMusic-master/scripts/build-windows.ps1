[CmdletBinding()]
param(
  [Parameter(Mandatory)][string]$OutputDirectory,
  [Parameter(Mandatory)][ValidatePattern('^\d+\.\d+\.\d+$')][string]$ElectronVersion,
  [Parameter(Mandatory)][ValidatePattern('^\d+\.\d+\.\d+$')][string]$PythonVersion,
  [Parameter(Mandatory)][string]$RuntimeInputs,
  [Parameter(Mandatory)][ValidatePattern('^[0-9a-fA-F]{64}$')][string]$RuntimeManifestSha256
)
$ErrorActionPreference = 'Stop'
. "$PSScriptRoot/release-tools.ps1"
$output = Get-AriaFreshOutput $OutputDirectory
$config = Get-AriaBuildConfig $ElectronVersion
$inputs = Get-AriaRuntimeInputs $RuntimeInputs $RuntimeManifestSha256
if ([Environment]::OSVersion.Platform -ne 'Win32NT' -or $env:PROCESSOR_ARCHITECTURE -ne 'AMD64') {
  throw 'Use native x64 PowerShell on a Windows x64 build host.'
}
$node = Get-Command node -CommandType Application | Select-Object -First 1
$npm = Get-Command npm.cmd -CommandType Application | Select-Object -First 1
$tar = Get-Command tar.exe -CommandType Application | Select-Object -First 1
Invoke-AriaChecked $node.Source @('-e',"const r=require('child_process').spawnSync(process.execPath,['-p','42'],{encoding:'utf8',timeout:5000}); if(r.error || r.status !== 0 || r.stdout.trim() !== '42') throw Error(r.error?.code || 'Child process probe failed');")

$snapshot = Copy-AriaSource $output 'windows-x64' $ElectronVersion $PythonVersion $RuntimeManifestSha256
$project = Join-Path $snapshot $AriaRelative
$runtime = Join-Path $output 'verified-runtime'
Copy-AriaRuntimeInputs $inputs $runtime $RuntimeManifestSha256
$staging = Join-Path $project 'build/netease-url-backend/Netease_url-main'
$venv = Join-Path $staging '.venv'
$null = New-Item -ItemType Directory -Path $venv -Force
Copy-AriaBackend (Join-Path $snapshot 'Netease_url-main') $staging
Set-Content -LiteralPath (Join-Path $project '.aria-package-build') -Value 'aria-package-build-v1' -Encoding ASCII
$archive = Join-Path $runtime 'python.tar.gz'
# The caller must trust the archive publisher as well as pinning its hash.
$entries = @(Invoke-AriaChecked $tar.Source @('-tzf',$archive))
if (-not $entries.Count -or ($entries -match '(^|/)\.\.(/|$)|[\\:]|^/(?!$)|^(?!python/|python$)')) {
  throw 'Unexpected portable CPython archive layout; expected python/ only.'
}
Invoke-AriaChecked $tar.Source @('-xzf',$archive,'--strip-components=1','-C',$venv)
$python = Join-Path $venv 'python.exe'
if (-not (Test-Path -LiteralPath $python -PathType Leaf) -or (Test-Path -LiteralPath (Join-Path $venv 'pyvenv.cfg'))) {
  throw 'Expected standalone python/python.exe, not a machine-local venv.'
}
Invoke-AriaChecked $node.Source @((Join-Path $project 'scripts/check-package-inputs.cjs'),'preflight',$project)
Invoke-AriaChecked $python @('-I','-c',"import struct,sys; assert sys.version.split()[0]=='$PythonVersion' and struct.calcsize('P')==8, sys.version; print(sys.version)")
Invoke-AriaChecked $python @('-I','-m','pip','--isolated','install','--no-index','--no-deps','--only-binary=:all:','--find-links',(Join-Path $runtime 'wheels'),'-r',(Join-Path $staging 'requirements.txt'))
Invoke-AriaChecked $python @('-I','-m','pip','--isolated','check')
Invoke-AriaChecked $python @('-I','-c','import aiohttp, certifi, cryptography, flask, PIL, requests, ssl; ssl.create_default_context(cafile=certifi.where())')
Invoke-AriaChecked $python @('-E','-s','-B','-X','utf8',(Join-Path $project 'tests/packaging/staged-backend-smoke.py'),$staging,'--desktop')
Invoke-AriaChecked $node.Source @((Join-Path $project 'scripts/check-package-inputs.cjs'),'self-test')
Invoke-AriaChecked $node.Source @('--test',(Join-Path $project 'tests/packaging/package-inputs.test.cjs'))
Invoke-AriaChecked $node.Source @((Join-Path $project 'scripts/check-package-inputs.cjs'),'preflight',$project)

$destination = Join-Path $output 'artifacts'
$previousNodeOptions = $env:NODE_OPTIONS
$previousAutoDiscovery = $env:CSC_IDENTITY_AUTO_DISCOVERY
Push-Location -LiteralPath $project
try {
  $env:CSC_IDENTITY_AUTO_DISCOVERY = 'false'
  $env:NODE_OPTIONS = '--openssl-legacy-provider' # Webpack 4 build only.
  Invoke-AriaChecked $npm.Source @('ci','--legacy-peer-deps','--no-audit','--no-fund')
  Invoke-AriaChecked $node.Source @('node_modules/electron/install.js')
  Invoke-AriaChecked $node.Source @('--test','--test-isolation=none','tests/v90_20261205_phase2_behavior_check.js','tests/desktop-ipc.test.js','tests/packaged-backend.test.js','tests/local-api-trust.test.js')
  Invoke-AriaChecked $node.Source @('-e',"const fs=require('fs');if(require('electron/package.json').version!=='$ElectronVersion'||!fs.existsSync(require('electron'))) throw Error('Locked Electron binary missing');")
  # Passing --config here replaces the Vue Electron plugin's whole merged
  # configuration, including directories.app and the bundled Python resource.
  Invoke-AriaChecked $node.Source @('node_modules/@vue/cli-service/bin/vue-cli-service.js','electron:build','--win','nsis','--x64','--publish','never')
  $name = "Aria-$($config.version)-windows-x64-setup.exe"
  $installer = Get-Item -LiteralPath (Join-Path $project "dist_electron/$name")
  if ($installer.PSIsContainer -or $installer.Length -le 0) { throw "Missing or empty installer: $name" }
  Invoke-AriaChecked $node.Source @((Join-Path $project 'scripts/check-package-inputs.cjs'),'verify-artifact',$installer.FullName)
  $null = New-Item -ItemType Directory -Path $destination
  Copy-Item -LiteralPath $installer.FullName -Destination $destination
  Write-AriaChecksums $destination @($name)
} finally {
  $env:NODE_OPTIONS = $previousNodeOptions
  $env:CSC_IDENTITY_AUTO_DISCOVERY = $previousAutoDiscovery
  Pop-Location
}
