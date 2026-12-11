import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

const css = readFileSync(new URL('../index.css', import.meta.url), 'utf8');

function properties(selector) {
  const start = css.indexOf(`${selector} {`);
  assert.notEqual(start, -1, `Missing ${selector}`);
  const end = css.indexOf('}', start);
  return new Set([...css.slice(start, end).matchAll(/(--[\w-]+)\s*:/g)].map((match) => match[1]));
}

test('every light theme token resolves in the dark theme', () => {
  const light = properties(':root');
  const dark = properties('[data-theme="dark"]');
  assert.ok(light.has('--canvas'));
  assert.deepEqual(dark, light);
});

test('semantic defaults are authored as Tailwind tokens', () => {
  assert.match(css, /--color-\*:\s*initial/);
  assert.match(css, /--font-sans:\s*"Inter Variable"/);
  assert.match(css, /--text-caption:\s*0\.75rem/);
});
