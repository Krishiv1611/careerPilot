import assert from 'node:assert/strict';
import test from 'node:test';

import { apiErrorMessage } from './api-errors.js';


test('uses a normal FastAPI string detail', () => {
  assert.equal(
    apiErrorMessage({ response: { data: { detail: 'Incorrect email or password' } } }),
    'Incorrect email or password',
  );
});


test('turns FastAPI validation details into readable text', () => {
  assert.equal(
    apiErrorMessage({
      response: {
        data: {
          detail: [{ msg: 'String should have at least 10 characters' }],
        },
      },
    }),
    'String should have at least 10 characters',
  );
});

test('explains that AI drafting is unavailable', () => {
  assert.equal(
    apiErrorMessage({ response: { status: 503, data: { detail: { code: 'ai_unavailable', reason: 'no_key' } } } }),
    'AI drafting is unavailable right now. Rule-based edits like "Move projects first" still work.',
  );
});

test('explains the AI daily limit', () => {
  assert.equal(
    apiErrorMessage({ response: { status: 503, data: { detail: { code: 'ai_unavailable', reason: 'quota' } } } }),
    "You've reached today's AI drafting limit. It resets at midnight UTC.",
  );
});

test('never returns an object for unknown structured details', () => {
  assert.equal(apiErrorMessage({ response: { data: { detail: { code: 'other' } } } }, 'Fallback'), 'Fallback');
});
