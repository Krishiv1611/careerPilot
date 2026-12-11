import { cn } from '../../lib/utils.js';
import { CopyButton } from './CopyButton.jsx';

export function CodeBlock({ code, language, className }) {
  return (
    <div className={cn('min-w-0 rounded-lg border border-line bg-surface-sunken', className)}>
      <div className="flex items-center justify-between gap-3 px-4 pt-2">
        <span className="text-caption text-fg-tertiary">{language}</span>
        <CopyButton value={code} label="Copy code" variant="ghost" size="sm" />
      </div>
      <pre className="overflow-x-auto px-4 py-4 font-mono text-footnote text-fg"><code>{code}</code></pre>
    </div>
  );
}
