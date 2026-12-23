// Browser builds have no desktop capabilities. The Electron renderer never imports Electron.
export const desktop = typeof window === 'undefined' ? null : window.ariaDesktop || null;
