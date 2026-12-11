import test from 'node:test';
import assert from 'node:assert/strict';
import { buildLoginRedirect, safeNextPath, shouldRedirectOn401 } from './auth-redirect.js';

test('builds a login redirect that returns to the current page', () => {
  assert.equal(buildLoginRedirect('/applications', '?id=3'), '/login?next=%2Fapplications%3Fid%3D3');
});

test('does not loop back to auth pages', () => {
  assert.equal(buildLoginRedirect('/login', ''), '/login');
  assert.equal(buildLoginRedirect('/signup', '?x=1'), '/login');
});

test('only same-origin relative paths are honoured as next', () => {
  assert.equal(safeNextPath('?next=%2Fjobs%3Fq%3Dpython'), '/jobs?q=python');
  assert.equal(safeNextPath('?next=https%3A%2F%2Fevil.example'), '/dashboard');
  assert.equal(safeNextPath('?next=%2F%2Fevil.example'), '/dashboard');
  assert.equal(safeNextPath('?next=%2F%5Cevil.example'), '/dashboard');
  assert.equal(safeNextPath(''), '/dashboard');
});

test('401s redirect except for bootstrap and credential calls or when already on login', () => {
  assert.equal(shouldRedirectOn401('/applications/all', '/applications'), true);
  assert.equal(shouldRedirectOn401('/auth/me', '/dashboard'), false);
  assert.equal(shouldRedirectOn401('/auth/login', '/login'), false);
  assert.equal(shouldRedirectOn401('/jobs/all', '/login'), false);
  assert.equal(shouldRedirectOn401('/auth/password/reset', '/reset-password'), false);
});

test('expired sessions redirect for protected Settings actions', () => {
  assert.equal(shouldRedirectOn401('/auth/me/usage', '/settings', 'get'), true);
  assert.equal(shouldRedirectOn401('/auth/me/export', '/settings', 'get'), true);
  assert.equal(shouldRedirectOn401('/auth/me', '/settings', 'delete'), true);
});
