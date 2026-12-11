import assert from 'node:assert/strict';
import test from 'node:test';
import { getThemePreference, setThemePreference } from './theme.js';

test('persists the requested theme and defaults to the system', () => {
  const data = new Map();
  const storage = { getItem: (key) => data.get(key), setItem: (key, value) => data.set(key, value) };
  assert.equal(getThemePreference(storage), 'system');
  setThemePreference('dark', storage);
  assert.equal(data.get('cp-theme'), 'dark');
  assert.equal(getThemePreference(storage), 'dark');
  setThemePreference('invalid', storage);
  assert.equal(getThemePreference(storage), 'dark');
});
