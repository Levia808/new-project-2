import { desktop } from '@/electron/desktopBridge';

const platform = desktop?.platform || (typeof window === 'undefined' ? process.platform : null);
export const isWindows = platform === 'win32';
export const isMac = platform === 'darwin';
export const isLinux = platform === 'linux';
export const isDevelopment = process.env.NODE_ENV === 'development';

export const isCreateTray = isWindows || isLinux || isDevelopment;
export const isCreateMpris = isLinux;
