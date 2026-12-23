[CmdletBinding()]
param(
  [Parameter(Mandatory)][string]$Installer,
  [Parameter(Mandatory)][ValidatePattern('^[0-9a-fA-F]{64}$')][string]$Sha256,
  [Parameter(Mandatory)][switch]$DisposableWindowsVm
)
$ErrorActionPreference = 'Stop'
if (-not $DisposableWindowsVm -or -not [Environment]::UserInteractive -or -not [Environment]::Is64BitOperatingSystem) {
  throw 'Run only in a disposable interactive Windows x64 VM.'
}
$file = Get-Item -LiteralPath $Installer
if ($file.Extension -ne '.exe' -or $file.PSIsContainer) { throw 'Specify the actual NSIS installer.' }
if ((Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash -ne $Sha256) { throw 'Installer identity mismatch.' }
if ((Get-Process -Name aria -ErrorAction SilentlyContinue) -or
    (Test-Path -LiteralPath (Join-Path $env:APPDATA Aria)) -or
    (Test-Path -LiteralPath (Join-Path $env:ProgramFiles Aria))) {
  throw 'An existing Aria session, profile or installation was found. Restore the blank VM snapshot.'
}
$target = Join-Path $env:ProgramFiles ('Aria test ' + [Guid]::NewGuid().ToString('N'))
$report = [ordered]@{ installer = $file.Name; sha256 = $Sha256.ToLowerInvariant(); signature = (Get-AuthenticodeSignature -LiteralPath $file.FullName).Status.ToString();
  os = [Environment]::OSVersion.VersionString; installPath = $target; deployment = 'NOT RUN'; window = 'NOT RUN';
  audio = 'NOT RUN'; upgrade = 'NOT RUN'; uninstall = 'NOT RUN' }
$process = $null
try {
  # NSIS expects /D= at the end, without quotes even when it contains spaces.
  $result = Start-Process -FilePath $file.FullName -ArgumentList "/S /D=$target" -Wait -PassThru -WindowStyle Hidden
  $exe = Join-Path $target 'Aria.exe'
  $verified = $result.ExitCode -eq 0 -and (Test-Path -LiteralPath $exe -PathType Leaf)
  if (-not $verified) { $report.deployment = 'FAIL'; throw "Silent installation failed: $($result.ExitCode)." }
  $report.deployment = 'PASS'
  # This is the explicitly requested interactive application test on a disposable VM.
  $process = Start-Process -FilePath $exe -PassThru
  $ready = $false
  $deadline = [DateTime]::UtcNow.AddSeconds(30)
  do {
    $process.Refresh()
    if ($process.HasExited) { break }
    if ($process.MainWindowHandle -ne [IntPtr]::Zero) { $ready = $true; break }
    Start-Sleep -Milliseconds 250
  } until ([DateTime]::UtcNow -ge $deadline)
  if (-not $ready) { $report.window = 'FAIL'; throw 'No interactive main window was found.' }
  $report.window = 'PASS'
} finally {
  # Keep the verified installation available for audio, upgrade, and uninstall steps.
  $report | ConvertTo-Json -Depth 4
}
