import { Badge, List, ListRow, Section } from '../../components/ui/index.js';

export function PostingChecklist({ checks = [] }) {
  return (
    <Section title="Posting checklist">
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
      ) : <p className="text-callout text-fg-secondary">There are no checklist items for this posting.</p>}
    </Section>
  );
}
