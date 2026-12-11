import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { join, relative } from 'node:path';
import { fileURLToPath } from 'node:url';
import test from 'node:test';
import { MIGRATED, scanSource } from './design-guardrails.js';

const root = fileURLToPath(new URL('../../', import.meta.url));

test('flags raw palette colors, hex, emoji, banned icons, and motion namespace', () => {
  const snippet = '<div className="bg-emerald-500 text-[#123456]">\u{1F680}</div>\nimport { Sparkles } from "lucide-react";\n<motion.div/>';
  const ids = scanSource(snippet, 'fixture.jsx').map(({ rule }) => rule);
  for (const id of ['raw-palette', 'arbitrary-hex', 'emoji', 'banned-icon', 'motion-namespace']) {
    assert.ok(ids.includes(id), id);
  }
});

test('requires a focus-visible utility when removing outlines', () => {
  assert.deepEqual(scanSource('className="outline-none focus-visible:outline-2"', 'Field.jsx'), []);
  assert.ok(scanSource('className="outline-none"', 'Field.jsx').some(({ rule }) => rule === 'focus-outline'));
  assert.ok(scanSource('className="outline-none" title="focus-visible:outline-2"', 'Field.jsx').some(({ rule }) => rule === 'focus-outline'));
});

test('flags blocklisted rendered copy and invalid destinations', () => {
  const snippet = '<h1>Hero 2 Mission Deck</h1>\n<Link to="/unknown">Open</Link>';
  assert.deepEqual(scanSource(snippet, 'fixture.jsx'), [
    { rule: 'copy-blocklist', line: 1 },
    { rule: 'route', line: 2 },
  ]);
  assert.deepEqual(scanSource('<Link to="/jobs?view=saved">Saved jobs</Link>', 'fixture.jsx'), []);
  assert.deepEqual(scanSource('const path = "/applications/autopsy";', 'fixture.jsx'), []);
});

test('migrated folders follow the design rules', () => {
  const files = readdirSync(root, { withFileTypes: true, recursive: true });
  const violations = files.flatMap((entry) => {
    if (!entry.isFile() || !/\.(jsx?|css)$/.test(entry.name) || /\.test\./.test(entry.name)) return [];
    const absolute = join(entry.parentPath, entry.name);
    const filename = relative(root, absolute).replaceAll('\\', '/');
    if (!MIGRATED.some((prefix) => filename.startsWith(prefix))) return [];
    return scanSource(readFileSync(absolute, 'utf8'), filename).map(({ rule, line }) => `${filename}:${line} ${rule}`);
  });

  assert.deepEqual(violations, []);
});
