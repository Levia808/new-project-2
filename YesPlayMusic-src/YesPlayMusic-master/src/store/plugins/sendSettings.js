import { desktop } from '@/electron/desktopBridge';
import { desktopSettings } from '@/electron/ipcPolicy';

export function getSendSettingsPlugin() {
  return store => {
    store.subscribe((mutation, state) => {
      // console.log(mutation);
      if (mutation.type !== 'updateSettings') return;
      desktop?.saveDesktopSettings(desktopSettings(state.settings));
    });
  };
}
