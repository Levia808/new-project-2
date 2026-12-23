const assert = require('node:assert/strict');
const test = require('node:test');
const { createToken, requestStatus, isProtectedPath, readBackendPath, AUTH_HEADER } = require('../src/electron/localApiTrust');

const host = 'localhost:27232';
const origin = `http://${host}`;
const token = createToken();
function authorize(method, headers) {
  return requestStatus({ method, headers }, token, { host, origin });
}
const valid = { host, [AUTH_HEADER]: token };

test('gateway admits the current application and rejects missing, obsolete or cross-origin trust', () => {
  assert.equal(authorize('GET', valid), 0);
  assert.equal(authorize('POST', { ...valid, origin }), 0);
  assert.equal(authorize('GET', { host }), 403);
  assert.equal(authorize('GET', { ...valid, [AUTH_HEADER]: createToken() }), 403);
  assert.equal(authorize('GET', { ...valid, [AUTH_HEADER]: [token, token] }), 403);
  assert.equal(authorize('GET', { ...valid, origin: 'https://example.test' }), 403);
  assert.equal(authorize('GET', { ...valid, 'sec-fetch-site': 'cross-site' }), 403);
  assert.equal(authorize('POST', { ...valid, host: 'example.test' }), 400);
  assert.equal(authorize('CONNECT', valid), 405);
  assert.equal(authorize('POST', { ...valid, 'content-length': '1048577' }), 413);
});

test('backend proxy accepts named read/write operations only, with exact method and segment syntax', () => {
  assert.equal(isProtectedPath('/API/song/detail'), true);
  assert.equal(isProtectedPath('/index.html'), false);
  assert.equal(readBackendPath('GET', '/api/user/account'), true);
  assert.equal(readBackendPath('GET', '/api/qr-login/image'), true);
  assert.equal(readBackendPath('DELETE', '/api/member-cookie'), true);
  assert.equal(readBackendPath('POST', '/api/download-task/known_job-2/pause'), true);
  assert.equal(readBackendPath('GET', '/api/download-task/known_job-2/pause'), false);
  assert.equal(readBackendPath('POST', '/api/download-task/%2F/pause'), false);
  assert.equal(readBackendPath('GET', '/api/runtime/version'), false);
  assert.equal(readBackendPath('GET', '//example.test/health'), false);
});
