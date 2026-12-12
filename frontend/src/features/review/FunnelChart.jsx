import { Section } from '../../components/ui/index.js';

const stages = [
  ['saved', 'Saved'], ['applied', 'Applied'], ['responses', 'Responses'], ['interviews', 'Interviews'],
  ['offers', 'Offers'], ['rejected', 'Rejected'], ['ghosted', 'Possibly ghosted'],
];

export function FunnelChart({ funnel }) {
  const maximum = Math.max(1, ...Object.values(funnel));
  return (
    <Section title="Application funnel">
      <dl className="grid gap-3">
        {stages.map(([key, label]) => (
          <div className="grid grid-cols-[minmax(0,9rem)_1fr_auto] items-center gap-3" key={key}>
            <dt className="text-callout">{label}</dt>
            <dd className="h-3 rounded-sm bg-surface-sunken" aria-hidden="true">
              <div style={{ width: ((funnel[key] ?? 0) / maximum * 100) + '%' }} className="h-full rounded-sm bg-ink" />
            </dd>
            <dd className="text-callout tabular-nums">{funnel[key] ?? 0}</dd>
          </div>
        ))}
      </dl>
    </Section>
  );
}
