import { cn } from '../../lib/utils.js';
import { NumberTicker } from '../../motion/NumberTicker.jsx';
import { PipelineCard } from './PipelineCard.jsx';

export function BoardColumn({ stage, applications, dimmed, onDrop, onDragOver, displayOnly, ...cardProps }) {
  return (
    <section
      aria-label={stage}
      className={cn('min-h-40 min-w-0 rounded-lg bg-surface-sunken p-3 transition-opacity', dimmed && 'opacity-45')}
      onDragOver={onDragOver}
      onDrop={onDrop}
    >
      <header className="flex items-center justify-between gap-2 px-1 pb-3">
        <h2 className="text-callout font-medium text-fg">{stage}</h2>
        <span className="text-caption tabular-nums text-fg-tertiary">
          {displayOnly ? applications.length : <NumberTicker value={applications.length} trigger="mount" />}
        </span>
      </header>
      {applications.length ? (
        <ul className="grid gap-2">
          {applications.map((application) => <PipelineCard key={application.id} application={application} displayOnly={displayOnly} {...cardProps} />)}
        </ul>
      ) : (
        <p className="px-1 py-2 text-footnote text-fg-tertiary">No applications</p>
      )}
    </section>
  );
}
