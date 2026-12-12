import { useCallback, useEffect, useRef } from 'react';
import { Button, InlineNotice, Section } from '../../components/ui/index.js';
import { formatDate } from '../../lib/dates.js';
import { useResource } from '../../lib/useResource.js';
import { getApplicationEvents } from '../../services/api.js';

const labels = {
  resume_linked: 'Linked an approved resume',
  pack_built: 'Saved application pack',
  pack_frozen: 'Recorded the sent pack',
  follow_up_set: 'Updated follow-up date',
  follow_up_done: 'Completed follow-up',
  note: 'Updated notes',
  interview_round: 'Recorded an interview round',
};

export function Timeline({ applicationId, eventCount = 0 }) {
  const load = useCallback(() => getApplicationEvents(applicationId), [applicationId]);
  const { data, loading, error, reload } = useResource(load);
  const previousCount = useRef(eventCount);
  useEffect(() => {
    if (previousCount.current !== eventCount) reload();
    previousCount.current = eventCount;
  }, [eventCount, reload]);
  const events = data?.items ?? [];
  return (
    <Section title="History">
      {loading && <p role="status" className="text-callout text-fg-secondary">Loading history…</p>}
      {error && <InlineNotice tone="danger" action={<Button size="sm" variant="secondary" onClick={reload}>Retry</Button>}>Could not load application history.</InlineNotice>}
      {events.length > 0 && (
        <ol className="ml-2 grid gap-4 border-l border-line pl-4">
          {[...events].reverse().map((entry) => (
            <li className="relative text-callout text-fg" key={entry.id}>
              <span aria-hidden="true" className="absolute top-2 -left-5 size-1.5 rounded-full bg-ink" />
              <p>{labels[entry.kind] ?? entry.to_status}</p>
              <time dateTime={entry.occurred_at} className="text-footnote text-fg-tertiary">{formatDate(entry.occurred_at)}</time>
            </li>
          ))}
        </ol>
      )}
      {data && events.length === 0 && <p className="text-callout text-fg-secondary">There are no recorded changes yet.</p>}
    </Section>
  );
}
