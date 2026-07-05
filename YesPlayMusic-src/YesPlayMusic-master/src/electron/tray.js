/* global __static */
import path from 'path';
import {
  app,
  BrowserWindow,
  nativeImage,
  Tray,
  Menu,
  nativeTheme,
  screen,
} from 'electron';
import { isLinux } from '@/utils/platform';

function createMenuTemplate(win) {
  return [
    {
      label: '播放',
      icon: nativeImage.createFromPath(
        path.join(__static, 'img/icons/play.png')
      ),
      click: () => {
        win.webContents.send('play');
      },
      id: 'play',
    },
    {
      label: '暂停',
      icon: nativeImage.createFromPath(
        path.join(__static, 'img/icons/pause.png')
      ),
      click: () => {
        win.webContents.send('play');
      },
      id: 'pause',
      visible: false,
    },
    {
      label: '上一首',
      icon: nativeImage.createFromPath(
        path.join(__static, 'img/icons/left.png')
      ),
      accelerator: 'CmdOrCtrl+Left',
      click: () => {
        win.webContents.send('previous');
      },
    },
    {
      label: '下一首',
      icon: nativeImage.createFromPath(
        path.join(__static, 'img/icons/right.png')
      ),
      accelerator: 'CmdOrCtrl+Right',
      click: () => {
        win.webContents.send('next');
      },
    },
    {
      label: '循环播放',
      icon: nativeImage.createFromPath(
        path.join(__static, 'img/icons/repeat.png')
      ),
      accelerator: 'Alt+R',
      click: () => {
        win.webContents.send('repeat');
      },
    },
    {
      label: '加入喜欢',
      icon: nativeImage.createFromPath(
        path.join(__static, 'img/icons/like.png')
      ),
      accelerator: 'CmdOrCtrl+L',
      click: () => {
        win.webContents.send('like');
      },
      id: 'like',
    },
    {
      label: '取消喜欢',
      icon: nativeImage.createFromPath(
        path.join(__static, 'img/icons/unlike.png')
      ),
      accelerator: 'CmdOrCtrl+L',
      click: () => {
        win.webContents.send('like');
      },
      id: 'unlike',
      visible: false,
    },
    {
      label: '退出',
      icon: nativeImage.createFromPath(
        path.join(__static, 'img/icons/exit.png')
      ),
      accelerator: 'CmdOrCtrl+W',
      click: () => {
        app.exit();
      },
    },
  ];
}

const trayMenuIcons = {
  show:
    '<svg viewBox="0 0 24 24"><path d="M4 6.5A2.5 2.5 0 0 1 6.5 4h11A2.5 2.5 0 0 1 20 6.5v8a2.5 2.5 0 0 1-2.5 2.5H13l-4 3v-3H6.5A2.5 2.5 0 0 1 4 14.5v-8Z"/></svg>',
  play: '<svg viewBox="0 0 24 24"><path d="M8 5v14l11-7L8 5Z"/></svg>',
  pause:
    '<svg viewBox="0 0 24 24"><path d="M8 5h3v14H8V5Zm5 0h3v14h-3V5Z"/></svg>',
  previous:
    '<svg viewBox="0 0 24 24"><path d="M6 5h2v14H6V5Zm3 7 9-7v14l-9-7Z"/></svg>',
  next: '<svg viewBox="0 0 24 24"><path d="M16 5h2v14h-2V5Zm-10 7 9-7v14l-9-7Z"/></svg>',
  repeat:
    '<svg viewBox="0 0 24 24"><path d="M17 2.5 21 6l-4 3.5V7H7a3 3 0 0 0 0 6h1.5v2H7A5 5 0 0 1 7 5h10V2.5Zm0 8.5a5 5 0 0 1 0 10H7v2.5L3 20l4-3.5V19h10a3 3 0 0 0 0-6h-1.5v-2H17Z"/></svg>',
  like:
    '<svg viewBox="0 0 24 24"><path d="M12 21s-7-4.35-9.3-8.6C.75 8.8 2.9 5 6.55 5A5.1 5.1 0 0 1 12 8.1 5.1 5.1 0 0 1 17.45 5c3.65 0 5.8 3.8 3.85 7.4C19 16.65 12 21 12 21Z"/></svg>',
  exit: '<svg viewBox="0 0 24 24"><path d="M10 4H5v16h5v-2H7V6h3V4Zm5.6 4.4L14.2 9.8l1.2 1.2H10v2h5.4l-1.2 1.2 1.4 1.4L19.4 12l-3.8-3.6Z"/></svg>',
};

function escapeHtml(value) {
  return String(value)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function createStyledTrayMenuHtml(actions) {
  const rows = actions
    .map(action => {
      if (action.type === 'separator') return '<hr />';
      return `<button class="value" data-action="${escapeHtml(action.id)}">
        ${trayMenuIcons[action.icon] || ''}
        <span>${escapeHtml(action.label)}</span>
      </button>`;
    })
    .join('');

  return `<!doctype html>
<html>
<head>
  <meta charset="utf-8" />
  <style>
    * { box-sizing: border-box; }
    html, body {
      width: 100%;
      min-height: 100%;
      margin: 0;
      background: transparent;
      overflow: hidden;
      font-family: Barlow, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", "Microsoft YaHei", sans-serif;
      -webkit-font-smoothing: antialiased;
    }
    .input {
      display: flex;
      flex-direction: column;
      width: 218px;
      background-color: #0D1117;
      justify-content: center;
      border: 1px solid rgba(125, 133, 144, 0.16);
      border-radius: 8px;
      padding: 6px;
      box-shadow: 0 18px 52px rgba(0, 0, 0, 0.34);
    }
    .value {
      background-color: transparent;
      border: none;
      padding: 10px 12px;
      color: white;
      display: flex;
      align-items: center;
      position: relative;
      gap: 8px;
      cursor: default;
      border-radius: 6px;
      font-size: 14px;
      font-weight: 600;
      text-align: left;
      transition: background 180ms ease, color 180ms ease, filter 300ms ease, transform 300ms ease;
    }
    .value:not(:active):hover,
    .value:focus { background-color: #21262C; outline: none; }
    .value:focus,
    .value:active { background-color: #1A1F24; outline: none; }
    .value::before {
      content: "";
      position: absolute;
      top: 5px;
      bottom: 5px;
      left: -6px;
      width: 4px;
      background-color: #2F81F7;
      border-radius: 5px;
      opacity: 0;
      transition: opacity 180ms ease;
    }
    .value:hover::before,
    .value:focus::before,
    .value:active::before { opacity: 1; }
    .value svg {
      width: 15px;
      height: 15px;
      flex: 0 0 15px;
      fill: #7D8590;
      transition: fill 180ms ease;
    }
    .value:hover svg,
    .value:focus svg,
    .value:active svg { fill: #C9D1D9; }
    .input:hover > .value:not(:hover) {
      filter: blur(1px);
      transform: scale(0.96, 0.96);
    }
    hr {
      width: calc(100% - 20px);
      height: 1px;
      margin: 6px 10px;
      border: none;
      background: rgba(125, 133, 144, 0.18);
    }
  </style>
</head>
<body>
  <div class="input">${rows}</div>
  <script>
    document.addEventListener('click', event => {
      const button = event.target.closest('[data-action]');
      if (!button) return;
      event.preventDefault();
      location.href = 'tray-action://' + button.dataset.action;
    });
  </script>
</body>
</html>`;
}

function createPopupActions(win, isPlaying, isLiked) {
  return [
    {
      id: 'show',
      label: '显示主窗口',
      icon: 'show',
      click: () => {
        if (win.isMinimized()) win.restore();
        win.show();
        win.focus();
      },
    },
    { type: 'separator' },
    {
      id: isPlaying ? 'pause' : 'play',
      label: isPlaying ? '暂停' : '播放',
      icon: isPlaying ? 'pause' : 'play',
      click: () => win.webContents.send('play'),
    },
    {
      id: 'previous',
      label: '上一首',
      icon: 'previous',
      click: () => win.webContents.send('previous'),
    },
    {
      id: 'next',
      label: '下一首',
      icon: 'next',
      click: () => win.webContents.send('next'),
    },
    {
      id: 'repeat',
      label: '循环播放',
      icon: 'repeat',
      click: () => win.webContents.send('repeat'),
    },
    {
      id: isLiked ? 'unlike' : 'like',
      label: isLiked ? '取消喜欢' : '加入喜欢',
      icon: 'like',
      click: () => win.webContents.send('like'),
    },
    { type: 'separator' },
    {
      id: 'exit',
      label: '退出',
      icon: 'exit',
      click: () => app.exit(),
    },
  ];
}

class YPMTrayLinuxImpl {
  constructor(tray, win, emitter, store) {
    this.tray = tray;
    this.win = win;
    this.emitter = emitter;
    this.store = store;
    this.template = undefined;
    this.initTemplate();
    this.contextMenu = Menu.buildFromTemplate(this.template);

    this.tray.setContextMenu(this.contextMenu);
    this.handleEvents();
  }

  initTemplate() {
    this.template = [
      {
        label: '显示主窗口',
        click: () => {
          this.win.show();
        },
      },
      {
        type: 'separator',
      },
    ].concat(createMenuTemplate(this.win));
  }

  handleEvents() {
    this.tray.on('click', () => {
      this.win.show();
    });

    this.emitter.on('updateTooltip', title => this.tray.setToolTip(title));
    this.emitter.on('updatePlayState', isPlaying => {
      this.contextMenu.getMenuItemById('play').visible = !isPlaying;
      this.contextMenu.getMenuItemById('pause').visible = isPlaying;
      this.tray.setContextMenu(this.contextMenu);
    });
    this.emitter.on('updateLikeState', isLiked => {
      this.contextMenu.getMenuItemById('like').visible = !isLiked;
      this.contextMenu.getMenuItemById('unlike').visible = isLiked;
      this.tray.setContextMenu(this.contextMenu);
    });
    this.emitter.on('updateIcon', () => {
      this.updateIcon();
    });
  }

  updateIcon() {
    let trayIconSetting = this.store.get('settings.trayIconTheme') || 'auto';
    let iconTheme;
    if (trayIconSetting === 'auto') {
      iconTheme = nativeTheme.shouldUseDarkColors ? 'light' : 'dark';
    } else {
      iconTheme = trayIconSetting;
    }

    let icon = nativeImage
      .createFromPath(path.join(__static, `img/icons/menu-${iconTheme}@88.png`))
      .resize({
        height: 20,
        width: 20,
      });

    this.tray.setImage(icon);
  }
}

class YPMTrayWindowsImpl {
  constructor(tray, win, emitter, store) {
    this.tray = tray;
    this.win = win;
    this.emitter = emitter;
    this.store = store;
    this.template = createMenuTemplate(win);
    this.contextMenu = Menu.buildFromTemplate(this.template);

    this.isPlaying = false;
    this.curDisplayPlaying = false;

    this.isLiked = false;
    this.curDisplayLiked = false;

    this.popupWindow = null;
    this.popupActionHandlers = new Map();

    this.handleEvents();
  }

  handleEvents() {
    this.tray.on('click', () => {
      this.win.show();
    });

    this.tray.on('right-click', () => {
      if (this.isPlaying !== this.curDisplayPlaying) {
        this.curDisplayPlaying = this.isPlaying;
        this.contextMenu.getMenuItemById('play').visible = !this.isPlaying;
        this.contextMenu.getMenuItemById('pause').visible = this.isPlaying;
      }

      if (this.isLiked !== this.curDisplayLiked) {
        this.curDisplayLiked = this.isLiked;
        this.contextMenu.getMenuItemById('like').visible = !this.isLiked;
        this.contextMenu.getMenuItemById('unlike').visible = this.isLiked;
      }

      this.showStyledContextMenu();
    });

    this.emitter.on('updateTooltip', title => this.tray.setToolTip(title));
    this.emitter.on(
      'updatePlayState',
      isPlaying => (this.isPlaying = isPlaying)
    );
    this.emitter.on('updateLikeState', isLiked => (this.isLiked = isLiked));
    this.emitter.on('updateIcon', () => {
      this.updateIcon();
    });
  }

  updateIcon() {
    let trayIconSetting = this.store.get('settings.trayIconTheme') || 'auto';
    let iconTheme;
    if (trayIconSetting === 'auto') {
      iconTheme = nativeTheme.shouldUseDarkColors ? 'light' : 'dark';
    } else {
      iconTheme = trayIconSetting;
    }

    let icon = nativeImage
      .createFromPath(path.join(__static, `img/icons/menu-${iconTheme}@88.png`))
      .resize({
        height: 20,
        width: 20,
      });

    this.tray.setImage(icon);
  }

  closeStyledContextMenu() {
    if (this.popupWindow && !this.popupWindow.isDestroyed()) {
      this.popupWindow.close();
    }
    this.popupWindow = null;
    this.popupActionHandlers.clear();
  }

  getPopupBounds(itemCount) {
    const cursor = screen.getCursorScreenPoint();
    const display = screen.getDisplayNearestPoint(cursor);
    const width = 218;
    const height = Math.min(360, itemCount * 42 + 26);
    const margin = 12;
    let x = cursor.x - width + 8;
    let y = cursor.y - height - 8;

    if (x < display.workArea.x + margin) x = display.workArea.x + margin;
    if (y < display.workArea.y + margin) y = cursor.y + 8;
    if (x + width > display.workArea.x + display.workArea.width - margin) {
      x = display.workArea.x + display.workArea.width - width - margin;
    }
    if (y + height > display.workArea.y + display.workArea.height - margin) {
      y = display.workArea.y + display.workArea.height - height - margin;
    }

    return { x: Math.round(x), y: Math.round(y), width, height };
  }

  showStyledContextMenu() {
    try {
      this.closeStyledContextMenu();
      const actions = createPopupActions(this.win, this.isPlaying, this.isLiked);
      const actionableItems = actions.filter(action => action.id);
      this.popupActionHandlers = new Map(
        actionableItems.map(action => [action.id, action.click])
      );

      const bounds = this.getPopupBounds(actions.length);
      this.popupWindow = new BrowserWindow({
        ...bounds,
        frame: false,
        resizable: false,
        movable: false,
        show: false,
        skipTaskbar: true,
        alwaysOnTop: true,
        transparent: true,
        fullscreenable: false,
        webPreferences: {
          nodeIntegration: false,
          contextIsolation: true,
        },
      });

      this.popupWindow.setMenuBarVisibility(false);
      this.popupWindow.once('blur', () => this.closeStyledContextMenu());
      this.popupWindow.webContents.on('will-navigate', (event, url) => {
        if (!url.startsWith('tray-action://')) return;
        event.preventDefault();
        const actionId = decodeURIComponent(url.replace('tray-action://', ''));
        const handler = this.popupActionHandlers.get(actionId);
        this.closeStyledContextMenu();
        if (handler) handler();
      });
      this.popupWindow.loadURL(
        `data:text/html;charset=UTF-8,${encodeURIComponent(
          createStyledTrayMenuHtml(actions)
        )}`
      );
      this.popupWindow.once('ready-to-show', () => {
        if (this.popupWindow && !this.popupWindow.isDestroyed()) {
          this.popupWindow.show();
          this.popupWindow.focus();
        }
      });
      this.popupWindow.on('closed', () => {
        this.popupWindow = null;
        this.popupActionHandlers.clear();
      });
    } catch (error) {
      console.error('[tray] failed to show styled tray menu:', error);
      this.tray.popUpContextMenu(this.contextMenu);
    }
  }
}

export function createTray(win, eventEmitter, store) {
  let trayIconSetting = store.get('settings.trayIconTheme') || 'auto';
  let iconTheme;
  if (trayIconSetting === 'auto') {
    iconTheme = nativeTheme.shouldUseDarkColors ? 'light' : 'dark';
  } else {
    iconTheme = trayIconSetting;
  }

  let icon = nativeImage
    .createFromPath(path.join(__static, `img/icons/menu-${iconTheme}@88.png`))
    .resize({
      height: 20,
      width: 20,
    });

  let tray = new Tray(icon);
  tray.setToolTip('YesPlayMusic');

  return isLinux
    ? new YPMTrayLinuxImpl(tray, win, eventEmitter, store)
    : new YPMTrayWindowsImpl(tray, win, eventEmitter, store);
}
