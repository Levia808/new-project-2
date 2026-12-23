const { app, BrowserWindow } = require('electron');

function createWindow() {
  const window = new BrowserWindow({ width: 800, height: 600 });
  if (process.env.WEBPACK_DEV_SERVER_URL) {
    window.loadURL(process.env.WEBPACK_DEV_SERVER_URL);
  } else {
    window.loadFile('index.html');
  }
}

app.whenReady().then(createWindow);
