const text = (value, max = 1024) => typeof value === 'string' && value.length <= max;
const bool = value => typeof value === 'boolean';
const number = value => Number.isFinite(value) && value >= 0 && value <= Number.MAX_SAFE_INTEGER;
const trackId = value => (typeof value === 'number' || typeof value === 'string') && /^\d{1,20}$/.test(String(value));
const artist = value => text(value?.name, 512);

export function isAppRenderer(event, window, origin) {
  if (!window || window.isDestroyed() || event.sender !== window.webContents) return false;
  const frame = event.senderFrame;
  if (!frame || frame.parent !== null) return false;
  try {
    const url = new URL(frame.url);
    return url.origin === origin && url.pathname === '/';
  } catch {
    return false;
  }
}

const appearances = ['auto', 'light', 'dark'];
const settingsFields = {
  appearance: value => appearances.includes(value),
  trayIconTheme: value => appearances.includes(value),
  closeAppOption: value => ['ask', 'exit', 'minimizeToTray'].includes(value),
  showLibraryDefault: bool,
  enableGlobalShortcut: bool,
  enableOsdlyricsSupport: bool,
  linuxEnableCustomTitlebar: bool,
};

export function desktopSettings(input) {
  return Object.fromEntries(Object.entries(settingsFields)
    .filter(([key, valid]) => valid(input?.[key]))
    .map(([key]) => [key, input[key]]));
}

function proxyRules(config) {
  if (!['HTTP', 'HTTPS'].includes(config?.protocol)) return false;
  if (!text(config.server, 253) || !/^(?:[a-z0-9.-]+|\[[0-9a-f:]+\])$/i.test(config.server)) return false;
  const { port } = config;
  if (!(typeof port === 'string' || typeof port === 'number') || !/^\d{1,5}$/.test(String(port))) return false;
  return Number(port) >= 1 && Number(port) <= 65535;
}

function trackDetails(track) {
  return trackId(track?.id) && text(track.name) && number(track.dt) &&
    Array.isArray(track.ar) && track.ar.length <= 50 && track.ar.every(artist);
}

function mediaMetadata(value) {
  return trackId(value?.trackId) && number(value.length) && text(value.title) &&
    text(value.artist, 4096) && text(value.album) && text(value.url) && text(value.artwork?.[0]?.src, 4096);
}

const noArgs = (...args) => args.length === 0;
const checks = {
  'aria-ui-mounted': noArgs, close: noArgs, minimize: noArgs, maximizeOrUnmaximize: noArgs,
  'select-download-directory': noArgs, 'aria-show-warning': message => text(message, 4096),
  settings: value => value && typeof value === 'object' && Object.keys(desktopSettings(value)).length > 0,
  'unblock-music': (sources, track, context) =>
    (sources === null || sources === undefined || text(sources, 512)) && trackDetails(track) &&
    context && [0, 1].includes(context.searchMode) &&
    (context.enableFlac === null || bool(context.enableFlac)) &&
    [context.proxyUri, context.config?.['joox:cookie'], context.config?.['qq:cookie']]
      .every(value => value == null || text(value, 8192)),
  playDiscordPresence: value => trackDetails(value) && text(value.al?.name) && text(value.al.picUrl, 4096),
  pauseDiscordPresence: value => trackDetails(value) && text(value.al?.name) && text(value.al.picUrl, 4096),
  setProxy: proxyRules, removeProxy: noArgs,
  switchGlobalShortcutStatusTemporary: status => ['enable', 'disable'].includes(status),
  updateShortcut: value => text(value?.id, 64) && ['shortcut', 'globalShortcut'].includes(value.type) &&
    text(value.shortcut, 128) && /^[\w+ =~\[\];',.\/-]*$/.test(value.shortcut),
  restoreDefaultShortcuts: noArgs,
  updateTrayTooltip: text, updateTrayPlayState: bool, updateTrayLikeState: bool, updateTrayIcon: noArgs,
  player: value => bool(value?.playing) && bool(value.likedCurrentTrack),
  metadata: mediaMetadata, playerCurrentTrackTime: number, seeked: number,
  switchRepeatMode: value => ['off', 'on', 'one'].includes(value), switchShuffle: bool,
  'save-osd-lyrics': value => text(value?.track?.name) && Array.isArray(value.track.ar) &&
    value.track.ar.length <= 50 && value.track.ar.every(artist) &&
    typeof value.lyrics === 'string' && Buffer.byteLength(value.lyrics, 'utf8') <= 1024 * 1024,
};

export function authorizeIpc(window, origin, channel, event, args) {
  return Object.prototype.hasOwnProperty.call(checks, channel) &&
    isAppRenderer(event, window, origin) && Boolean(checks[channel](...args));
}

export function guardIpc(ipc, window, origin) {
  const cleanup = [];
  window.once('closed', () => cleanup.forEach(remove => remove()));
  return {
    on(channel, callback) {
      const listener = (event, ...args) => {
        if (authorizeIpc(window, origin, channel, event, args)) callback(event, ...args);
      };
      ipc.on(channel, listener);
      cleanup.push(() => ipc.removeListener(channel, listener));
    },
    handle(channel, callback) {
      ipc.handle(channel, (event, ...args) => {
        if (!authorizeIpc(window, origin, channel, event, args)) throw new Error('Rejected desktop request');
        return callback(event, ...args);
      });
      cleanup.push(() => ipc.removeHandler(channel));
    },
  };
}
