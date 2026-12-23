'use strict';

const fs = require('fs');
const path = require('path');
const os = require('os');
const crypto = require('crypto');
const { spawnSync } = require('child_process');

const BACKEND_FILES = new Set([
  'main.py', 'qa_path_guard.py', 'music_api.py', 'music_downloader.py',
  'qr_login.py', 'requirements.txt', 'LICENSE',
  'templates/index.html',
  'tools/v1_20260623_auto_cookie_login.py',
  'tools/parse_self_check.py',
  'tools/allow-python-outbound.ps1',
]);
const APP_FILES = new Set([
  'background.js', 'background.js.LICENSE.txt', 'preload.js', 'preload.js.LICENSE.txt', 'favicon.ico',
  'index.html', 'manifest.json', 'robots.txt', 'service-worker.js',
  '_redirects', 'package.json', 'LICENSE',
]);
const APP_DIRS = new Set(['css', 'fonts', 'img', 'js', 'node_modules']);
const FORBIDDEN_BASENAMES = new Set([
  'cookie.txt', 'member_config.json', 'download_history.json',
  'music_api.log', 'server.log', '.env', '.env.local', '.env.production',
  'cookies', 'login data', 'web data', 'history', 'indexeddb',
  'local storage', 'session storage', 'preferences', 'secure preferences', 'session-data',
  'cache', 'code cache', 'gpucache', 'network persistent state', 'token.txt', 'play_history.json',
]);
const FORBIDDEN_DIRS = new Set(['downloads', 'logs', 'aria-qa', 'electron-user-data', 'electron-session-data', '.codex-aria-user-data-test']);

const APP_PATTERNS = [...APP_FILES, '*.js', '*.js.LICENSE.txt', ...[...APP_DIRS].map(dir => `${dir}/**/*`)];
const BACKEND_PATTERNS = [...BACKEND_FILES, '.venv/**/*'];
const REQUIRED_APP = new Set(['background.js', 'preload.js', 'index.html', 'package.json']);
const MARKER = '.aria-package-build';

function appNameAllowed(name) {
  return APP_DIRS.has(name.split('/')[0]) || APP_FILES.has(name) || /^[\w.-]+\.js(?:\.LICENSE\.txt)?$/.test(name);
}

function backendNameAllowed(name) {
  return BACKEND_FILES.has(name) || [...BACKEND_FILES].some(file => file.startsWith(name + '/')) ||
    name === '.venv' || name.startsWith('.venv/');
}

function fail(message) {
  throw new Error(`Package input security check failed: ${message}`);
}

function isWithin(root, candidate) {
  const relative = path.relative(root, candidate);
  return relative === '' || (!relative.startsWith(`..${path.sep}`) && relative !== '..' && !path.isAbsolute(relative));
}

function canonicalDirectory(input, label) {
  const absolute = path.resolve(input);
  let current = path.parse(absolute).root;
  const parts = absolute.slice(current.length).split(path.sep).filter(Boolean);
  for (const part of parts) {
    current = path.join(current, part);
    let info;
    try { info = fs.lstatSync(current); } catch { fail(`${label} path does not exist`); }
    if (info.isSymbolicLink()) fail(`${label} contains a symbolic link or reparse point`);
  }
  const real = fs.realpathSync.native(absolute);
  const info = fs.statSync(real);
  if (!info.isDirectory()) fail(`${label} is not a directory`);
  return real;
}

function assertRegularOrDirectory(entryPath, root, relative) {
  const info = fs.lstatSync(entryPath);
  if (info.isSymbolicLink()) fail(`symbolic link/reparse point at ${relative}`);
  if (info.isFile() && info.nlink !== 1) fail(`hard-linked file at ${relative}`);
  if (!info.isFile() && !info.isDirectory()) fail(`non-regular filesystem object at ${relative}`);
  const real = fs.realpathSync.native(entryPath);
  if (!isWithin(root, real)) fail(`path escapes approved root at ${relative}`);
  return info;
}

function pathIsForbidden(relative) {
  const parts = relative.split(/[\\/]+/).filter(Boolean);
  if (parts.includes('..') || /[\x00-\x1f:]/.test(relative)) return true;
  for (const part of parts) {
    const lower = part.toLowerCase();
    if (FORBIDDEN_BASENAMES.has(lower) || FORBIDDEN_DIRS.has(lower)) return true;
    if (/^\.env(?:\.|$)/i.test(part)) return true;
    if (/\.(?:log|pid|sqlite|sqlite3|db|ldb|jsonl)$/i.test(part)) return true;
  }
  for (let i = 0; i < parts.length - 1; i += 1) {
    if (parts[i].toLowerCase() === 'runtime' && parts[i + 1].toLowerCase() === 'config') return true;
  }
  return false;
}

function walk(root, visitor, runtimeRoot) {
  const visit = (directory, relativeDirectory) => {
    for (const name of fs.readdirSync(directory).sort()) {
      const relative = relativeDirectory ? `${relativeDirectory}/${name}` : name;
      const fullPath = path.join(directory, name);
      if (pathIsForbidden(relative)) fail(`runtime or sensitive state path is not packageable: ${relative}`);
      const record = fs.lstatSync(fullPath);
      if (record.isSymbolicLink() && runtimeRoot && process.platform !== 'win32' && isWithin(runtimeRoot, fullPath)) {
        const target = fs.readlinkSync(fullPath);
        const resolved = fs.realpathSync.native(fullPath);
        if (path.isAbsolute(target) || !isWithin(runtimeRoot, path.resolve(directory, target)) ||
            !isWithin(runtimeRoot, resolved) || pathIsForbidden(path.relative(runtimeRoot, resolved)) || !fs.statSync(resolved).isFile()) {
          fail(`unsafe Python runtime link: ${relative}`);
        }
        visitor(relative, fs.statSync(resolved));
        continue;
      }
      const info = assertRegularOrDirectory(fullPath, root, relative);
      visitor(relative, info);
      if (info.isDirectory()) visit(fullPath, relative);
    }
  };
  visit(root, '');
}

function backendFileHashes(input, label) {
  const root = canonicalDirectory(input, label);
  const hashes = new Map();
  for (const relative of BACKEND_FILES) {
    let current = root;
    for (const [index, part] of relative.split('/').entries()) {
      current = path.join(current, part);
      let info;
      try { info = fs.lstatSync(current); } catch { fail(`${label} is missing ${relative}`); }
      if (info.isSymbolicLink()) fail(`${label} contains a linked backend file: ${relative}`);
      if (index < relative.split('/').length - 1 && !info.isDirectory()) fail(`${label} has an invalid backend path: ${relative}`);
      if (index === relative.split('/').length - 1 && (!info.isFile() || info.nlink !== 1)) fail(`${label} has a non-regular backend file: ${relative}`);
    }
    if (!isWithin(root, fs.realpathSync.native(current))) fail(`${label} path escapes approved root: ${relative}`);
    hashes.set(relative, crypto.createHash('sha256').update(fs.readFileSync(current)).digest('hex'));
  }
  return { root, hashes };
}

function verifyBackendParity(sourceInput, stagedInput) {
  const source = backendFileHashes(sourceInput, 'backend source');
  const staged = backendFileHashes(stagedInput, 'staged backend');
  for (const relative of BACKEND_FILES) {
    if (source.hashes.get(relative) !== staged.hashes.get(relative)) {
      fail(`source/staged backend hash mismatch: ${relative}`);
    }
  }
  return { status: 'PASS', fileCount: BACKEND_FILES.size };
}
function validateBackendTree(input) {
  const root = canonicalDirectory(input, 'backend staging');
  const seen = new Set();
  walk(root, (relative, info) => {
    if (!backendNameAllowed(relative)) fail(`unapproved backend input: ${relative}`);
    if (info.isFile()) seen.add(relative);
  }, path.join(root, '.venv'));
  for (const required of BACKEND_FILES) {
    if (!seen.has(required)) fail(`required backend input missing: ${required}`);
  }
  if (seen.has('.venv/pyvenv.cfg') || !['.venv/bin/python3', '.venv/python.exe'].some(file => seen.has(file))) {
    fail('Python runtime is missing from the approved backend staging tree');
  }
  return { root, fileCount: seen.size };
}

function validateAppBundle(input) {
  const root = canonicalDirectory(input, 'Electron app input');
  const seen = new Set();
  walk(root, (relative, info) => {
    if (!appNameAllowed(relative)) fail(`unapproved Electron app input: ${relative}`);
    if (info.isFile()) seen.add(relative);
  });
  for (const name of REQUIRED_APP) if (!seen.has(name)) fail(`required Electron file missing: ${name}`);
  return { root, fileCount: seen.size };
}

function validatePackagedTree(input) {
  const resources = canonicalDirectory(input, 'Electron resources');
  const backend = path.join(resources, 'Netease_url-main');
  walk(resources, () => {}, path.join(backend, '.venv'));
  if (fs.existsSync(path.join(resources, 'app.asar'))) fail('unexpected ASAR payload');
  validateAppBundle(path.join(resources, 'app'));
  validateBackendTree(backend);
  return { status: 'PASS' };
}

function verifyManifestText(text) {
  const names = text.trim().split(/\r?\n/);
  if (!names[0] || names.some(name => /^[/\\]/.test(name) || pathIsForbidden(name))) {
    fail('invalid or sensitive runtime path in package listing');
  }
  return names;
}

function listing(program, args) {
  const result = spawnSync(program, args, {
    encoding: 'utf8', windowsHide: true, maxBuffer: 64 * 1024 * 1024, timeout: 120000,
    env: { PATH: process.env.PATH || '', SYSTEMROOT: process.env.SYSTEMROOT || '', LANG: 'C.UTF-8' },
  });
  if (result.error || result.status !== 0 || result.stderr?.trim()) {
    fail(`cannot obtain a complete package listing (${result.error?.code || result.status})`);
  }
  return result.stdout;
}

// Read only ELF and SquashFS headers; never invoke the AppImage runtime.
function appImageOffset(file, size) {
  const fd = fs.openSync(file, 'r');
  try {
    const head = Buffer.alloc(64);
    if (fs.readSync(fd, head, 0, 64, 0) !== 64 || !head.subarray(0, 6).equals(Buffer.from([127,69,76,70,2,1])) ||
        !head.subarray(8, 11).equals(Buffer.from([65,73,2]))) fail('expected ELF64 LE Type 2 AppImage');
    const table = head.readBigUInt64LE(40);
    const count = head.readUInt16LE(60);
    if (!count || table < 64n || head.readUInt16LE(58) !== 64) fail('unsupported AppImage section table');
    const offset = table + BigInt(count * 64);
    if (offset + 96n > BigInt(size)) fail('invalid AppImage payload offset');
    const magic = Buffer.alloc(4);
    if (fs.readSync(fd, magic, 0, 4, Number(offset)) !== 4 || magic.toString() !== 'hsqs') fail('missing SquashFS payload');
    return String(offset);
  } finally { fs.closeSync(fd); }
}

function sevenZipList(tool, type, file) {
  const [header, entries, extra] = listing(tool, ['l', '-slt', `-t${type}`, '--', file]).split(/^----------\s*$/m);
  if (!entries || extra || !header.split(/\r?\n/).includes(`Type = ${type}`)) fail('unexpected 7-Zip listing format');
  const records = entries.trim().split(/\r?\n\r?\n/).map(record => {
    const values = Object.fromEntries(record.split(/\r?\n/).map(line => {
      const at = line.indexOf(' = ');
      if (at < 0) fail('invalid 7-Zip record');
      return [line.slice(0, at), line.slice(at + 3)];
    }));
    if (!values.Path || values['Symbolic Link'] || values['Hard Link']) fail('invalid or linked 7-Zip member');
    return values;
  });
  verifyManifestText(records.map(entry => entry.Path).join('\n'));
  return { records, header };
}

function checkAppPaths(names, extension) {
  const backend = new Set();
  const app = new Set();
  for (const name of names) {
    const normalized = '/' + name.replace(/\\/g, '/').replace(/^\.\//, '').replace(/\/$/, '');
    if (/\/resources\/app\.asar(?:\.unpacked)?(?:\/|$)/i.test(normalized)) fail('uninspected ASAR payload');
    const match = normalized.match(/\/resources\/(app|Netease_url-main)\/(.+)$/);
    if (!match) continue;
    const [, kind, relative] = match;
    if (kind === 'app') {
      if (!appNameAllowed(relative)) fail(`unapproved application member: ${relative}`);
      app.add(relative);
    } else {
      if (!backendNameAllowed(relative)) fail(`unapproved backend member: ${relative}`);
      backend.add(relative);
    }
  }
  const python = extension === '.exe' ? '.venv/python.exe' : '.venv/bin/python3';
  if (![...REQUIRED_APP].every(name => app.has(name)) || ![...BACKEND_FILES].every(name => backend.has(name)) ||
      !backend.has(python) || backend.has('.venv/pyvenv.cfg')) fail('missing required app or standalone Python members');
}

function linuxArchivePaths(output, marker) {
  const links = new Map();
  const names = output.trimEnd().split(/\r?\n/).map(line => {
    const i = line.indexOf(marker);
    if (i < 0 || !/^[dl-]/.test(line)) fail('malformed or unsupported Linux archive entry');
    const entry = line.slice(i + marker.length).replace(/^\//, '');
    if (line[0] !== 'l') return entry || '.';
    const [member, target, extra] = entry.split(' -> ');
    if (extra || !member || !target || target.startsWith('/') || target.includes('\\')) fail('invalid archive link');
    const resolved = path.posix.normalize(path.posix.join(path.posix.dirname(member), target));
    const runtime = member.match(/^(.*(?:^|\/)resources\/Netease_url-main\/\.venv\/)/)?.[1];
    const desktopLink = marker === ' squashfs-root' && ['.DirIcon', 'aria.png'].includes(member) && /^(?:usr\/share\/icons\/|aria\.png$)/.test(resolved);
    if (!(runtime && resolved.startsWith(runtime)) && !desktopLink) fail(`unexpected package link: ${member}`);
    links.set(member, resolved);
    return member;
  });
  const indexed = new Set(names.map(name => path.posix.normalize(name).replace(/\/$/, '')));
  for (const [member, target] of links) {
    let next = target;
    const seen = new Set([member]);
    while (links.has(next)) {
      if (seen.has(next)) fail(`cyclic archive link: ${member}`);
      seen.add(next);
      next = links.get(next);
    }
    if (!indexed.has(next) || pathIsForbidden(next)) fail(`missing or forbidden archive link target: ${member}`);
  }
  return names;
}

function verifyArtifact(artifact) {
  const file = path.resolve(artifact);
  canonicalDirectory(path.dirname(file), 'artifact parent');
  const info = fs.lstatSync(file);
  if (!info.isFile() || info.nlink !== 1) fail('artifact is not a regular, non-linked file');
  const extension = path.extname(file).toLowerCase();
  let names;
  if (extension === '.deb') {
    names = linuxArchivePaths(listing('dpkg-deb', ['--contents', file]), ' ./');
  } else if (extension === '.appimage') {
    names = linuxArchivePaths(listing('unsquashfs', ['-ll', '-no-progress', '-o', appImageOffset(file, info.size), file]), ' squashfs-root');
  } else if (extension === '.exe') {
    const tool = process.env.ARIA_7ZIP || path.join(process.env.ProgramFiles || 'C:\Program Files', '7-Zip', '7z.exe');
    const outer = sevenZipList(tool, 'Nsis', file);
    const payloads = outer.records.filter(entry => /\.7z$/i.test(entry.Path));
    if (payloads.length !== 1 || payloads[0].Path.replace(/\\/g, '/') !== '$PLUGINSDIR/app-64.7z' || payloads[0].Method !== 'Copy') {
      fail('expected one uncompressed embedded x64 NSIS application payload');
    }
    const inner = sevenZipList(tool, '7z', file);
    const size = /^Physical Size = (\d+)\s*$/m.exec(inner.header)?.[1];
    const offset = /^Offset = (\d+)\s*$/m.exec(inner.header)?.[1];
    if (!size || size !== payloads[0].Size || !offset || Number(offset) + Number(size) > info.size) {
      fail('embedded NSIS payload identity is ambiguous');
    }
    names = inner.records.map(entry => entry.Path);
  } else {
    fail('unsupported installer format');
  }
  verifyManifestText(names.join('\n'));
  checkAppPaths(names, extension);
  return names.length;
}


function cleanupOwnedTemp(root, prefix) {
  const absolute = path.resolve(root);
  const base = path.resolve(os.tmpdir());
  const marker = path.join(absolute, '.aria-owned-test-temp');
  if (!path.basename(absolute).startsWith(prefix) || !isWithin(base, absolute) || absolute === base) {
    fail('refusing to clean a test directory outside its unique temp root');
  }
  const rootInfo = fs.lstatSync(absolute);
  const markerInfo = fs.lstatSync(marker);
  if (rootInfo.isSymbolicLink() || !rootInfo.isDirectory() || markerInfo.isSymbolicLink() || !markerInfo.isFile() || fs.readFileSync(marker, 'utf8') !== path.basename(absolute)) {
    fail('refusing to clean a test directory without its ownership marker');
  }
  fs.rmSync(absolute, { recursive: true, force: false });
}

function selfTest() {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'aria-package-input-test-'));
  fs.writeFileSync(path.join(root, '.aria-owned-test-temp'), path.basename(root), { flag: 'wx' });
  try {
    const app = path.join(root, 'app');
    const backend = path.join(root, 'backend');
    const write = (base, relative) => {
      const target = path.join(base, relative);
      fs.mkdirSync(path.dirname(target), { recursive: true });
      fs.writeFileSync(target, 'synthetic fixture\n', { flag: 'wx' });
    };
    for (const name of APP_FILES) write(app, name);
    for (const name of ['css/app.css', 'js/app.js', 'img/icon.png', 'node_modules/example/index.js']) write(app, name);
    for (const name of BACKEND_FILES) write(backend, name);
    write(backend, '.venv/bin/python3');
    validateAppBundle(app);
    validateBackendTree(backend);
    fs.writeFileSync(path.join(app, 'cookie.txt'), 'synthetic-only\n');
    let rejected = false;
    try { validateAppBundle(app); } catch (error) { rejected = /sensitive state path|unapproved (?:Electron app|backend) input/.test(error.message); }
    if (!rejected) fail('synthetic sensitive-file fixture was not rejected');
    let manifestRejected = false;
    try { verifyManifestText('resources/Netease_url-main/runtime/config/cookie.txt'); } catch { manifestRejected = true; }
    if (!manifestRejected) fail('synthetic package-list fixture was not rejected');
    write(backend, 'runtime/config/member_config.json');
    let backendRejected = false;
    try { validateBackendTree(backend); } catch { backendRejected = true; }
    if (!backendRejected) fail('synthetic backend state fixture was not rejected');
    const packaged = path.join(root, 'packaged');
    const resources = path.join(packaged, 'resources');
    const appOut = path.join(resources, 'app');
    const backendOut = path.join(resources, 'Netease_url-main');
    for (const name of APP_FILES) write(appOut, name);
    for (const name of ['css/app.css', 'js/app.js', 'img/icon.png', 'node_modules/example/index.js']) write(appOut, name);
    for (const name of BACKEND_FILES) write(backendOut, name);
    write(backendOut, '.venv/bin/python3');
    validatePackagedTree(resources);
    write(backendOut, 'runtime/config/download_history.json');
    let packageTreeRejected = false;
    try { validatePackagedTree(resources); } catch { packageTreeRejected = true; }
    if (!packageTreeRejected) fail('synthetic packaged runtime-state fixture was not rejected');
    process.stdout.write('PASS: allowlisted inputs accepted; synthetic state rejected in backend, package tree, and package-list checks.\n');
  } finally {
    cleanupOwnedTemp(root, 'aria-package-input-test-');
  }
}

function checkBuildRoot(input) {
  const root = canonicalDirectory(input, 'fresh packaging project');
  const file = path.join(root, MARKER);
  const info = assertRegularOrDirectory(file, root, MARKER);
  if (!info.isFile() || info.size > 500 || fs.readFileSync(file, 'utf8').trim() !== 'aria-package-build-v1') {
    fail('missing fresh staging ownership marker');
  }
  for (let dir = root; ; dir = path.dirname(dir)) {
    if (fs.existsSync(path.join(dir, '.git'))) fail('packaging inside a Git worktree is prohibited');
    if (dir === path.dirname(dir)) break;
  }
  return root;
}

function preflight(input) {
  const root = checkBuildRoot(input);
  const source = path.join(root, 'Netease_url-main');
  const staged = path.join(root, 'build', 'netease-url-backend', 'Netease_url-main');
  const result = validateBackendTree(staged);
  const parity = verifyBackendParity(source, staged);
  return { ...result, sourceParity: parity.status };
}

async function beforePack(context) {
  const root = checkBuildRoot(context.packager.projectDir);
  const app = canonicalDirectory(context.packager.info.appDir, 'Electron application input');
  if (app !== path.join(root, 'dist_electron', 'bundled')) fail('unexpected Electron input directory');
  preflight(root);
  validateAppBundle(app);
}

async function afterPack(context) {
  const resources = context.packager.getResourcesDir(context.appOutDir);
  validatePackagedTree(resources);
  verifyBackendParity(
    path.join(context.packager.projectDir, 'build/netease-url-backend/Netease_url-main'),
    path.join(resources, 'Netease_url-main'),
  );
}

module.exports = { APP_PATTERNS, BACKEND_PATTERNS, beforePack, afterPack, preflight, validateBackendTree,
  validateAppBundle, validatePackagedTree, verifyManifestText, verifyArtifact, appImageOffset, linuxArchivePaths, verifyBackendParity };

if (require.main === module) {
  const [command, ...args] = process.argv.slice(2);
  try {
    if (command === 'self-test') selfTest();
    else if (command === 'preflight') {
      const root = path.resolve(args[0] || path.join(__dirname, '..'));
      const result = preflight(root);
      process.stdout.write(`PASS: approved backend input tree (${result.fileCount} files; source parity ${result.sourceParity}).\n`);
    } else if (command === 'verify-backend-parity' && args[0] && args[1]) {
      const result = verifyBackendParity(args[0], args[1]);
      process.stdout.write(`PASS: source and staged backend hashes match (${result.fileCount} files).\n`);
    } else if (command === 'verify-artifact' && args[0]) {
      const count = verifyArtifact(args[0]);
      process.stdout.write(`PASS: package listing checked (${count} members): ${path.basename(args[0])}\n`);
    } else if (command === 'verify-list' && args[0]) {
      verifyManifestText(fs.readFileSync(args[0], 'utf8'), path.basename(args[0]));
      process.stdout.write('PASS: package file list contains no known runtime/user state.\n');
    } else {
      fail('usage: check-package-inputs.cjs self-test | preflight [project-root] | verify-backend-parity <source> <staged> | verify-artifact <file> | verify-list <list-file>');
    }
  } catch (error) {
    process.stderr.write(`${error.message}\n`);
    process.exitCode = 1;
  }
}

