const fs = require('fs');
const path = require('path');
const vm = require('vm');

const root = path.resolve(__dirname, '..');
const html = fs.readFileSync(path.join(root, 'templates', 'index.html'), 'utf8');
const match = html.match(/<div class="window-controls"[\s\S]*?<\/div>\s*<script>([\s\S]*?)<\/script>\s*<div class="music-shell">/);

if (!match) {
    throw new Error('early window controls script was not found before app shell');
}

class FakeButton {
    constructor(id) {
        this.id = id;
        this.dataset = {};
        this.listeners = {};
        this.attributes = {};
        this.label = { textContent: '' };
    }

    addEventListener(type, callback) {
        this.listeners[type] = this.listeners[type] || [];
        this.listeners[type].push(callback);
    }

    querySelector(selector) {
        return selector === '.control-label' ? this.label : null;
    }

    setAttribute(name, value) {
        this.attributes[name] = value;
    }

    getAttribute(name) {
        return this.attributes[name] || null;
    }

    dispatch(type, event) {
        for (const callback of this.listeners[type] || []) {
            callback(event || makeEvent(type));
        }
    }
}

const dragStrip = {
    listeners: {},
    addEventListener(type, callback) {
        this.listeners[type] = this.listeners[type] || [];
        this.listeners[type].push(callback);
    },
    getBoundingClientRect() {
        return { left: 0, top: 0, right: 320, bottom: 96, width: 320, height: 96 };
    },
    setPointerCapture() {},
    releasePointerCapture() {},
};

function makeEvent(type, overrides = {}) {
    return {
        type,
        button: 0,
        key: '',
        preventDefaultCalled: 0,
        stopImmediatePropagationCalled: 0,
        stopPropagationCalled: 0,
        preventDefault() { this.preventDefaultCalled += 1; },
        stopImmediatePropagation() { this.stopImmediatePropagationCalled += 1; },
        stopPropagation() { this.stopPropagationCalled += 1; },
        ...overrides,
    };
}

const buttons = {
    'window-minimize-btn': new FakeButton('window-minimize-btn'),
    'window-fullscreen-btn': new FakeButton('window-fullscreen-btn'),
    'window-close-btn': new FakeButton('window-close-btn'),
};

const calls = {
    minimizeWindow: 0,
    toggleFullscreen: 0,
    closeToTray: 0,
    closeFallback: 0,
};

const context = {
    window: {
        neteaseDesktop: {
            minimizeWindow() {
                calls.minimizeWindow += 1;
                return Promise.resolve({ success: true });
            },
            toggleFullscreen() {
                calls.toggleFullscreen += 1;
                return Promise.resolve({ success: true, fullscreen: true });
            },
            closeToTray() {
                calls.closeToTray += 1;
                return Promise.resolve({ success: true });
            },
            isFullscreen() {
                return Promise.resolve({ success: true, fullscreen: false });
            },
            onFullscreenChanged(callback) {
                context.window.fullscreenCallback = callback;
                return () => {};
            },
        },
        addEventListener() {},
        close() {
            calls.closeFallback += 1;
        },
    },
    document: {
        getElementById(id) {
            return buttons[id] || null;
        },
        querySelector(selector) {
            return selector === '.window-drag-strip' ? dragStrip : null;
        },
        addEventListener() {},
    },
};
context.window.window = context.window;
context.window.document = context.document;

vm.createContext(context);
vm.runInContext(match[1], context, { filename: 'window-controls-inline-script.js' });

for (const id of Object.keys(buttons)) {
    if (buttons[id].dataset.windowControlBound !== 'true') {
        throw new Error(`${id} was not marked as bound`);
    }
}

context.window.bindPrimaryWindowControls();

for (const id of Object.keys(buttons)) {
    for (const type of ['pointerdown', 'mousedown', 'pointerup', 'pointercancel', 'click', 'keydown']) {
        if ((buttons[id].listeners[type] || []).length !== 1) {
            throw new Error(`${id} has non-idempotent ${type} listeners`);
        }
    }
}

const fullscreenPointerEvent = makeEvent('pointerdown');
buttons['window-fullscreen-btn'].dispatch('pointerdown', fullscreenPointerEvent);
if (fullscreenPointerEvent.preventDefaultCalled !== 0 || fullscreenPointerEvent.stopPropagationCalled !== 1) {
    throw new Error('fullscreen pointerdown should stop propagation without preventing the later click');
}

const fullscreenMouseEvent = makeEvent('mousedown');
buttons['window-fullscreen-btn'].dispatch('mousedown', fullscreenMouseEvent);
if (fullscreenMouseEvent.preventDefaultCalled !== 0 || fullscreenMouseEvent.stopPropagationCalled !== 1) {
    throw new Error('fullscreen mousedown should stop propagation without preventing the later click');
}
if (calls.toggleFullscreen !== 0) {
    throw new Error('fullscreen action fired before click');
}

const fullscreenPointerUpEvent = makeEvent('pointerup');
buttons['window-fullscreen-btn'].dispatch('pointerup', fullscreenPointerUpEvent);
if (fullscreenPointerUpEvent.preventDefaultCalled !== 1 || fullscreenPointerUpEvent.stopPropagationCalled !== 1) {
    throw new Error('fullscreen pointerup should prevent default and stop propagation while invoking the action');
}
if (calls.toggleFullscreen !== 1) {
    throw new Error(`fullscreen pointerup should fire once, got ${calls.toggleFullscreen}`);
}

const fullscreenClickEvent = makeEvent('click');
buttons['window-fullscreen-btn'].dispatch('click', fullscreenClickEvent);
if (fullscreenClickEvent.preventDefaultCalled !== 1 || fullscreenClickEvent.stopPropagationCalled !== 1) {
    throw new Error('fullscreen click should prevent default and stop propagation');
}
if (calls.toggleFullscreen !== 1) {
    throw new Error(`fullscreen click should not double-fire after pointerup, got ${calls.toggleFullscreen}`);
}

buttons['window-minimize-btn'].dispatch('click', makeEvent('click'));
if (calls.minimizeWindow !== 1) {
    throw new Error(`minimize pure click should fire once, got ${calls.minimizeWindow}`);
}

buttons['window-minimize-btn'].dispatch('keydown', makeEvent('keydown', { key: 'Enter' }));
if (calls.minimizeWindow !== 2) {
    throw new Error(`minimize Enter key should fire once, got ${calls.minimizeWindow}`);
}

buttons['window-close-btn'].dispatch('keydown', makeEvent('keydown', { key: ' ' }));
if (calls.closeToTray !== 1 || calls.closeFallback !== 0) {
    throw new Error('close-to-tray key action did not use Electron bridge exactly once');
}

if (typeof context.window.fullscreenCallback !== 'function') {
    throw new Error('fullscreen state listener was not registered');
}
context.window.fullscreenCallback(true);
if (buttons['window-fullscreen-btn'].getAttribute('aria-label') !== '\u7a97\u53e3\u5316') {
    throw new Error('fullscreen state event did not update button aria label');
}

console.log('window controls behavior checks passed');
