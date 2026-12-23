[CmdletBinding()]
param(
  [Parameter(Mandatory)][string]$OutputDirectory,
  [Parameter(Mandatory)][ValidatePattern('^\d+\.\d+\.\d+$')][string]$ElectronVersion,
  [Parameter(Mandatory)][ValidatePattern('^\d+\.\d+\.\d+$')][string]$PythonVersion,
  [Parameter(Mandatory)][ValidatePattern('^[A-Za-z0-9./:_-]+@sha256:[a-f0-9]{64}$')][string]$NodeImage,
  [Parameter(Mandatory)][string]$RuntimeInputs,
  [Parameter(Mandatory)][ValidatePattern('^[0-9a-fA-F]{64}$')][string]$RuntimeManifestSha256
)
$ErrorActionPreference = 'Stop'
. "$PSScriptRoot/release-tools.ps1"
$output = Get-AriaFreshOutput $OutputDirectory
$config = Get-AriaBuildConfig $ElectronVersion
$inputs = Get-AriaRuntimeInputs $RuntimeInputs $RuntimeManifestSha256
$engine = Invoke-AriaChecked docker @('info','--format','{{.OSType}}')
if ($engine -ne 'linux') { throw 'Docker must be connected to a Linux engine.' }
$snapshot = Copy-AriaSource $output 'linux-amd64' $ElectronVersion $PythonVersion $RuntimeManifestSha256
Set-Content -LiteralPath (Join-Path $output 'node-image.txt') -Value $NodeImage -Encoding ASCII
$runtime = Join-Path $output 'verified-runtime'
Copy-AriaRuntimeInputs $inputs $runtime $RuntimeManifestSha256
$destination = Join-Path $output 'artifacts'
if ($destination.Contains(',')) { throw 'Buildx local output path must not contain a comma.' }
Invoke-AriaChecked docker @('buildx','build','--platform','linux/amd64',
  '--file',(Join-Path $snapshot "$AriaRelative/docker/build/linux.Dockerfile"),
  '--build-arg',"ARIA_NODE_IMAGE=$NodeImage",'--build-arg',"ARIA_APPROVED_ELECTRON=$ElectronVersion",
  '--build-arg',"ARIA_PYTHON_VERSION=$PythonVersion",'--build-context',"runtime=$runtime",'--target','artifacts',
  '--output',"type=local,dest=$destination",$snapshot)
Write-AriaChecksums $destination @("aria_$($config.version)_amd64.deb", "Aria-$($config.version)-linux-x86_64.AppImage")
