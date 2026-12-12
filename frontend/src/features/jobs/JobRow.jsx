import { Bookmark, BookmarkCheck } from 'lucide-react';
import { Badge, IconButton } from '../../components/ui/index.js';
import { relativeDate } from '../../lib/dates.js';
import { JobFacts } from './JobFacts.jsx';

function jobSource(job) {
  if (job.verification_status === 'verified_ats') return 'Employer site';
  if (job.verification_status === 'user_entered' || job.source === 'manual') return 'Added by you';
  return 'Search result';
}

export function JobRow({ job, saved, onOpen, onSave, busy, buttonRef }) {
  const shownDate = relativeDate(job.posted_date ?? job.posted_at);
  const details = [job.company, job.location, job.employment_type, job.experience_level].filter(Boolean);
  const flags = job.job_health?.checks?.filter(({ status }) => status === 'flag').length ?? 0;

  return (
    <li className="grid min-w-0 grid-cols-[minmax(0,1fr)_auto] items-center gap-2 px-3 py-2 md:px-4">
      <button
        type="button"
        data-job-button="true"
        ref={buttonRef}
        onClick={() => onOpen(job)}
        aria-label={job.title}
        className="flex min-h-row min-w-0 flex-wrap items-center justify-between gap-2 rounded-md px-2 py-1 text-left hover:bg-surface-sunken"
      >
        <span className="grid min-w-0 gap-1">
          <span className="text-callout font-medium text-fg">{job.title}</span>
          <span className="break-words text-footnote text-fg-tertiary">{details.join(' · ')}</span>
          {shownDate && <span className="text-caption text-fg-tertiary">Posted {shownDate}</span>}
          <JobFacts job={job} />
        </span>
        <span className="flex flex-wrap items-center gap-2 text-footnote text-fg-tertiary">
          {jobSource(job)}
          {flags > 0 && <Badge tone="warning">{flags} {flags === 1 ? 'detail' : 'details'} to clarify</Badge>}
        </span>
      </button>
      <IconButton
        label={saved ? `Unsave ${job.title}` : `Save ${job.title}`}
        icon={saved ? BookmarkCheck : Bookmark}
        disabled={busy}
        onClick={() => onSave(job, saved ? 'unsave' : 'save')}
      />
    </li>
  );
}
