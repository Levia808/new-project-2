const childProcess = require('child_process');
const fs = require('fs');
const https = require('https');
const os = require('os');
const path = require('path');

const projectRoot = path.resolve(__dirname, '..');
const packageName = '@unblockneteasemusic/rust-napi-linux-x64-gnu';
const packageVersion = '0.4.0';
const binaryName = 'rust-napi.linux-x64-gnu.node';
const targetDir = path.join(
  projectRoot,
  'node_modules',
  '@unblockneteasemusic',
  'rust-napi'
);
const targetFile = path.join(targetDir, binaryName);
const tarballUrl = `https://registry.npmjs.org/${packageName}/-/rust-napi-linux-x64-gnu-${packageVersion}.tgz`;

function download(url, destination) {
  return new Promise((resolve, reject) => {
    const request = https.get(url, response => {
      if (
        response.statusCode >= 300 &&
        response.statusCode < 400 &&
        response.headers.location
      ) {
        response.resume();
        download(response.headers.location, destination).then(resolve, reject);
        return;
      }

      if (response.statusCode !== 200) {
        response.resume();
        reject(new Error(`Download failed: ${response.statusCode} ${url}`));
        return;
      }

      const file = fs.createWriteStream(destination);
      response.pipe(file);
      file.on('finish', () => file.close(resolve));
      file.on('error', reject);
    });
    request.on('error', reject);
  });
}

async function main() {
  fs.mkdirSync(targetDir, { recursive: true });
  if (fs.existsSync(targetFile)) {
    console.log(`Linux native module already exists: ${targetFile}`);
    return;
  }

  const tmpRoot = fs.mkdtempSync(
    path.join(os.tmpdir(), 'aria-rust-napi-linux-')
  );
  const tarball = path.join(tmpRoot, 'rust-napi-linux-x64-gnu.tgz');
  const extractDir = path.join(tmpRoot, 'package');
  fs.mkdirSync(extractDir, { recursive: true });

  await download(tarballUrl, tarball);
  childProcess.execFileSync('tar', ['-xzf', tarball, '-C', extractDir], {
    stdio: 'inherit',
  });

  const extractedFile = path.join(extractDir, 'package', binaryName);
  if (!fs.existsSync(extractedFile)) {
    throw new Error(`Downloaded package did not contain ${binaryName}`);
  }
  fs.copyFileSync(extractedFile, targetFile);
  console.log(`Prepared Linux native module: ${targetFile}`);
}

main().catch(error => {
  console.error(error.message || error);
  process.exit(1);
});
