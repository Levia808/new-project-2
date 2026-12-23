const { randomBytes, timingSafeEqual } = require('crypto');

const AUTH_HEADER = 'x-aria-local-session';
const GATEWAY = 'http://localhost:27232';
const MAX_BODY = 1024 * 1024;
const TRUSTED_METHODS = new Set(['GET', 'HEAD', 'POST', 'PUT', 'DELETE', 'PATCH']);

function createToken() {
  return randomBytes(32).toString('hex');
}

function matchesToken(value, token) {
  return typeof value === 'string' && /^[0-9a-f]{64}$/.test(value) &&
    timingSafeEqual(Buffer.from(value, 'ascii'), Buffer.from(token, 'ascii'));
}

function requestStatus(req, token, { host, origin, streamed = false }) {
  if (req.headers.host !== host) return 400;
  if (req.headers.origin !== undefined && req.headers.origin !== origin) return 403;
  if (req.headers['sec-fetch-site'] === 'cross-site' && req.headers.origin !== origin) return 403;
  if (!matchesToken(req.headers[AUTH_HEADER], token)) return 403;
  if (!TRUSTED_METHODS.has(req.method)) return 405;
  const length = req.headers['content-length'];
  // The proxy buffers the renderer body; downstream requests have a length.
  if (req.headers['transfer-encoding'] && !streamed) return 400;
  if (length !== undefined && !/^\d+$/.test(length)) return 400;
  if (Number(length) > MAX_BODY) return 413;
  return 0;
}

function isProtectedPath(path) {
  return /^\/(?:api|backend|player)(?:\/|$)/i.test(path);
}

function readBackendPath(method, path) {
  if (method === 'GET' && /^(?:\/health|\/api\/(?:info|login\/status|qr-login\/image|download-history|download-directory|member-cookie)|\/(?:api\/)?(?:album\/sublist|artist\/sublist|likelist|mv\/sublist|user\/(?:account|playlist|record)))$/.test(path)) return true;
  if (method === 'DELETE') return path === '/api/member-cookie';
  if (method === 'POST') return /^(?:\/download|\/song\/url\/v1|\/api\/(?:song\/quality-availability|download-directory(?:\/open)?|member-cookie(?:\/browser-login|\/preflight)?|qr-login\/(?:create|status|wait)|download-task(?:\/[a-zA-Z0-9_-]{1,128}\/(?:show|pause|resume|retry))?))$/.test(path);
  return false;
}

module.exports = { AUTH_HEADER, GATEWAY, createToken, requestStatus, isProtectedPath, readBackendPath };
