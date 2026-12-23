'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const { isPathWithin } = require('./linux-profile-guard.cjs');

const scratch = path.resolve('/tmp/aria-phase6-test');

test('accepts the isolated scratch root and descendants', () => {
  assert.equal(isPathWithin(scratch, scratch), true);
  assert.equal(isPathWithin(scratch, path.join(scratch, 'config', 'Aria')), true);
});

test('rejects sibling and ancestor profiles', () => {
  assert.equal(isPathWithin(scratch, '/tmp/aria-phase6-test-old/profile'), false);
  assert.equal(isPathWithin(scratch, '/tmp'), false);
});

test('rejects unrelated home and root profiles', () => {
  assert.equal(isPathWithin(scratch, '/home/test/.config/Aria'), false);
  assert.equal(isPathWithin(scratch, '/root/.config/Aria'), false);
});
