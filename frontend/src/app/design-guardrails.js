const destinations = new Set([
  '/', '/login', '/signup', '/forgot-password', '/reset-password', '/verify-email',
  '/dashboard', '/jobs', '/applications', '/profile', '/profile/tailor', '/growth', '/settings',
]);

export const MIGRATED = ['src/components/ui/', 'src/components/shell/', 'src/motion/', 'src/features/'];

export const RULES = [
  { id: 'raw-palette', pattern: /\b(?:bg|text|border|ring|fill|stroke|from|via|to|divide)-(?:slate|gray|zinc|neutral|stone|emerald|amber|rose|red|green|blue|sky|cyan|indigo|violet|purple|teal|orange|yellow|pink|lime|fuchsia)-\d{2,3}\b/g, message: 'Use a semantic color token.' },
  { id: 'arbitrary-hex', pattern: /\[#[0-9a-f]{3,8}\]/gi, message: 'Use a semantic color token.' },
  { id: 'arbitrary-spacing', pattern: /\b(?:(?:m|p)[trblxyse]?|gap(?:-[xy])?|space-[xy])-\[-?\d+(?:\.\d+)?px\]/g, message: 'Use the shared spacing scale.' },
  { id: 'small-text', pattern: /\btext-\[1[01]px\]/g, message: 'Caption is the smallest text style.' },
  { id: 'uppercase', pattern: /\buppercase\b/g, message: 'Use sentence case.' },
  { id: 'font-weight', pattern: /\bfont-(?:bold|extrabold|black)\b/g, message: 'Use a weight from 400 to 600.' },
  { id: 'focus-outline', pattern: /(["'\x60])[^"'\x60\r\n]*\boutline-none\b[^"'\x60\r\n]*\1/g, message: 'Provide a visible keyboard focus indicator.' },
  { id: 'effects', pattern: /\b(?:backdrop-blur|bg-gradient|animate-pulse)\b/g, message: 'Use a solid surface or a static loading state.' },
  { id: 'emoji', pattern: /\p{Extended_Pictographic}/gu, message: 'Use a text label or an allowed icon.' },
  { id: 'banned-icon', pattern: /\bimport\s*\{[^}]*\b(?:Sparkles|Zap|Wand\w*|Bot|Brain|Rocket)\b[^}]*\}\s*from\s*['"]lucide-react['"]/g, message: 'Use a functional icon from the design system.' },
  { id: 'motion-namespace', pattern: /\bmotion\.[A-Za-z]+\b/g, message: 'Use m.* inside the shared motion provider.' },
  { id: 'route', pattern: /\bto\s*=\s*(["'])(\/[^"']*)\1/g, message: 'Link to a known application route.' },
  { id: 'copy-blocklist', pattern: /\b(?:mission|telemetry|studio os|hero \d|truth-guarded|high-conversion|1-click|harvard ats|unshakeable|autopsy|interrogat\w*|x-ray|ai-powered)\b/gi, message: 'Use plain, factual product copy.' },
  { id: 'mojibake', pattern: /[a-z]\?[a-z]/gi, message: 'Check the text encoding.' },
];

function renderedText(text) {
  const segments = [];
  for (const match of text.matchAll(/>([^<>{}]+)</g)) {
    segments.push({ text: match[1], index: match.index + 1 });
  }
  for (const match of text.matchAll(/(["'\x60])((?:\\.|(?!\1)[^\\\r\n])*)\1/g)) {
    const value = match[2];
    if (!value.startsWith('/') && !/^https?:/.test(value)) {
      segments.push({ text: value, index: match.index + 1 });
    }
  }
  return segments;
}

export function scanSource(text, filename) {
  if (filename.endsWith('/design-guardrails.js')) return [];
  const rendered = renderedText(text);
  const violations = [];
  for (const { id, pattern } of RULES) {
    if (id === 'uppercase' && /(?:^|\/)Kbd\.jsx$/.test(filename)) continue;
    const segments = id === 'copy-blocklist' || id === 'mojibake' ? rendered : [{ text, index: 0 }];
    for (const segment of segments) {
      for (const match of segment.text.matchAll(pattern)) {
        if (id === 'focus-outline' && match[0].includes('focus-visible:')) continue;
        if (id === 'route' && destinations.has(match[2].split(/[?#]/, 1)[0])) continue;
        const line = text.slice(0, segment.index + match.index).split('\n').length;
        if (!violations.some((violation) => violation.rule === id && violation.line === line)) {
          violations.push({ rule: id, line });
        }
      }
    }
  }
  return violations.sort((first, second) => first.line - second.line);
}
