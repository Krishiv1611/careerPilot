import { useState } from 'react';
import { ArrowDown, ArrowUp, ArrowUpRight, Bookmark, BookmarkCheck, Ellipsis } from 'lucide-react';
import { Link } from 'react-router-dom';
import { apiErrorMessage } from '../../app/api-errors.js';
import { Button, DropdownMenu, IconButton, InlineNotice, Section, Sheet, toast } from '../../components/ui/index.js';
import { createApplication } from '../../services/api.js';
import { FitPanel } from './FitPanel.jsx';
import { PostingChecklist } from './PostingChecklist.jsx';
import { JobFacts } from './JobFacts.jsx';

export function JobSheet({ job, saved, busy, update, onClose, onPrevious, onNext }) {
  const [tracking, setTracking] = useState(false);
  const [tracked, setTracked] = useState(false);
  const [error, setError] = useState('');

  async function track() {
    setTracking(true);
    setError('');
    try {
      await createApplication(job.id);
      setTracked(true);
      toast.success('Added to applications.');
    } catch (cause) {
      setError(apiErrorMessage(cause, 'Could not add this role to applications.'));
    } finally {
      setTracking(false);
    }
  }

  function shortcut(event) {
    if (event.altKey || event.ctrlKey || event.metaKey || event.target.closest('input, select, textarea, [contenteditable="true"]')) return;
    if (event.key === 'k') onPrevious?.();
    if (event.key === 'j') onNext?.();
  }

  return (
    <Sheet open size="lg" title={job.title} description={[job.company, job.location].filter(Boolean).join(' · ')} onOpenChange={(open) => { if (!open) onClose(); }}>
      <div className="grid gap-8" onKeyDown={shortcut}>
        <JobFacts job={job} />
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap gap-2">
            <IconButton label={saved ? 'Unsave job' : 'Save job'} icon={saved ? BookmarkCheck : Bookmark} disabled={busy} variant="secondary" onClick={() => update(job, saved ? 'unsave' : 'save')} />
            {job.url && (
              <Button asChild variant="secondary" trailingIcon={ArrowUpRight}><a href={job.url} target="_blank" rel="noreferrer">Open listing</a></Button>
            )}
            <DropdownMenu
              trigger={<IconButton label="More job actions" icon={Ellipsis} variant="secondary" />}
              items={[{ label: 'Dismiss posting', disabled: busy, onSelect: () => update(job, 'dismiss') }]}
            />
          </div>
          <div className="flex gap-1">
            <IconButton label="Previous job" icon={ArrowUp} disabled={!onPrevious} onClick={onPrevious} />
            <IconButton label="Next job" icon={ArrowDown} disabled={!onNext} onClick={onNext} />
          </div>
        </div>
        {error && <InlineNotice tone="danger">{error}</InlineNotice>}
        <div className="flex flex-wrap gap-2">
          {tracked ? <Button asChild><Link to="/applications">Open applications</Link></Button> : <Button onClick={track} loading={tracking}>Add to applications</Button>}
          <Button asChild variant="secondary"><Link to={`/profile/tailor?job=${encodeURIComponent(job.id)}`}>Tailor resume</Link></Button>
        </div>
        <FitPanel job={job} />
        <PostingChecklist checks={job.job_health?.checks} />
        <Section title="Description">
          {job.description ? <p className="max-w-prose whitespace-pre-wrap break-words text-body-lg text-fg">{job.description}</p>
            : <p className="text-callout text-fg-secondary">This result has no saved description.</p>}
        </Section>
      </div>
    </Sheet>
  );
}
