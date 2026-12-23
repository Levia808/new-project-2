[CmdletBinding(SupportsShouldProcess, ConfirmImpact = 'Medium')]
param([ValidateSet('Inference','Secrets')][string]$Endpoint = 'Inference')

$ErrorActionPreference = 'Stop'
if (-not $env:LOCALAPPDATA) { throw 'LOCALAPPDATA is not set.' }
$local = Get-Item -LiteralPath $env:LOCALAPPDATA -Force
if ($Endpoint -eq 'Secrets') {
  $parent = $local
  $leaf = 'docker-secrets-engine'
  $required = 'engine.sock'
  $known = @($required)
} else {
  $parent = Get-Item -LiteralPath (Join-Path $local.FullName 'Docker') -Force
  $leaf = 'run'
  $required = 'dockerInference'
  $known = $required,'dockerEthernetVfkit','userAnalyticsOtlpHttp.sock'
}
$run = Get-Item -LiteralPath (Join-Path $parent.FullName $leaf) -Force
foreach ($directory in @($local, $parent, $run)) {
  if (-not $directory.PSIsContainer -or ($directory.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
    throw "Expected a real directory, not a link: $($directory.FullName)"
  }
}
$sockets = @(Get-ChildItem -LiteralPath $run.FullName -Force)
if ($required -notin $sockets.Name) { throw "The reported socket $required was not found." }
foreach ($socket in $sockets) {
  if ($socket.Name -notin $known -or $socket.PSIsContainer -or $socket.Length -ne 0 -or
      -not ($socket.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
    throw "Unexpected entry in runtime directory; review before recovery: $($socket.Name)"
  }
}
$service = Get-Service -Name 'com.docker.service' -ErrorAction SilentlyContinue
$processes = @(Get-Process -Name 'Docker Desktop','com.docker.*','dockerd','vpnkit' -ErrorAction SilentlyContinue)
if ($processes.Count -or ($service -and $service.Status -ne 'Stopped')) {
  throw 'Docker components are still active. Exit safely and verify no work is running before retrying.'
}
$backupName = $leaf + '.backup-' + (Get-Date).ToUniversalTime().ToString('yyyyMMdd-HHmmss-fffZ')
$backup = Join-Path $parent.FullName $backupName
if (Test-Path -LiteralPath $backup) { throw "Backup already exists: $backup" }
if ($PSCmdlet.ShouldProcess($run.FullName, "Rename without deleting to $backup")) {
  Rename-Item -LiteralPath $run.FullName -NewName $backupName -ErrorAction Stop
  Get-Item -LiteralPath $backup | Select-Object -ExpandProperty FullName
}

