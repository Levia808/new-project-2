#!/usr/bin/env node
'use strict';

const fs = require('node:fs/promises');
const path = require('node:path');
const { performance } = require('node:perf_hooks');
const { isPathWithin } = require('./linux-profile-guard.cjs');

const [profile, scratch, output, scenario, artifactSha256, durationText, intervalText, inspectorPortText] = process.argv.slice(2);
if (!profile || !scratch || !output || !scenario || !/^[a-f0-9]{64}$/i.test(artifactSha256 || '') || !durationText || !intervalText || !inspectorPortText) {
  console.error('Usage: linux-cdp-memory-sampler.cjs <profile> <scratch> <output> <scenario> <artifact-sha256> <duration-seconds> <interval-seconds> <inspector-port>');
  process.exit(2);
}
const durationMs = Number(durationText) * 1000;
const intervalMs = Number(intervalText) * 1000;
const originForPort = port => `http://127.0.0.1:${port}`;
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
const isoNow = () => new Date().toISOString();

function csv(value) {
  if (value === undefined || value === null) return '';
  const text = String(value);
  return /[",\r\n]/.test(text) ? `"${text.replaceAll('"', '""')}"` : text;
}
function row(values) { return values.map(csv).join(',') + '\n'; }
function redact(value) {
  return String(value ?? '').replace(/(cookie|authorization|token|password|secret)(\s*[=:]\s*)[^\s,;]+/ig, '$1$2[REDACTED]').slice(0, 1200);
}

class CdpConnection {
  constructor(url) {
    this.url = url;
    this.socket = null;
    this.nextId = 0;
    this.pending = new Map();
  }
  async connect() {
    if (typeof WebSocket !== 'function') throw new Error('Node WebSocket API is unavailable');
    this.socket = new WebSocket(this.url);
    this.socket.addEventListener('message', event => {
      let message;
      try { message = JSON.parse(String(event.data)); } catch { return; }
      if (message.id && this.pending.has(message.id)) {
        const pending = this.pending.get(message.id);
        this.pending.delete(message.id);
        clearTimeout(pending.timer);
        if (message.error) pending.reject(new Error(message.error.message));
        else pending.resolve(message.result || {});
      }
    });
    await new Promise((resolve, reject) => {
      this.socket.addEventListener('open', resolve, { once: true });
      this.socket.addEventListener('error', () => reject(new Error('CDP websocket connection failed')), { once: true });
      this.socket.addEventListener('close', () => reject(new Error('CDP websocket closed before opening')), { once: true });
    });
  }
  send(method, params = {}, timeoutMs = 5000) {
    const id = ++this.nextId;
    return new Promise((resolve, reject) => {
      const timer = setTimeout(() => {
        this.pending.delete(id);
        reject(new Error(`CDP timeout: ${method}`));
      }, timeoutMs);
      this.pending.set(id, { resolve, reject, timer });
      this.socket.send(JSON.stringify({ id, method, params }));
    });
  }
  close() {
    if (this.socket && this.socket.readyState < WebSocket.CLOSING) this.socket.close();
  }
}

async function waitFor(getter, timeoutMs, label) {
  const deadline = performance.now() + timeoutMs;
  let lastError;
  while (performance.now() < deadline) {
    try {
      const value = await getter();
      if (value) return value;
    } catch (error) { lastError = error; }
    await sleep(200);
  }
  throw new Error(`${label} did not become available${lastError ? `: ${lastError.message}` : ''}`);
}

async function append(pathname, text) {
  await fs.appendFile(pathname, text, { encoding: 'utf8', mode: 0o600 });
}

async function main() {
  throw new Error('BLOCKED: legacy CDP/Node-Inspector sampler is disabled; use OS-level metrics in an isolated QA namespace.');
  const outDir = path.resolve(output);
  const scratchRoot = await fs.realpath(scratch);
  const inspectorPort = Number(inspectorPortText);
  if (!Number.isInteger(inspectorPort) || inspectorPort < 1 || inspectorPort > 65535) throw new Error('Invalid main inspector port');
  const inspectorTargets = await waitFor(async () => {
    const response = await fetch(`http://127.0.0.1:${inspectorPort}/json/list`, { signal: AbortSignal.timeout(2500) });
    return response.ok ? response.json() : null;
  }, 10000, 'loopback-only Electron main inspector');
  const mainTarget = inspectorTargets.find(item => item.type === 'node' && item.webSocketDebuggerUrl);
  if (!mainTarget || new URL(mainTarget.webSocketDebuggerUrl).hostname !== '127.0.0.1') {
    throw new Error('Electron main inspector target is absent or not loopback-only');
  }
  const inspector = new CdpConnection(mainTarget.webSocketDebuggerUrl);
  await inspector.connect();
  const evaluatedPath = await inspector.send('Runtime.evaluate', {
    expression: "process.mainModule.require('electron').app.getPath('userData')",
    returnByValue: true,
  });
  inspector.close();
  const userDataPath = evaluatedPath.result?.value;
  if (evaluatedPath.exceptionDetails || typeof userDataPath !== 'string' || !path.isAbsolute(userDataPath)) {
    throw new Error('Could not independently resolve Electron userData path; aborting before renderer access');
  }
  let resolvedUserData;
  try { resolvedUserData = await fs.realpath(userDataPath); }
  catch { throw new Error('Electron userData directory does not resolve to an existing isolated path'); }
  if (!isPathWithin(scratchRoot, resolvedUserData)) {
    await fs.writeFile(path.join(outDir, 'isolation.json'), JSON.stringify({
      status: 'BLOCKED', user_data_path_under_scratch: false,
      reason: 'Electron resolved userData outside the run scratch directory; renderer was not opened by this sampler.',
    }, null, 2) + '\n', { mode: 0o600 });
    throw new Error('Electron userData is outside the isolated scratch root; refusing renderer access');
  }
  await fs.writeFile(path.join(outDir, 'isolation.json'), JSON.stringify({
    status: 'PASS', user_data_path_under_scratch: true,
    verification: 'Application userData path containment only; this does not verify OS or process isolation.',
  }, null, 2) + '\n', { mode: 0o600 });
  await fs.writeFile(path.join(outDir, 'isolation-verified'), 'verified\n', { mode: 0o600 });

  const activePortFile = path.join(profile, 'DevToolsActivePort');
  const port = await waitFor(async () => {
    const text = await fs.readFile(activePortFile, 'utf8');
    const value = Number(text.split(/\r?\n/)[0]);
    return Number.isInteger(value) && value > 0 ? value : null;
  }, 15000, 'DevToolsActivePort');
  const origin = originForPort(port);
  const browserInfo = await waitFor(async () => {
    const response = await fetch(`${origin}/json/version`, { signal: AbortSignal.timeout(2500) });
    return response.ok ? response.json() : null;
  }, 10000, 'browser CDP endpoint');
  const targets = await waitFor(async () => {
    const response = await fetch(`${origin}/json/list`, { signal: AbortSignal.timeout(2500) });
    if (!response.ok) return null;
    return (await response.json()).find(item => item.type === 'page' && item.url.includes('27232'));
  }, 15000, 'Aria page target');

  const browser = new CdpConnection(browserInfo.webSocketDebuggerUrl);
  const page = new CdpConnection(targets.webSocketDebuggerUrl);
  const consoleLog = path.join(outDir, 'renderer-console.log');
  await Promise.all([browser.connect(), page.connect()]);
  page.socket.addEventListener('message', event => {
    try {
      const message = JSON.parse(String(event.data));
      if (message.method === 'Runtime.consoleAPICalled') {
        const text = (message.params.args || []).map(arg => arg.value ?? arg.description ?? '').join(' ');
        void append(consoleLog, `${isoNow()} ${message.params.type}: ${redact(text)}\n`);
      } else if (message.method === 'Runtime.exceptionThrown') {
        void append(consoleLog, `${isoNow()} exception: ${redact(message.params.exceptionDetails?.text)}\n`);
      } else if (message.method === 'Log.entryAdded') {
        void append(consoleLog, `${isoNow()} ${message.params.entry.level}: ${redact(message.params.entry.text)}\n`);
      }
    } catch { /* Diagnostic events must not interrupt the measured app. */ }
  });
  const domains = await Promise.allSettled([
    page.send('Runtime.enable'), page.send('Page.enable'), page.send('Performance.enable'), page.send('Log.enable'),
  ]);
  const domainFailures = domains.map((result, index) => result.status === 'rejected' ? `${index}:${result.reason.message}` : null).filter(Boolean);

  const cdpCsv = path.join(outDir, 'cdp-memory.csv');
  await fs.writeFile(cdpCsv, row([
    'timestamp_utc','elapsed_ms','scenario','artifact_sha256','scope','process_id','process_type','cpu_time_seconds',
    'js_heap_used_bytes','js_heap_total_bytes','embedder_heap_used_bytes','backing_storage_bytes',
    'dom_nodes','documents','frames','event_listeners','layout_count','layout_duration_seconds','gpu_memory_bytes',
  ]), { encoding: 'utf8', mode: 0o600 });

  const processInfoPath = path.join(outDir, 'electron-process-info.json');
  async function refreshProcessInfo(timestamp) {
    const { processInfo } = await browser.send('SystemInfo.getProcessInfo');
    if (!processInfo?.some(item => /^browser$/i.test(item.type))) {
      throw new Error('CDP process info lacks the browser process');
    }
    const tempPath = `${processInfoPath}.tmp`;
    await fs.writeFile(tempPath, JSON.stringify({ timestamp_utc: timestamp, processes: processInfo }, null, 2) + '\n', { mode: 0o600 });
    await fs.rename(tempPath, processInfoPath);
    return processInfo;
  }
  await refreshProcessInfo(isoNow());
  await waitFor(() => fs.access(path.join(outDir, 'sampling-started')).then(() => true), 15000, 'sampling start');

  const processTypeErrors = [];
  const start = performance.now();
  const deadline = start + durationMs;
  let sampleCount = 0;
  let rendererPidCandidates = [];
  while (performance.now() < deadline) {
    const tick = performance.now();
    const timestamp = isoNow();
    let processInfo = [];
    try {
      processInfo = await refreshProcessInfo(timestamp);
    } catch (error) {
      processTypeErrors.push(error.message);
    }

    const processRows = processInfo.map(info => row([
      timestamp, Math.round(tick - start), scenario, artifactSha256, 'electron-process',
      info.id, info.type, info.cpuTime,
    ])).join('');

    let heap = {}, metrics = {}, dom = {};
    const results = await Promise.allSettled([
      page.send('Runtime.getHeapUsage'),
      page.send('Performance.getMetrics'),
      page.send('Memory.getDOMCounters'),
    ]);
    if (results[0].status === 'fulfilled') heap = results[0].value;
    if (results[1].status === 'fulfilled') metrics = Object.fromEntries((results[1].value.metrics || []).map(item => [item.name, item.value]));
    if (results[2].status === 'fulfilled') dom = results[2].value;
    rendererPidCandidates = processInfo.filter(item => /renderer/i.test(item.type || "")).map(item => item.id);
    const pageRow = row([
      timestamp, Math.round(tick - start), scenario, artifactSha256, 'renderer-target',
      rendererPidCandidates.length === 1 ? rendererPidCandidates[0] : rendererPidCandidates.join(";"), "page-target", "",
      heap.usedSize, heap.totalSize, heap.embedderHeapUsedSize, heap.backingStorageSize,
      dom.nodes, dom.documents, metrics.Frames, dom.jsEventListeners, metrics.LayoutCount,
      metrics.LayoutDuration, "",
    ]);
    await append(cdpCsv, processRows + pageRow);
    sampleCount++;
    const remaining = intervalMs - (performance.now() - tick);
    if (remaining > 0) await sleep(remaining);
  }

  let screenshotStatus = 'not captured';
  try {
    const screenshot = await page.send('Page.captureScreenshot', { format: 'png', fromSurface: true });
    await fs.writeFile(path.join(outDir, 'screenshot.png'), Buffer.from(screenshot.data, 'base64'), { mode: 0o600 });
    screenshotStatus = 'captured after sampling';
  } catch (error) { screenshotStatus = `failed: ${redact(error.message)}`; }

  await fs.writeFile(path.join(outDir, 'cdp-summary.json'), JSON.stringify({
    scenario, artifact_sha256: artifactSha256, cdp_port: port,
    browser_version: browserInfo.Browser, page_origin: new URL(targets.url).origin,
    application_user_data_path_contained: true,
    os_isolation_verified: false,
    sample_count: sampleCount, duration_seconds_requested: durationMs / 1000,
    electron_process_info_supported: processTypeErrors.length === 0,
    process_info_errors: [...new Set(processTypeErrors)],
    enabled_domain_errors: domainFailures,
    screenshot: screenshotStatus,
    gpu_memory: 'not provided by CDP SystemInfo process list; requires platform GPU telemetry',
    renderer_pid_candidates: rendererPidCandidates,
    page_target_is_renderer_process: rendererPidCandidates.length === 1 ? "single renderer PID candidate reported" : `${rendererPidCandidates.length} renderer PID candidates; mapping is ambiguous`,
  }, null, 2) + '\n', { mode: 0o600 });
  browser.close();
  page.close();
  if (processTypeErrors.length) process.exitCode = 3;
}

main().catch(error => {
  console.error(`${error.name}: ${redact(error.message)}`);
  process.exitCode = 1;
});
