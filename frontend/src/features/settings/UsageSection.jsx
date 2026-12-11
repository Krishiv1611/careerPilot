import { Button, InlineNotice, List, ListRow, Section, Skeleton } from '../../components/ui/index.js';
import { useResource } from '../../lib/useResource.js';
import { getWorkspaceUsage } from '../../services/api.js';

const names = { gemini: 'AI drafting', search: 'Job search' };
const resetTime = new Intl.DateTimeFormat('en-IN', { hour: 'numeric', minute: '2-digit', month: 'short', day: 'numeric' });

export function UsageSection() {
  const usage = useResource(getWorkspaceUsage);
  return (
    <Section title="Usage">
      {usage.loading && <Skeleton />}
      {usage.error && <InlineNotice tone="danger" action={<Button size="sm" variant="secondary" onClick={usage.reload}>Retry</Button>}>Could not load workspace usage.</InlineNotice>}
      {usage.data && (
        <List>
          {Object.entries(usage.data).map(([key, entry]) => (
            <ListRow key={key} title={names[key] ?? key}
              meta={entry.resets_at && `Resets ${resetTime.format(new Date(entry.resets_at))}`}
              trailing={<span className="tabular-nums">{entry.used} / {entry.limit}</span>} />
          ))}
        </List>
      )}
    </Section>
  );
}
