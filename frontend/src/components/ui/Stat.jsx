import { cn } from '../../lib/utils.js';
import { NumberTicker } from '../../motion/NumberTicker.jsx';

export function Stat({ label, value, footnote, format, className }) {
  return (
    <div className={cn('flex min-w-0 flex-col gap-1', className)}>
      <span className="text-footnote text-fg-secondary">{label}</span>
      <span className="text-title-2 tabular-nums text-fg">
        {typeof value === 'number' ? <NumberTicker value={value} format={format} /> : value}
      </span>
      {footnote && <span className="text-caption text-fg-tertiary">{footnote}</span>}
    </div>
  );
}
