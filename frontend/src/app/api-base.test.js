import test from 'node:test';
import assert from 'node:assert/strict';
import { resolveApiBase } from './api-base.js';

test('defaults to same-origin /api', () => {
  assert.equal(resolveApiBase({}), '/api');
});

test('honours an explicit backend url', () => {
  assert.equal(resolveApiBase({ VITE_BACKEND_URL: 'http://127.0.0.1:8000' }), 'http://127.0.0.1:8000');
});

test('blank backend url falls back to /api', () => {
  assert.equal(resolveApiBase({ VITE_BACKEND_URL: '   ' }), '/api');
});

test('trailing slash is removed', () => {
  assert.equal(resolveApiBase({ VITE_BACKEND_URL: 'https://api.example.com/' }), 'https://api.example.com');
});
