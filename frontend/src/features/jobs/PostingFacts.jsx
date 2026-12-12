import { Badge, List, ListRow, Section, Tooltip } from '../../components/ui/index.js';
import { formatDate } from '../../lib/dates.js';

export function PostingFacts({ job }) {
  const checks = job.job_health?.checks ?? [];
  const signals = job.signals;
  const tracking = formatDate(signals?.tracking_since);
  const observations = signals?.mature ? [
    Number.isFinite(signals.days_open) && [
      `${job.closed_at ? 'Was open' : 'Open'} ${signals.days_open} ${signals.days_open === 1 ? 'day' : 'days'}`,
      'Elapsed time from the posting date or first sighting, whichever came first.',
    ],
    signals.repost_count_90d > 0 && [
      `Reposted ${signals.repost_count_90d} ${signals.repost_count_90d === 1 ? 'time' : 'times'} in 90 days`,
      'The same employer, role, and location reappeared after closing.',
    ],
    signals.redated && ['Date updated', 'The employer changed the timestamp while the description stayed the same.'],
    signals.company_close_rate_14d !== null && Number.isFinite(signals.company_close_rate_14d) && [
      `${new Intl.NumberFormat('en-IN', { style: 'percent', maximumFractionDigits: 1 }).format(signals.company_close_rate_14d)} closed in 14 days`,
      'Share of this employer’s tracked postings that closed in the last 14 days.',
    ],
  ].filter(Boolean) : tracking ? [[`Tracking since ${tracking}`, 'Freshness statistics appear after 14 days of board history.']] : [];
  return (
    <Section title="Posting facts">
      {observations.length > 0 && (
        <div className="flex flex-wrap gap-2">
          {observations.map(([label, explanation]) => (
            <Tooltip key={label} content={explanation}>
              <span tabIndex={0} className="rounded-sm"><Badge>{label}</Badge></span>
            </Tooltip>
          ))}
        </div>
      )}
      {checks.length ? (
        <List>
          {checks.map((check) => (
            <ListRow
              key={check.id}
              title={check.label}
              meta={check.evidence}
              trailing={check.status === 'flag' ? <Badge tone="warning">Clarify</Badge> : check.status === 'unknown' ? <Badge>Unknown</Badge> : null}
            />
          ))}
        </List>
      ) : observations.length === 0 && <p className="text-callout text-fg-secondary">No posting facts have been recorded.</p>}
    </Section>
  );
}
