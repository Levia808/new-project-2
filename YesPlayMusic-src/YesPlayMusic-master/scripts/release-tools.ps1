# Shared checks for operator-initiated, non-publishing builds.
$AriaProject = Split-Path -Parent $PSScriptRoot
$AriaRepo = Split-Path -Parent (Split-Path -Parent $AriaProject)
$AriaRelative = 'YesPlayMusic-src/YesPlayMusic-master'
$AriaBackendFiles = @('main.py','qa_path_guard.py','music_api.py','music_downloader.py','qr_login.py','requirements.txt','LICENSE',
  'templates/index.html','tools/v1_20260623_auto_cookie_login.py','tools/parse_self_check.py','tools/allow-python-outbound.ps1')

function Assert-AriaNoReparsePoints([string]$Path) {
  $item = Get-Item -LiteralPath $Path -Force
  if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Build input is a reparse point: $Path" }
  if (-not $item.PSIsContainer) { return }
  $pending = [Collections.Generic.Stack[string]]::new()
  $pending.Push($item.FullName)
  while ($pending.Count) {
    $directory = $pending.Pop()
    foreach ($child in (Get-ChildItem -LiteralPath $directory -Force)) {
      if ($child.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Build input contains a reparse point: $($child.FullName)" }
      if ($child.PSIsContainer) { $pending.Push($child.FullName) }
    }
  }
}

function Invoke-AriaChecked([string]$Program, [string[]]$Arguments) {
  & $Program @Arguments
  if ($LASTEXITCODE -ne 0) { throw "$Program exited with code $LASTEXITCODE." }
}

function Get-AriaBuildConfig([string]$ElectronVersion) {
  $manifest = Get-Content -LiteralPath (Join-Path $AriaProject 'package.json') -Raw | ConvertFrom-Json
  # npm lockfile v2/v3 uses an empty project key, which PowerShell 5 cannot deserialize.
  $locked = Invoke-AriaChecked node @('-p',"require(process.argv[1]).packages?.['node_modules/electron']?.version || ''",(Join-Path $AriaProject 'package-lock.json'))
  $requested = $manifest.dependencies.electron
  if (-not $requested) { $requested = $manifest.devDependencies.electron }
  if ($requested -cne $ElectronVersion -or $locked -cne $ElectronVersion) {
    throw "package.json and package-lock.json must both pin approved Electron $ElectronVersion; found '$requested' / '$locked'. No dependencies were changed."
  }
  if ($ElectronVersion -match '^13\.') { throw 'Electron 13 is for the isolated renderer fixture only, not installers.' }
  return $manifest
}

function Get-AriaFreshOutput([string]$Path) {
  if (-not [IO.Path]::IsPathRooted($Path)) { throw 'Specify an absolute output directory with an existing parent.' }
  $leaf = Split-Path -Leaf $Path
  if (-not $leaf -or $leaf -in '.', '..') { throw 'Specify a new output directory with a normal leaf name.' }
  $parent = Get-Item -LiteralPath (Split-Path -Parent $Path)
  if (-not $parent.PSIsContainer) { throw 'Output parent is not a directory.' }
  $full = Join-Path $parent.FullName $leaf
  if (Test-Path -LiteralPath $full) { throw "Output already exists; choose a fresh path: $full" }
  foreach ($name in 'Netease_url-main','YesPlayMusic-src','.git') {
    $restricted = Join-Path $AriaRepo $name
    if ($full -ieq $restricted -or $full.StartsWith($restricted + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase)) {
      throw 'Output cannot be inside the Aria input source trees or Git metadata.'
    }
  }
  return $full
}

function Get-AriaRuntimeInputs([string]$Directory, [string]$ManifestSha256) {
  $root = Get-Item -LiteralPath $Directory
  if (-not $root.PSIsContainer) { throw 'Runtime inputs must be a directory.' }
  $manifest = Get-Item -LiteralPath (Join-Path $root.FullName 'SHA256SUMS')
  if ((Get-FileHash -LiteralPath $manifest.FullName -Algorithm SHA256).Hash -ine $ManifestSha256) {
    throw 'Runtime SHA256SUMS identity mismatch.'
  }
  $files = @{}
  foreach ($line in (Get-Content -LiteralPath $manifest.FullName)) {
    if ($line -notmatch '^([0-9a-fA-F]{64}) [ *](python\.tar\.gz|wheels/[A-Za-z0-9_.+\-]+\.whl)$') {
      throw 'Runtime SHA256SUMS must list only python.tar.gz and relative wheels/*.whl entries.'
    }
    $hash = $Matches[1]; $name = $Matches[2]
    if ($files.ContainsKey($name)) { throw "Duplicate runtime input: $name" }
    $file = Get-Item -LiteralPath (Join-Path $root.FullName $name)
    if ($file.PSIsContainer -or ($file.Attributes -band [IO.FileAttributes]::ReparsePoint) -or
        (Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash -ine $hash) {
      throw "Invalid runtime input or hash mismatch: $name"
    }
    $files[$name] = @{ Path = $file.FullName; Sha256 = $hash }
  }
  if (-not $files.ContainsKey('python.tar.gz') -or $files.Count -lt 2) { throw 'Runtime manifest needs Python and a wheelhouse.' }
  return $files
}

function Copy-AriaRuntimeInputs($Files, [string]$Destination, [string]$ManifestSha256) {
  $null = New-Item -ItemType Directory -Path (Join-Path $Destination 'wheels')
  $sums = foreach ($name in ($Files.Keys | Sort-Object)) {
    $file = $Files[$name]
    $target = Join-Path $Destination $name
    Copy-Item -LiteralPath $file.Path -Destination $target
    if ((Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash -ine $file.Sha256) { throw "Input changed during copy: $name" }
    '{0}  {1}' -f $file.Sha256.ToLowerInvariant(), $name
  }
  Set-Content -LiteralPath (Join-Path $Destination 'SHA256SUMS') -Value $sums -Encoding ASCII
  Set-Content -LiteralPath (Join-Path $Destination 'upstream-manifest.sha256') -Value $ManifestSha256.ToLowerInvariant() -Encoding ASCII
}

function Copy-AriaBackend([string]$Source, [string]$Destination) {
  foreach ($name in $AriaBackendFiles) {
    $sourceFile = Join-Path $Source $name
    Assert-AriaNoReparsePoints $sourceFile
    $target = Join-Path $Destination $name
    $null = New-Item -ItemType Directory -Path (Split-Path -Parent $target) -Force
    Copy-Item -LiteralPath $sourceFile -Destination $target
  }
}

function Copy-AriaSource([string]$Output, [string]$Platform, [string]$ElectronVersion, [string]$PythonVersion, [string]$RuntimeManifestSha256) {
  $snapshot = Join-Path $Output 'source'
  $project = Join-Path $snapshot $AriaRelative
  $backend = Join-Path $snapshot 'Netease_url-main'
  $null = New-Item -ItemType Directory -Path @($project, $backend)
  foreach ($name in @('src','public','build/icons','docker/build','package.json','package-lock.json','babel.config.js','vue.config.js','LICENSE',
    'scripts/check-package-inputs.cjs','scripts/legacy-build-disabled.cjs','scripts/build-wsl-linux.sh','scripts/patch-netease-api-proxy.cjs','tests/netease-api-proxy.test.cjs',
    'tests/v90_20261205_phase2_behavior_check.js','tests/desktop-ipc.test.js','tests/packaged-backend.test.js','tests/local-api-trust.test.js','tests/packaging/test_phase6_qa_isolation.cjs','tests/packaging/test_phase6_cache_migration.cjs',
    'tests/packaging/staged-backend-smoke.py','tests/packaging/package-inputs.test.cjs')) {
    Assert-AriaNoReparsePoints (Join-Path $AriaProject $name)
    $target = Join-Path $project $name
    $parent = Split-Path -Parent $target
    if (-not (Test-Path -LiteralPath $parent)) { $null = New-Item -ItemType Directory -Path $parent }
    Copy-Item -LiteralPath (Join-Path $AriaProject $name) -Destination $target -Recurse
  }
  Copy-AriaBackend (Join-Path $AriaRepo 'Netease_url-main') $backend
  $files = Get-ChildItem -LiteralPath $snapshot -File -Recurse -Force | Sort-Object FullName
  $sums = foreach ($file in $files) {
    $name = $file.FullName.Substring($snapshot.Length + 1).Replace('\','/')
    '{0}  {1}' -f (Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash.ToLowerInvariant(), $name
  }
  $sourceId = Join-Path $Output 'SOURCE-SHA256SUMS.txt'
  [IO.File]::WriteAllText($sourceId, ($sums -join "`n") + "`n", (New-Object Text.UTF8Encoding($false)))
  $manifest = Get-Content -LiteralPath (Join-Path $project 'package.json') -Raw | ConvertFrom-Json
  [ordered]@{
    status = 'Development Build attempt'; platform = $Platform; version = $manifest.version
    electron = $ElectronVersion; python = $PythonVersion
    orchestratorNode = (Invoke-AriaChecked node @('--version')); orchestratorNpm = (Invoke-AriaChecked npm.cmd @('--version'))
    gitHead = (Invoke-AriaChecked git @('-C',$AriaRepo,'rev-parse','HEAD'))
    gitStatus = @(Invoke-AriaChecked git @('-C',$AriaRepo,'status','--porcelain=v1','--untracked-files=all','--',$AriaRelative,'Netease_url-main'))
    sourceManifestSha256 = (Get-FileHash -LiteralPath $sourceId -Algorithm SHA256).Hash.ToLowerInvariant()
    runtimeManifestSha256 = $RuntimeManifestSha256.ToLowerInvariant()
    os = [Environment]::OSVersion.VersionString; startedUtc = [DateTime]::UtcNow.ToString('o')
  } | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath (Join-Path $Output 'build-inputs.json') -Encoding UTF8
  return $snapshot
}

function Write-AriaChecksums([string]$Directory, [string[]]$Names) {
  $hashes = foreach ($name in $Names) {
    $file = Get-Item -LiteralPath (Join-Path $Directory $name)
    if ($file.PSIsContainer -or $file.Length -le 0) { throw "Missing or empty artifact: $name" }
    '{0}  {1}' -f (Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash.ToLowerInvariant(), $name
  }
  Set-Content -LiteralPath (Join-Path $Directory 'SHA256SUMS.txt') -Value $hashes -Encoding ASCII
}
