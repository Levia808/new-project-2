'use strict';

console.error('This in-place build path is disabled because it can reuse or recursively clear an existing staging/output directory. Use scripts/build-linux.ps1 or scripts/build-windows.ps1 with a new absolute OutputDirectory outside the repository.');
process.exitCode = 2;
