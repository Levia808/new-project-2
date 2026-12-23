import { desktop } from '@/electron/desktopBridge';

export default function nativeAlert(message) {
  if (!desktop) return window.alert(message);
  return desktop.showWarning(String(message).slice(0, 4096)).catch(() => window.alert(message));
}
