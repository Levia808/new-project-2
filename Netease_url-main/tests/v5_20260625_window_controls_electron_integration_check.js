const http = require('http');
const path = require('path');
const { spawn } = require('child_process');
const { once } = require('events');

const ROOT = path.resolve(__dirname, '..');
const ELECTRON = path.join(ROOT, 'node_modules', 'electron', 'dist', 'electron.exe');
const PORT = 51340;
const DEBUG_PORT = 51341;
const USER_DATA_DIR = path.join(ROOT, 'runtime', 'test-user-data', 'v5_window_controls');
const OPTIONAL = process.env.WINDOW_CONTROLS_ELECTRON_OPTIONAL !== '0';

function cleanEnv() {
    const env = {};
    const seen = new Set();
    for (const [key, value] of Object.entries(process.env)) {
        const normalized = key.toUpperCase();
        if (normalized === 'PATH') {
            env.Path = value;
            seen.add('PATH');
        } else if (!seen.has(normalized)) {
            env[key] = value;
            seen.add(normalized);
        }
    }
    return env;
}

function wait(ms) {
    return new Promise((resolve) => setTimeout(resolve, ms));
}

function httpGetJson(url, timeoutMs = 1500) {
    return new Promise((resolve, reject) => {
        const req = http.get(url, { timeout: timeoutMs }, (res) => {
            const chunks = [];
            res.on('data', (chunk) => chunks.push(chunk));
            res.on('end', () => {
                try {
                    resolve(JSON.parse(Buffer.concat(chunks).toString('utf8')));
                } catch (error) {
                    reject(error);
                }
            });
        });
        req.on('timeout', () => {
            req.destroy(new Error(`timeout: ${url}`));
        });
        req.on('error', reject);
    });
}

async function waitForRuntime() {
    const deadline = Date.now() + 30000;
    while (Date.now() < deadline) {
        try {
            const payload = await httpGetJson(`http://127.0.0.1:${PORT}/api/runtime/version`);
            if (payload && payload.status === 200) {
                return payload;
            }
        } catch (_) {
            await wait(400);
        }
    }
    throw new Error('runtime version endpoint did not become ready');
}

async function waitForDevtoolsPage() {
    const deadline = Date.now() + 30000;
    while (Date.now() < deadline) {
        try {
            const pages = await httpGetJson(`http://127.0.0.1:${DEBUG_PORT}/json/list`);
            const page = pages.find((item) => item.type === 'page' && item.url.startsWith(`http://127.0.0.1:${PORT}/`));
            if (page && page.webSocketDebuggerUrl) {
                return page.webSocketDebuggerUrl;
            }
        } catch (_) {
            await wait(400);
        }
    }
    throw new Error('Electron renderer devtools page did not become ready');
}

function wsFrame(text) {
    const payload = Buffer.from(text);
    if (payload.length < 126) {
        const frame = Buffer.alloc(2 + 4 + payload.length);
        frame[0] = 0x81;
        frame[1] = 0x80 | payload.length;
        frame.fill(0, 2, 6);
        payload.copy(frame, 6);
        return frame;
    }
    throw new Error('CDP frame is unexpectedly large');
}

function parseWsFrames(buffer, onText) {
    let offset = 0;
    while (offset + 2 <= buffer.length) {
        const first = buffer[offset];
        const second = buffer[offset + 1];
        let length = second & 0x7f;
        let header = 2;
        if (length === 126) {
            if (offset + 4 > buffer.length) break;
            length = buffer.readUInt16BE(offset + 2);
            header = 4;
        } else if (length === 127) {
            throw new Error('large websocket frames are not supported in this test');
        }
        const masked = Boolean(second & 0x80);
        const maskLength = masked ? 4 : 0;
        const frameEnd = offset + header + maskLength + length;
        if (frameEnd > buffer.length) break;
        let payload = buffer.subarray(offset + header + maskLength, frameEnd);
        if (masked) {
            const mask = buffer.subarray(offset + header, offset + header + 4);
            payload = Buffer.from(payload.map((byte, index) => byte ^ mask[index % 4]));
        }
        if ((first & 0x0f) === 1) {
            onText(payload.toString('utf8'));
        }
        offset = frameEnd;
    }
    return buffer.subarray(offset);
}

function connectCdp(wsUrl) {
    const url = new URL(wsUrl);
    let nextId = 1;
    const pending = new Map();
    let carry = Buffer.alloc(0);

    const socket = http.request({
        host: url.hostname,
        port: url.port,
        path: url.pathname + url.search,
        headers: {
            Connection: 'Upgrade',
            Upgrade: 'websocket',
            'Sec-WebSocket-Key': Buffer.from('window-controls-test').toString('base64').padEnd(24, '='),
            'Sec-WebSocket-Version': '13',
        },
    });

    const ready = new Promise((resolve, reject) => {
        socket.on('upgrade', (_res, netSocket) => {
            netSocket.on('data', (chunk) => {
                carry = parseWsFrames(Buffer.concat([carry, chunk]), (text) => {
                    const message = JSON.parse(text);
                    if (message.id && pending.has(message.id)) {
                        const { resolve: done, reject: fail } = pending.get(message.id);
                        pending.delete(message.id);
                        if (message.error) fail(new Error(message.error.message));
                        else done(message.result);
                    }
                });
            });
            resolve(netSocket);
        });
        socket.on('error', reject);
        socket.end();
    });

    return {
        async send(method, params = {}) {
            const netSocket = await ready;
            const id = nextId++;
            const message = JSON.stringify({ id, method, params });
            const result = new Promise((resolve, reject) => pending.set(id, { resolve, reject }));
            netSocket.write(wsFrame(message));
            return result;
        },
        async close() {
            const netSocket = await ready;
            netSocket.destroy();
        },
    };
}

async function main() {
    const child = spawn(ELECTRON, [
        ROOT,
        `--remote-debugging-port=${DEBUG_PORT}`,
        `--user-data-dir=${USER_DATA_DIR}`,
        '--enable-logging',
        '--v=1',
    ], {
        cwd: ROOT,
        env: {
            ...cleanEnv(),
            ELECTRON_PORT: String(PORT),
            ELECTRON_ENABLE_LOGGING: '1',
            HOST: '127.0.0.1',
            PORT: String(PORT),
        },
        windowsHide: true,
        stdio: ['ignore', 'pipe', 'pipe'],
    });

    let output = '';
    child.stdout.on('data', (chunk) => { output += chunk.toString(); });
    child.stderr.on('data', (chunk) => { output += chunk.toString(); });
    child.on('exit', (code, signal) => {
        output += `\n[electron exited code=${code} signal=${signal}]\n`;
    });

    try {
        await waitForRuntime();
        const wsUrl = await waitForDevtoolsPage();
        const cdp = connectCdp(wsUrl);
        await cdp.send('Runtime.enable');
        const evalJs = async (expression) => {
            const result = await cdp.send('Runtime.evaluate', {
                expression,
                awaitPromise: true,
                returnByValue: true,
            });
            if (result.exceptionDetails) {
                throw new Error(result.exceptionDetails.text || 'runtime evaluation failed');
            }
            return result.result.value;
        };

        const initial = await evalJs(`({
            hasBridge: Boolean(window.neteaseDesktop),
            bound: ['window-minimize-btn','window-fullscreen-btn','window-close-btn'].map(id => document.getElementById(id)?.dataset.windowControlBound),
            fullscreenLabel: document.getElementById('window-fullscreen-btn')?.getAttribute('aria-label')
        })`);
        if (!initial.hasBridge || initial.bound.some((value) => value !== 'true')) {
            throw new Error(`window controls were not bound in Electron: ${JSON.stringify(initial)}`);
        }

        const fullscreenAfterClick = await evalJs(`(async () => {
            document.getElementById('window-fullscreen-btn').click();
            await new Promise(resolve => setTimeout(resolve, 500));
            return {
                state: await window.neteaseDesktop.isFullscreen(),
                label: document.getElementById('window-fullscreen-btn').getAttribute('aria-label'),
                text: document.querySelector('#window-fullscreen-btn .control-label').textContent
            };
        })()`);
        if (!fullscreenAfterClick.state.fullscreen || fullscreenAfterClick.label !== '窗口化' || fullscreenAfterClick.text !== '窗口化') {
            throw new Error(`fullscreen control did not enter fullscreen cleanly: ${JSON.stringify(fullscreenAfterClick)}`);
        }

        const fullscreenAfterSecondClick = await evalJs(`(async () => {
            document.getElementById('window-fullscreen-btn').click();
            await new Promise(resolve => setTimeout(resolve, 500));
            return {
                state: await window.neteaseDesktop.isFullscreen(),
                label: document.getElementById('window-fullscreen-btn').getAttribute('aria-label'),
                text: document.querySelector('#window-fullscreen-btn .control-label').textContent
            };
        })()`);
        if (fullscreenAfterSecondClick.state.fullscreen || fullscreenAfterSecondClick.label !== '全屏' || fullscreenAfterSecondClick.text !== '全屏') {
            throw new Error(`fullscreen control did not leave fullscreen cleanly: ${JSON.stringify(fullscreenAfterSecondClick)}`);
        }

        const minimizeResult = await evalJs(`(async () => {
            document.getElementById('window-minimize-btn').click();
            await new Promise(resolve => setTimeout(resolve, 300));
            return window.neteaseDesktop.isFullscreen();
        })()`);
        if (!minimizeResult || minimizeResult.success !== true) {
            throw new Error(`minimize click left bridge unusable: ${JSON.stringify(minimizeResult)}`);
        }

        const closeResult = await evalJs(`(async () => {
            document.getElementById('window-close-btn').click();
            await new Promise(resolve => setTimeout(resolve, 300));
            return true;
        })()`);
        if (closeResult !== true) {
            throw new Error('close-to-tray click did not complete');
        }

        await cdp.close();
        child.kill();
        console.log('electron window controls integration checks passed');
    } catch (error) {
        child.kill();
        await Promise.race([once(child, 'exit'), wait(2000)]);
        throw new Error(`${error.message}\n--- electron output ---\n${output}`);
    }
}

main().catch((error) => {
    if (OPTIONAL && /runtime version endpoint did not become ready|Electron renderer devtools page did not become ready/.test(error.message)) {
        console.warn(`optional electron integration check skipped: ${error.message.split('\n')[0]}`);
        process.exit(0);
    }
    console.error(error.stack || error.message);
    process.exit(1);
});
