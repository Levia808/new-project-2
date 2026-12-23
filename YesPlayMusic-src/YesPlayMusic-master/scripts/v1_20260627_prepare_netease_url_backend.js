'use strict';

console.error('Legacy recursive backend staging is disabled: it can copy runtime state and erase an existing staging tree. Use scripts/build-linux.ps1 or scripts/build-windows.ps1, which creates a fresh isolated source snapshot from an explicit input list.');
process.exitCode = 2;
