[CmdletBinding()]
param(
  [Parameter(Mandatory)][string]$OutputDirectory,
  [Parameter(Mandatory)][string]$RuntimeInputs,
  [Parameter(Mandatory)][ValidatePattern('^[0-9a-fA-F]{64}$')][string]$RuntimeManifestSha256,
  [ValidatePattern('^[a-zA-Z0-9_-]+$')][string]$Distribution = 'Ubuntu',
  [ValidatePattern('^\d+\.\d+\.\d+$')][string]$ElectronVersion = '45.6.1',
  [ValidatePattern('^\d+\.\d+\.\d+$')][string]$PythonVersion = '3.11.18'
)
$ErrorActionPreference = 'Stop'
. "$PSScriptRoot/release-tools.ps1"
$output = Get-AriaFreshOutput $OutputDirectory
$config = Get-AriaBuildConfig $ElectronVersion
$inputs = Get-AriaRuntimeInputs $RuntimeInputs $RuntimeManifestSha256
if ($output -notmatch '^[a-zA-Z]:\\' -or $output -match '[\r\n]') { throw 'Use a normal Windows drive path for exported artifacts.' }
$linuxOutput = '/mnt/' + $output.Substring(0,1).ToLowerInvariant() + '/' + $output.Substring(3).Replace('\','/')
$null = Copy-AriaSource $output 'wsl-linux-amd64' $ElectronVersion $PythonVersion $RuntimeManifestSha256
Copy-AriaRuntimeInputs $inputs (Join-Path $output 'verified-runtime') $RuntimeManifestSha256
$runner = Join-Path $output 'build-wsl-linux.sh'
[IO.File]::WriteAllText($runner, (Get-Content -LiteralPath "$PSScriptRoot/build-wsl-linux.sh" -Raw).Replace("`r`n","`n"), (New-Object Text.UTF8Encoding($false)))
$destination = Join-Path $output 'artifacts'
Invoke-AriaChecked wsl.exe @('-d',$Distribution,'--exec','bash',"$linuxOutput/build-wsl-linux.sh",$linuxOutput,$ElectronVersion,$PythonVersion,$config.version)
Write-AriaChecksums $destination @("aria_$($config.version)_amd64.deb", "Aria-$($config.version)-linux-x86_64.AppImage")
