import { cn } from '../../lib/utils.js';

function words(value) {
  return value.match(/\S+\s*|\s+/g) ?? [];
}

function diffWords(before, after) {
  const original = words(before);
  const revised = words(after);
  let start = 0;
  let tail = 0;
  const maxShared = Math.min(original.length, revised.length);

  while (start < maxShared && original[start] === revised[start]) start += 1;
  while (tail < maxShared - start && original.at(-1 - tail) === revised.at(-1 - tail)) tail += 1;

  const oldWords = original.slice(start, original.length - tail);
  const newWords = revised.slice(start, revised.length - tail);
  const result = [{ kind: 'same', text: original.slice(0, start).join('') }];
  const add = (kind, text) => {
    const last = result.at(-1);
    if (last.kind === kind) last.text += text;
    else result.push({ kind, text });
  };

  // Compare individual words in edited passages and bound work for full document replacement.
  if (oldWords.length * newWords.length <= 250_000) {
    const shared = Array.from({ length: oldWords.length + 1 }, () => new Uint16Array(newWords.length + 1));
    for (let i = oldWords.length - 1; i >= 0; i -= 1) {
      for (let j = newWords.length - 1; j >= 0; j -= 1) {
        shared[i][j] = oldWords[i] === newWords[j]
          ? shared[i + 1][j + 1] + 1
          : Math.max(shared[i + 1][j], shared[i][j + 1]);
      }
    }
    let i = 0;
    let j = 0;
    while (i < oldWords.length || j < newWords.length) {
      if (i < oldWords.length && j < newWords.length && oldWords[i] === newWords[j]) {
        add('same', oldWords[i++]);
        j += 1;
      } else if (i < oldWords.length && (j === newWords.length || shared[i + 1][j] >= shared[i][j + 1])) {
        add('removed', oldWords[i++]);
      } else {
        add('added', newWords[j++]);
      }
    }
  } else {
    add('removed', oldWords.join(''));
    add('added', newWords.join(''));
  }
  if (tail) add('same', revised.slice(-tail).join(''));
  return result;
}

export function DiffView({ before = '', after = '', className }) {
  return (
    <div className={cn('whitespace-pre-wrap break-words font-mono text-footnote text-fg', className)}>
      {diffWords(before, after).map(({ kind, text }, index) => {
        if (kind === 'removed') return <del className="rounded-xs bg-danger-bg text-danger" key={index}>{text}</del>;
        if (kind === 'added') return <ins className="rounded-xs bg-success-bg text-success no-underline" key={index}>{text}</ins>;
        return <span key={index}>{text}</span>;
      })}
    </div>
  );
}
