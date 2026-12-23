[CmdletBinding()]
param(
  [Parameter(Mandatory)][ValidateSet('windows','deb','appimage','appimage-extract')][string]$Mode,
  [Parameter(Mandatory)][string]$Artifact,
  [Parameter(Mandatory)][ValidatePattern('^[0-9a-fA-F]{64}$')][string]$Sha256,
  [switch]$DisposableWindowsVm
)
$ErrorActionPreference = 'Stop'
. "$PSScriptRoot/release-tools.ps1"
$file = Get-Item -LiteralPath $Artifact
$extension = @{ windows = '.exe'; deb = '.deb'; appimage = '.AppImage'; 'appimage-extract' = '.AppImage' }[$Mode]
if ($file.PSIsContainer -or $file.Length -le 0 -or $file.Extension -ine $extension -or $file.Name -notmatch '^[A-Za-z0-9][A-Za-z0-9_.+\-]*$') {
  throw "Specify a nonempty $extension artifact in the selected test mode."
}
if ((Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash -ine $Sha256) {
  throw 'Artifact SHA-256 mismatch. Installer not executed.'
}
if ($Mode -eq 'windows') {
  if (-not $DisposableWindowsVm) { throw 'Windows installation requires explicit -DisposableWindowsVm on a clean interactive VM.' }
  & "$AriaProject/tests/packaging/windows-install-smoke.ps1" -Installer $file.FullName -Sha256 $Sha256 -DisposableWindowsVm
  return
}
if ($DisposableWindowsVm) { throw '-DisposableWindowsVm applies only to Windows installers.' }
$engine = Invoke-AriaChecked docker @('info','--format','{{.OSType}}')
if ($engine -ne 'linux') { throw 'Docker must be connected to a Linux engine.' }
$previous = @{}
$values = @{ ARIA_FORMAT = $Mode; ARIA_ARTIFACT = $file.Name; ARIA_ARTIFACT_DIR = $file.DirectoryName; ARIA_SHA256 = $Sha256.ToLowerInvariant() }
try {
  foreach ($key in $values.Keys) {
    $previous[$key] = [Environment]::GetEnvironmentVariable($key)
    [Environment]::SetEnvironmentVariable($key, $values[$key])
  }
  $compose = Join-Path $AriaProject 'docker/compose.yaml'
  Invoke-AriaChecked docker @('compose','-f',$compose,'build','installed-x11')
  Invoke-AriaChecked docker @('compose','-f',$compose,'run','--rm','installed-x11')
} finally {
  foreach ($key in $previous.Keys) { [Environment]::SetEnvironmentVariable($key, $previous[$key]) }
}
