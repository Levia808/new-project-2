const fs = require('fs');
const http = require('http');
const net = require('net');
const path = require('path');
const { spawn } = require('child_process');

const ROOT = path.resolve(__dirname, '..');
const PYTHON = path.join(ROOT, '.venv', 'Scripts', 'python.exe');
const MAX_READY_MS = 15000;
const MAX_HEALTH_MS = 2000;
const MAX_WORKING_SET_BYTES = 220 * 1024 * 1024;
const MAX_LOG_BYTES = 128 * 1024;

function fail(message) {
    throw new Error(message);
}

function getFreePort() {
    return new Promise((resolve, reject) => {
        const server = net.createServer();
        server.listen(0, '127.0.0.1', () => {
            const port = server.address().port;
            server.close(() => resolve(port));
        });
        server.on('error', reject);
    });
}

function requestJson(port, pathname) {
    const startedAt = Date.now();
    return new Promise((resolve, reject) => {
        const req = http.get({
            host: '127.0.0.1',
            port,
            path: pathname,
            timeout: MAX_HEALTH_MS,
        }, (res) => {
            let body = '';
            res.setEncoding('utf8');
            res.on('data', (chunk) => {
                body += chunk;
            });
            res.on('end', () => {
                try {
                    resolve({
                        statusCode: res.statusCode,
                        durationMs: Date.now() - startedAt,
                        body: JSON.parse(body),
                    });
                } catch (error) {
                    reject(error);
                }
            });
        });
        req.on('timeout', () => {
            req.destroy(new Error(`request timed out after ${MAX_HEALTH_MS}ms`));
        });
        req.on('error', reject);
    });
}

async function waitForReady(port) {
    const startedAt = Date.now();
    let lastError = '';
    while (Date.now() - startedAt < MAX_READY_MS) {
        try {
            const result = await requestJson(port, '/health');
            if (result.statusCode >= 200 && result.statusCode < 500) {
                return { ...result, readyMs: Date.now() - startedAt };
            }
            lastError = `status ${result.statusCode}`;
        } catch (error) {
            lastError = error.message;
        }
        await new Promise((resolve) => setTimeout(resolve, 250));
    }
    fail(`backend did not become ready in ${MAX_READY_MS}ms: ${lastError}`);
}

function readWorkingSet(pid) {
    if (process.platform !== 'win32') {
        return null;
    }
    const { execFileSync } = require('child_process');
    const output = execFileSync('powershell.exe', [
        '-NoProfile',
        '-Command',
        `(Get-Process -Id ${pid}).WorkingSet64`,
    ], { encoding: 'utf8' }).trim();
    return Number(output);
}

async function main() {
    if (!fs.existsSync(PYTHON)) {
        fail(`Python virtual environment is missing: ${PYTHON}`);
    }

    const port = await getFreePort();
    const perfRoot = path.join(ROOT, 'runtime', 'perf');
    fs.mkdirSync(perfRoot, { recursive: true });
    const logFile = path.join(perfRoot, 'v2_20260622_runtime_performance.log');
    const cookieFile = path.join(perfRoot, 'cookie.txt');
    const downloadsDir = path.join(perfRoot, 'downloads');
    fs.rmSync(logFile, { force: true });
    fs.mkdirSync(downloadsDir, { recursive: true });

    const child = spawn(PYTHON, ['main.py'], {
        cwd: ROOT,
        windowsHide: true,
        stdio: ['ignore', 'ignore', 'ignore'],
        env: {
            ...process.env,
            HOST: '127.0.0.1',
            PORT: String(port),
            DEBUG: 'false',
            ELECTRON_DESKTOP: '1',
            PYTHONIOENCODING: 'utf-8',
            LOG_LEVEL: 'WARNING',
            LOG_FILE: logFile,
            LOG_MAX_BYTES: String(2 * 1024 * 1024),
            LOG_BACKUP_COUNT: '1',
            COOKIE_FILE: cookieFile,
            DOWNLOADS_DIR: downloadsDir,
        },
    });

    let report;
    try {
        const ready = await waitForReady(port);
        const workingSet = readWorkingSet(child.pid);
        const logBytes = fs.existsSync(logFile) ? fs.statSync(logFile).size : 0;
        report = {
            port,
            pid: child.pid,
            readyMs: ready.readyMs,
            healthMs: ready.durationMs,
            workingSetBytes: workingSet,
            logBytes,
            healthStatus: ready.body.status,
            budgets: {
                maxReadyMs: MAX_READY_MS,
                maxHealthMs: MAX_HEALTH_MS,
                maxWorkingSetBytes: MAX_WORKING_SET_BYTES,
                maxLogBytes: MAX_LOG_BYTES,
            },
        };
        if (ready.readyMs > MAX_READY_MS) {
            fail(`backend startup is too slow: ${ready.readyMs}ms`);
        }
        if (ready.durationMs > MAX_HEALTH_MS) {
            fail(`health check is too slow: ${ready.durationMs}ms`);
        }
        if (workingSet !== null && workingSet > MAX_WORKING_SET_BYTES) {
            fail(`backend working set is too high: ${workingSet} bytes`);
        }
        if (logBytes > MAX_LOG_BYTES) {
            fail(`backend wrote too much log data during idle smoke: ${logBytes} bytes`);
        }
        console.log(JSON.stringify(report, null, 2));
    } finally {
        if (!child.killed) {
            child.kill();
        }
    }
}

main().catch((error) => {
    console.error(error.stack || error.message);
    process.exit(1);
});
