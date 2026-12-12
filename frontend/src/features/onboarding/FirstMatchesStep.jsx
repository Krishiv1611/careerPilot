import { useState } from 'react';
import { Link } from 'react-router-dom';
import { apiErrorMessage } from '../../app/api-errors.js';
import { Button, Card, InlineNotice, Skeleton } from '../../components/ui/index.js';
import { useResource } from '../../lib/useResource.js';
import { getCandidateProfile, getFeed, saveSearch } from '../../services/api.js';
import { JobFacts } from '../jobs/JobFacts.jsx';

function coverageLabel(coverage) {
  if (!coverage || !coverage.must_have_total) return null;
  return `${coverage.must_have_met} of ${coverage.must_have_total} must-haves shown in your evidence`;
}

function NoMatches() {
  const profile = useResource(getCandidateProfile);
  const [state, setState] = useState({ busy: false, saved: false, error: '' });
  const roles = profile.data?.target_roles ?? [];
  const location = profile.data?.preferred_locations?.[0] ?? null;
  const widen = roles[0] ? `/jobs?${new URLSearchParams({ role: roles[0] })}` : '/jobs';

  async function watch() {
    setState({ busy: true, saved: false, error: '' });
    try {
      await Promise.all(roles.map((role) => saveSearch(location ? { role, location } : { role })));
      setState({ busy: false, saved: true, error: '' });
    } catch (cause) {
      setState({ busy: false, saved: false, error: apiErrorMessage(cause, 'Could not save the alert.') });
    }
  }

  return (
    <div className="grid gap-4">
      <InlineNotice>
        No indexed postings match your targets yet. CareerPilot tracks real employer boards, so new roles appear as they are posted.
      </InlineNotice>
      <div className="flex flex-wrap gap-3">
        <Button asChild variant="secondary"><Link to={widen}>Widen search</Link></Button>
        <Button onClick={watch} loading={state.busy} disabled={!roles.length || state.saved}>Alert me about new roles</Button>
      </div>
      {state.saved && <p className="text-callout text-fg-secondary">We’ll notify you when matching roles are posted.</p>}
      {state.error && <InlineNotice tone="danger">{state.error}</InlineNotice>}
    </div>
  );
}

export function FirstMatchesStep({ onPick }) {
  const feed = useResource(getFeed);
  if (feed.loading) return <div role="status" aria-label="Loading matches" className="grid gap-3"><Skeleton /><Skeleton /></div>;
  if (feed.error) {
    return <InlineNotice tone="danger" action={<Button size="sm" variant="secondary" onClick={feed.reload}>Retry</Button>}>Could not load your matches.</InlineNotice>;
  }
  const items = (feed.data?.items ?? []).slice(0, 10);
  if (!items.length) return <NoMatches />;
  return (
    <ul className="grid gap-3" aria-label="Your first matches">
      {items.map(({ job, facts, eligibility, coverage }) => (
        <Card as="li" key={job.id} className="flex flex-wrap items-center justify-between gap-4">
          <div className="grid min-w-0 gap-1">
            <h3 className="text-body-lg font-medium">{job.title}</h3>
            <p className="text-callout text-fg-secondary">{[job.company, job.location].filter(Boolean).join(' · ')}</p>
            {coverageLabel(coverage) && <p className="text-footnote text-fg-secondary">{coverageLabel(coverage)}</p>}
            <JobFacts job={{ ...job, facts, eligibility }} />
          </div>
          <Button variant="secondary" aria-label={`Tailor for ${job.title}`} onClick={() => onPick(job)}>Tailor resume</Button>
        </Card>
      ))}
    </ul>
  );
}
