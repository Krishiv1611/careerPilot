import { useRef } from 'react';
import { List } from '../../components/ui/List.jsx';
import { JobRow } from './JobRow.jsx';

export function JobList({ jobs, savedIds, onOpen, onAction, busy }) {
  const buttons = useRef(new Map());

  function move(event) {
    if (!event.target.matches('[data-job-button]') || !['ArrowUp', 'ArrowDown'].includes(event.key)) return;
    event.preventDefault();
    const all = jobs.map(({ id }) => buttons.current.get(id));
    const index = all.indexOf(event.target);
    const next = index + (event.key === 'ArrowDown' ? 1 : -1);
    all[Math.min(Math.max(next, 0), all.length - 1)]?.focus();
  }

  return (
    <List aria-label="Job postings" onKeyDown={move}>
      {jobs.map((job) => (
        <JobRow
          key={job.id} job={job} saved={savedIds.has(job.id)} busy={busy.has(job.id)} onOpen={onOpen} onSave={onAction}
          buttonRef={(element) => {
            if (element) buttons.current.set(job.id, element);
            else buttons.current.delete(job.id);
          }}
        />
      ))}
    </List>
  );
}
