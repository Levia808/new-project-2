'use strict';

const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');

const expectedApiVersion = '4.29.7';
const expectedTunnelVersion = '0.0.6';
const expectedRequestSha256 = '3782b466c718bb8c9e5094f7bfc4814098743ed5c9c0955d2f90cdacd6541550';
const apiRoot = path.resolve(__dirname, '../node_modules/@neteaseapireborn/api');
const requestPath = path.join(apiRoot, 'util/request.js');
const serverPath = path.join(apiRoot, 'server.js');
const marker = '// Aria patch: select tunnel by target and proxy protocols';

function fail(message) {
  console.error(`Proxy patch refused: ${message}`);
  process.exitCode = 1;
}

function readVersion(file) {
  return JSON.parse(fs.readFileSync(file, 'utf8')).version;
}

function replaceOnce(source, before, after, label) {
  const first = source.indexOf(before);
  if (first < 0 || source.indexOf(before, first + before.length) !== -1) {
    throw new Error(`expected ${label} block was not found exactly once`);
  }
  return source.slice(0, first) + after + source.slice(first + before.length);
}

if (!fs.existsSync(requestPath)) {
  fail('the pinned Netease API request module is not installed');
} else {
  const apiVersion = readVersion(path.join(apiRoot, 'package.json'));
  const tunnelPackage = require.resolve('tunnel/package.json', { paths: [apiRoot] });
  const tunnelVersion = readVersion(tunnelPackage);
  if (apiVersion !== expectedApiVersion || tunnelVersion !== expectedTunnelVersion) {
    fail(`unexpected dependencies (api=${apiVersion}, tunnel=${tunnelVersion})`);
  } else {
    const source = fs.readFileSync(requestPath, 'utf8');
    if (source.includes(marker)) {
      if (!source.includes('return tunnel[key]({ proxy })') || !source.includes('ERR_QA_EGRESS_POLICY') ||
          !source.includes('[netease-api] upstream request failed')) {
        fail('an unrecognized or incomplete proxy patch is already present');
      } else {
        console.log('PASS: pinned Netease API proxy patch is already applied');
      }
    } else {
      const digest = crypto.createHash('sha256').update(source).digest('hex');
      if (digest !== expectedRequestSha256) {
        fail(`upstream request.js hash changed (${digest}); review before patching`);
      } else {
        const startToken = '    // 代理处理';
        const endToken = '    // console.log(settings.headers);';
        const start = source.indexOf(startToken);
        const end = source.indexOf(endToken, start + startToken.length);
        if (start < 0 || end < 0 || source.indexOf(startToken, start + 1) !== -1) {
          fail('expected proxy block was not found exactly once');
        } else {
          const eol = source.includes('\r\n') ? '\r\n' : '\n';
          const replacement = [
            `    ${marker}`,
            '    let targetHost = \'unknown\'',
            '    try {',
            '      targetHost = new URL(url).hostname',
            '    } catch (_) {',
            '      // Keep diagnostics free of request URLs and query data.',
            '    }',
            '    const controlled = process.env.ARIA_QA_MODE === "1"',
            '    let selectedProxy = options.proxy',
            '    if (controlled) {',
            '      try {',
            '        const target = new URL(url)',
            '        if (process.env.ARIA_QA_ALLOW_HTTPS_EGRESS !== "1" || !["https://music.163.com", "https://interface.music.163.com"].includes(target.origin) || target.username || target.password) throw new Error()',
            '        selectedProxy = process.env.HTTPS_PROXY || process.env.https_proxy',
            '        const proxy = new URL(selectedProxy)',
            '        if (proxy.origin !== "http://172.31.247.1:3128" || proxy.pathname !== "/" || proxy.search || proxy.hash) throw new Error()',
            '        settings.maxRedirects = 0 // An authenticated API POST must not replay its body to a redirect target.',
            '        settings.signal = AbortSignal.timeout(15000)',
            '      } catch (_) {',
            '        reject({ status: 502, cookie: [], body: { code: 502, msg: "ERR_QA_EGRESS_POLICY" } }); return',
            '      }',
            '    }',
            '    const networkPath = selectedProxy ? "proxy" : "direct"',
            '    const requestStartedAt = Date.now()',
            '    settings.timeout = Number(options.timeout) > 0 ? Number(options.timeout) : 15000',
            '    if (selectedProxy) {',
            '      try {',
            '        if (typeof selectedProxy !== \'string\') throw new TypeError(\'invalid proxy\')',
            '        if (!controlled && /^pac[+]/i.test(selectedProxy)) {',
            '          const agent = new PacProxyAgent(selectedProxy)',
            '          settings.httpAgent = agent',
            '          settings.httpsAgent = agent',
            '        } else {',
            '          const proxyUrl = new URL(selectedProxy)',
            '          if (proxyUrl.protocol !== \'http:\' && proxyUrl.protocol !== \'https:\') {',
            '            throw new TypeError(\'unsupported proxy protocol\')',
            '          }',
            '          const proxyIsHttps = proxyUrl.protocol === \'https:\'',
            '          const proxyPort = proxyUrl.port ? Number(proxyUrl.port) : (proxyIsHttps ? 443 : 80)',
            '          if (!Number.isInteger(proxyPort) || proxyPort < 1 || proxyPort > 65535) {',
            '            throw new TypeError(\'invalid proxy port\')',
            '          }',
            '          const proxy = {',
            '            host: proxyUrl.hostname.replace(/^\\[|\\]$/g, \'\'),',
            '            port: proxyPort,',
            '          }',
            '          if (proxyUrl.username) {',
            '            proxy.proxyAuth = `${decodeURIComponent(proxyUrl.username)}:${decodeURIComponent(proxyUrl.password)}`',
            '          }',
            '          const createTunnelAgent = (targetIsHttps) => {',
            '            const key = `${targetIsHttps ? \'https\' : \'http\'}Over${proxyIsHttps ? \'Https\' : \'Http\'}`',
            '            return tunnel[key]({ proxy })',
            '          }',
            '          settings.httpAgent = createTunnelAgent(false)',
            '          settings.httpsAgent = createTunnelAgent(true)',
            '        }',
            '        // Prevent Axios environment-proxy handling from bypassing our selected agent.',
            '        settings.proxy = false',
            '      } catch (_) {',
            '        answer.status = 502',
            '        answer.body = { code: 502, msg: \'Proxy configuration rejected\' }',
            '        console.error(\'[netease-api] proxy configuration rejected\')',
            '        reject(answer)',
            '        return',
            '      }',
            '    } else {',
            '      settings.proxy = false',
            '    }',
            '',
            endToken,
          ].join(eol);
          try {
            let patched = source.slice(0, start) + replacement + source.slice(end + endToken.length);
            patched = replaceOnce(
              patched,
              `    // console.log(settings.headers);${eol}    axios(settings)${eol}      .then((res) => {${eol}        const body = res.data`,
              `    // console.log(settings.headers);${eol}    console.debug('[netease-api] upstream request dispatched', { targetHost, networkPath })${eol}    axios(settings)${eol}      .then((res) => {${eol}        console.debug('[netease-api] upstream response', { targetHost, networkPath, status: res.status, elapsedMs: Date.now() - requestStartedAt })${eol}        const body = res.data`,
              'dispatch/response diagnostics',
            );
            patched = replaceOnce(
              patched,
              `        } else {${eol}          console.log('[ERR]', answer)${eol}          reject(answer)${eol}        }`,
              `        } else {${eol}          console.warn('[netease-api] upstream response rejected', { targetHost, networkPath, status: answer.status })${eol}          reject(answer)${eol}        }`,
              'response error logging',
            );
            patched = replaceOnce(
              patched,
              `      .catch((err) => {${eol}        answer.status = 502${eol}        answer.body = { code: 502, msg: err.message || err }${eol}        console.log('[ERR]', answer)${eol}        reject(answer)${eol}      })`,
              `      .catch((err) => {${eol}        answer.status = 502${eol}        const errorCode = err && /^[A-Z0-9_]+$/.test(err.code || '') ? err.code : 'ERR_NETWORK'${eol}        answer.body = { code: 502, msg: \`Upstream request failed (\${errorCode})\` }${eol}        console.warn('[netease-api] upstream request failed', { targetHost, networkPath, errorCode, elapsedMs: Date.now() - requestStartedAt })${eol}        reject(answer)${eol}      })`,
              'network error logging',
            );
            const originalServer = fs.readFileSync(serverPath, 'utf8');
            if (crypto.createHash('sha256').update(originalServer).digest('hex') !== '1058414f8b1ff51679f279f5eb4763c2661eb34b68694a94d9f1d350fd4f127d') throw new Error('unexpected API server source');
            let server = replaceOnce(originalServer, 'logger.info(`Request Success: ${decode(req.originalUrl)}`)', 'logger.debug("API request completed")', 'server success log');
            server = replaceOnce(server, ['logger.error(`${decode(req.originalUrl)}`, {', '          status: moduleResponse.status,', '          body: moduleResponse.body,', '        })'].join(eol), 'logger.error("API request failed", {status: moduleResponse.status})', 'server error log');
            fs.writeFileSync(serverPath, server, 'utf8');
            fs.writeFileSync(requestPath, patched, 'utf8');
            console.log('PASS: applied scheme-aware, fail-closed Netease API proxy patch');
          } catch (error) {
            fail(error.message);
          }
        }
      }
    }
  }
}
