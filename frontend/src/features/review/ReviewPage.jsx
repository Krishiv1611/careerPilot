import { useCallback } from 'react';
import { useSearchParams } from 'react-router-dom';
import { Button, DataTable, Field, InlineNotice, Input, PageHeader, Section, Skeleton } from '../../components/ui/index.js';
import { formatDate } from '../../lib/dates.js';
import { useResource } from '../../lib/useResource.js';
import { getWeeklyReview } from '../../services/api.js';
import { FunnelChart } from './FunnelChart.jsx';

const percent = new Intl.NumberFormat('en-IN', { style: 'percent', maximumFractionDigits: 1 });

function Attribution({ title, rows, name }) {
  if (!rows.length) return null;
  const columns = [
    { key: 'name', label: name, render: (row) => row.label ?? row.source },
    { key: 'applied', label: 'Applied' },
    { key: 'responses', label: 'Responses' },
    { key: 'rate', label: 'Response rate', render: (row) => row.rate === null ? 'Not enough data yet (n=' + row.applied + ')' :
      percent.format(row.rate) + ' (' + row.ci.map((value) => percent.format(value)).join('–') + ')' },
  ];
  return (
    <Section title={title}>
      <DataTable columns={columns} rows={rows} caption={title} rowKey={(row) => row.version_id ?? row.source ?? 'unlinked'} />
    </Section>
  );
}

export function ReviewPage() {
  const [query, setQuery] = useSearchParams();
  const week = query.get('week');
  const load = useCallback(() => getWeeklyReview(week), [week]);
  const { data, error, loading, reload } = useResource(load);
  return (
    <div className="mx-auto grid max-w-reading gap-10">
      <PageHeader title="Weekly review" description={data?.week ? 'Week of ' + formatDate(data.week) : undefined}
        actions={<Field label="Choose a week"><Input type="date" value={week ?? data?.week ?? ''}
          onChange={(event) => setQuery(event.target.value ? { week: event.target.value } : {})} /></Field>} />
      {loading && <Skeleton />}
      {error && <InlineNotice tone="danger" action={<Button size="sm" variant="secondary" onClick={reload}>Retry</Button>}>Could not load the weekly review.</InlineNotice>}
      {data && (
        <>
          <FunnelChart funnel={data.funnel} />
          <Attribution title="By resume version" rows={data.by_resume_version} name="Version" />
          <Attribution title="By posting source" rows={data.by_source} name="Source" />
          {data.top_gaps.length > 0 && (
            <Section title="Most common missing requirements">
              <ul className="grid gap-2">
                {data.top_gaps.map(({ skill, share_of_matched_roles: share }) => (
                  <li className="flex flex-wrap justify-between gap-2 text-callout" key={skill}>
                    <span>{skill}</span><span className="text-fg-secondary">{percent.format(share)} of matched roles</span>
                  </li>
                ))}
              </ul>
            </Section>
          )}
          {data.next_week.length > 0 && (
            <Section title="Next week">
              <ul className="list-disc space-y-2 pl-5 text-callout">
                {data.next_week.map((action) => <li key={action}>{action}</li>)}
              </ul>
            </Section>
          )}
        </>
      )}
    </div>
  );
}
