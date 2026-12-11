import { Section } from '../../components/ui/Section.jsx';
import { formatDate } from '../../lib/dates.js';

export function Timeline({ events = [] }) {
  return (
    <Section title="History">
      {events.length ? (
        <ol className="ml-2 grid gap-4 border-l border-line pl-4">
          {[...events].reverse().map((entry, index) => (
            <li className="relative text-callout text-fg" key={entry.id ?? `${entry.created_at}-${index}`}>
              <span aria-hidden="true" className="absolute top-2 -left-5 size-1.5 rounded-full bg-ink" />
              <p>{entry.event === 'resume_linked' ? 'Linked an approved resume' : entry.status}</p>
              {entry.created_at && <time dateTime={entry.created_at} className="text-footnote text-fg-tertiary">{formatDate(entry.created_at)}</time>}
            </li>
          ))}
        </ol>
      ) : <p className="text-footnote text-fg-tertiary">There are no recorded changes yet.</p>}
    </Section>
  );
}
