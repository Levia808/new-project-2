import dbus from 'dbus-next';
import { ipcMain, app } from 'electron';
import { guardIpc } from './ipcPolicy';

export function createMpris(window, origin) {
  const bridge = guardIpc(ipcMain, window, origin);
  const Player = require('mpris-service');
  const renderer = window.webContents;
  let position = 0;
  let sampledAt = process.hrtime.bigint();
  let running = false;
  const getPosition = () => position + (running
    ? Number((process.hrtime.bigint() - sampledAt) / BigInt(1000))
    : 0);
  const anchor = microseconds => {
    position = microseconds;
    sampledAt = process.hrtime.bigint();
  };

  const player = Player({
    name: 'aria',
    identity: 'Aria',
  });

  player.getPosition = getPosition;

  player.on('next', () => renderer.send('next'));
  player.on('previous', () => renderer.send('previous'));
  player.on('playpause', () => renderer.send('play'));
  player.on('play', () => renderer.send('play', true));
  player.on('pause', () => renderer.send('play', false));
  player.on('quit', () => app.exit());
  player.on('position', ({ trackId, position }) => {
    const metadata = player.metadata;
    if (trackId !== metadata?.['mpris:trackid'] || !Number.isFinite(position)) return;
    if (position < 0 || position > metadata['mpris:length']) return;
    renderer.send('setPosition', position / 1000000);
  });
  player.on('loopStatus', () => renderer.send('repeat'));
  player.on('shuffle', () => renderer.send('shuffle'));

  bridge.on('player', (e, { playing }) => {
    if (e.sender !== renderer) return;
    if (playing !== running) anchor(getPosition());
    running = playing;
    player.playbackStatus = playing
      ? Player.PLAYBACK_STATUS_PLAYING
      : Player.PLAYBACK_STATUS_PAUSED;
  });

  bridge.on('metadata', (e, metadata) => {
    // 更新 Mpris 状态前将位置设为0, 否则 OSDLyrics 获取到的进度是上首音乐切换时的进度
    if (e.sender !== renderer) return;
    anchor(0);
    player.metadata = {
      'mpris:trackid': player.objectPath('track/' + metadata.trackId),
      'mpris:artUrl': metadata.artwork[0].src,
      'mpris:length': Math.round(metadata.length * 1000000),
      'xesam:title': metadata.title,
      'xesam:album': metadata.album,
      'xesam:artist': metadata.artist.split(','),
      'xesam:url': metadata.url,
    };
  });

  bridge.on('playerCurrentTrackTime', (e, position) => {
    if (e.sender === renderer && Number.isFinite(position)) anchor(Math.round(position * 1000000));
  });

  bridge.on('seeked', (e, position) => {
    if (e.sender !== renderer || !Number.isFinite(position)) return;
    anchor(Math.round(position * 1000000));
    player.seeked(Math.round(position * 1000000));
  });

  bridge.on('switchRepeatMode', (e, mode) => {
    switch (mode) {
      case 'off':
        player.loopStatus = Player.LOOP_STATUS_NONE;
        break;
      case 'one':
        player.loopStatus = Player.LOOP_STATUS_TRACK;
        break;
      case 'on':
        player.loopStatus = Player.LOOP_STATUS_PLAYLIST;
        break;
    }
  });

  bridge.on('switchShuffle', (e, shuffle) => {
    player.shuffle = shuffle;
  });
}

export async function createDbus(window, origin) {
  const bus = dbus.sessionBus();
  const Variant = dbus.Variant;

  let osdInterface;
  try {
    const osdService = await bus.getProxyObject('org.osdlyrics.Daemon', '/org/osdlyrics/Lyrics');
    osdInterface = osdService.getInterface('org.osdlyrics.Lyrics');
  } catch (error) {
    bus.disconnect();
    throw error;
  }
  if (window.isDestroyed()) {
    bus.disconnect();
    return;
  }

  const bridge = guardIpc(ipcMain, window, origin);
  bridge.handle('save-osd-lyrics', async (event, { track, lyrics }) => {
    const metadata = {
      title: new Variant('s', track.name),
      artist: new Variant('s', track.ar.map(ar => ar.name).join(', ')),
    };
    await osdInterface.SetLyricContent(metadata, Buffer.from(lyrics));
  });
  window.once('closed', () => bus.disconnect());
}
