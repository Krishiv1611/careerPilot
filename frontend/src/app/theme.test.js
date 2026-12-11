import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { extname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import test from 'node:test';


const sourceRoot = fileURLToPath(new URL('../', import.meta.url));


const readSourceFiles = (directory) => readdirSync(directory, { withFileTypes: true }).flatMap((entry) => {
  const path = join(directory, entry.name);

  if (entry.isDirectory()) return readSourceFiles(path);
  if (!['.css', '.js', '.jsx'].includes(extname(entry.name))) return [];
  if (entry.name.endsWith('.test.js')) return [];

  return [{ path, content: readFileSync(path, 'utf8') }];
});


test('workspace defines semantic colors and reduced-motion behavior', () => {
  const css = readFileSync(new URL('../index.css', import.meta.url), 'utf8');
  for (const token of ['canvas', 'foreground', 'card', 'muted-foreground', 'primary', 'border', 'ring']) {
    assert.match(css, new RegExp('--color-' + token + ':'));
  }
  assert.match(css, /:focus-visible/);
  assert.match(css, /prefers-reduced-motion/);
  assert.match(css, /workspace-mobile-nav/);
});

test('workspace no longer displays fabricated engine status', () => {
  const matches = readSourceFiles(sourceRoot)
    .filter(({ content }) => /telemetry active|studio engine online|studio engine synced/i.test(content));
  assert.deepEqual(matches.map(({ path }) => path), []);
});

test('frontend copy contains no common mojibake characters', () => {
  const violations = readSourceFiles(sourceRoot)
    .filter((file) => /[\u00c2\u00c3\u00e2]/u.test(file.content))
    .map((file) => file.path);

  assert.deepEqual(violations, []);
});


test('marketing copy does not call unverified provider candidates verified', () => {
  const marketingFiles = ['features/landing/LandingPage.jsx', 'features/auth/LoginPage.jsx', 'features/profile/ProfilePage.jsx'];
  const violations = marketingFiles.filter((name) => {
    const content = readFileSync(join(sourceRoot, name), 'utf8');
    return /verified roles|verified page|verified resume skills/i.test(content);
  });

  assert.deepEqual(violations, []);
});

test('application pack copy describes the template without marketing claims', () => {
  const content = readFileSync(join(sourceRoot, 'features', 'applications', 'PackDialog.jsx'), 'utf8');
  assert.doesNotMatch(content, /truth.guarded|3.paragraph|verified technical skills|high.conversion/i);
  assert.match(content, /cover letter template/i);
});
