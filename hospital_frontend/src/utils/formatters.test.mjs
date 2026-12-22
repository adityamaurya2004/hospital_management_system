import assert from 'node:assert/strict';
import test from 'node:test';
import { getLocalTodayIso } from './formatters.js';

test('getLocalTodayIso dynamically formats current local date (19 -> 20 -> 21)', () => {
  assert.equal(getLocalTodayIso(new Date(2026, 11, 19, 23, 59, 0)), '2026-12-19');
  assert.equal(getLocalTodayIso(new Date(2026, 11, 20, 0, 5, 0)), '2026-12-20');
  assert.equal(getLocalTodayIso(new Date(2026, 11, 21, 14, 0, 0)), '2026-12-21');
});
