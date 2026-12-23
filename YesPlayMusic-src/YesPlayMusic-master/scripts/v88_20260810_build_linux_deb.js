'use strict';

console.error('Legacy custom DEB staging is disabled. It used fixed HOME/build paths and recursive deletion. Use scripts/build-linux.ps1 to build DEB and AppImage in a new isolated output directory.');
process.exitCode = 2;
