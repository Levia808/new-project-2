const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');

function read(relativePath) {
  return fs.readFileSync(path.join(root, relativePath), 'utf8');
}

function assert(condition, message) {
  if (!condition) throw new Error(message);
}

const settings = read('src/views/settings.vue');
const downloads = read('src/views/downloads.vue');
const neteaseUrlApi = read('src/api/neteaseUrl.js');
const ipcMain = read('src/electron/ipcMain.js');
const backend = read('../../Netease_url-main/main.py');

assert(
  backend.includes("'downloads_dir': str(Path(self.config.downloads_dir).absolute())") &&
    backend.includes('def _download_directory_info(self)') &&
    backend.includes('def _set_download_directory(self, directory: Any)') &&
    backend.includes("self.downloader.download_dir = target") &&
    backend.includes("@app.route('/api/download-directory', methods=['GET', 'POST'])"),
  'backend must expose and apply a runtime download-directory setting'
);

assert(
  backend.includes('downloads_root = api_service.downloads_path.resolve()') &&
    backend.includes('resolved.relative_to(downloads_root)') &&
    backend.includes('api_service._open_path_in_file_manager(resolved, select=True)'),
  'open-folder action must stay guarded by the active backend download root'
);

assert(
  neteaseUrlApi.includes('export async function getDownloadDirectory()') &&
    neteaseUrlApi.includes("return requestJson('/api/download-directory');") &&
    neteaseUrlApi.includes('export async function saveDownloadDirectory(downloadsDir)') &&
    neteaseUrlApi.includes("downloads_dir: downloadsDir") &&
    neteaseUrlApi.includes('export async function openDownloadDirectory()') &&
    neteaseUrlApi.includes("requestJson('/api/download-directory/open'"),
  'frontend API must read and save the backend download directory'
);

assert(
  settings.includes('下载目录') &&
    settings.includes('neteaseUrlDownloadDirectory') &&
    settings.includes('selectNeteaseUrlDownloadDirectory') &&
    settings.includes('saveNeteaseUrlDownloadDirectory') &&
    settings.includes('openNeteaseUrlDownloadDirectory') &&
    settings.includes('refreshNeteaseUrlDownloadDirectory(false)') &&
    settings.includes('getDownloadDirectory') &&
    settings.includes('saveDownloadDirectory') &&
    settings.includes('openDownloadDirectory'),
  'settings download panel must expose directory selection, saving, and refresh'
);

assert(
  ipcMain.includes("ipcMain.handle('select-download-directory'") &&
    ipcMain.includes("properties: ['openDirectory', 'createDirectory']"),
  'Electron main process must provide a folder picker for the settings panel'
);

assert(
  downloads.includes('showDownloadTaskFile') &&
    downloads.includes("show: showDownloadTaskFile") &&
    downloads.includes('openDownloadDirectoryFromPage') &&
    downloads.includes('打开目录'),
  'download page must support both task file reveal and active directory opening'
);

console.log('Download directory settings check passed.');
