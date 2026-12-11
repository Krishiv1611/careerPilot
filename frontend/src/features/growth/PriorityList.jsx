import { Badge, Button, List, ListRow } from '../../components/ui/index.js';

export function PriorityList({ priorities, total, onOpen }) {
  return (
    <List>
      {priorities.map((priority, index) => (
        <ListRow
          key={priority.id}
          leading={<span className="text-footnote tabular-nums">{index + 1}</span>}
          title={priority.skill}
          meta={total >= priority.job_count ? `Seen in ${priority.job_count} of ${total} roles` : `Seen in ${priority.job_count} roles`}
          trailing={(
            <span className="flex flex-wrap items-center justify-end gap-2">
              {priority.status === 'completed' ? <Badge tone="success">Completed</Badge> : (
                <>
                  {priority.blueprint_available && <Button size="sm" variant="ghost" onClick={() => onOpen(priority)}>View blueprint</Button>}
                  <Button size="sm" variant="secondary" onClick={() => onOpen(priority, false)}>Record evidence</Button>
                </>
              )}
            </span>
          )}
        />
      ))}
    </List>
  );
}
