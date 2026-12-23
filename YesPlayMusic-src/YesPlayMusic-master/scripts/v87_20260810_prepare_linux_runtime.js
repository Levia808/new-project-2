'use strict';

console.error('Legacy WSL Linux runtime preparation is disabled. It used fixed HOME/build paths and recursive deletion. Use the isolated Docker build runner scripts/build-linux.ps1 with a fresh absolute OutputDirectory.');
process.exitCode = 2;
