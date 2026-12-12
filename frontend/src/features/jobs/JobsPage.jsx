import { useEffect, useRef, useState } from 'react';
import { ListFilter, Search } from 'lucide-react';
import { useSearchParams } from 'react-router-dom';
import { apiErrorMessage } from '../../app/api-errors.js';
import { Button, DropdownMenu, EmptyState, InlineNotice, LayoutTabs, PageHeader, Section, Skeleton, toast } from '../../components/ui/index.js';
import { useResource } from '../../lib/useResource.js';
import { getFeed } from '../../services/api.js';
import { AddJobDialog } from './AddJobDialog.jsx';
import { JobList } from './JobList.jsx';
import { JobSheet } from './JobSheet.jsx';
import { SearchBar } from './SearchBar.jsx';
import { filterJobsByChecklist } from './job-workspace.js';
import { useJobs } from './useJobs.js';

export function JobsPage() {
  const workspace = useJobs();
  const [query, setQuery] = useSearchParams();
  const linkedRole = query.get('role') ?? '';
  const linkedLocation = query.get('location') ?? '';
  const linkedType = query.get('employment_type') ?? '';
  const linkedDays = Number(query.get('posted_within_days'));
  const feed = useResource(getFeed);
  const [tab, setTab] = useState(query.get('view') === 'saved' ? 'saved' : 'results');
  const [filter, setFilter] = useState('all');
  const [selected, setSelected] = useState(null);
  const [adding, setAdding] = useState(() => query.get('add') === '1');
  const [busy, setBusy] = useState(new Set());
  const work = useRef(new Set());
  const searchWorkspace = workspace.search;
  useEffect(() => {
    if (!linkedRole) return;
    setTab('results');
    searchWorkspace({
      query: linkedRole, location: linkedLocation || null, employment_type: linkedType || null,
      ...(linkedDays > 0 && { posted_within_days: linkedDays }),
    });
  }, [linkedDays, linkedLocation, linkedRole, linkedType, searchWorkspace]);
  const freshJobs = (feed.data?.items ?? []).map(({ job, facts, eligibility }) => ({ ...job, facts, eligibility }));
  const showFeed = tab === 'results' && !workspace.loadedSearch;
  const freshIds = new Set(showFeed ? freshJobs.map(({ id }) => id) : []);
  const results = workspace.results.filter(({ id }) => !freshIds.has(id));
  const jobs = filterJobsByChecklist(tab === 'saved' ? workspace.saved : results, filter);
  const savedIds = new Set(workspace.saved.map(({ id }) => id));
  const selectedId = selected ?? query.get('job');
  const selectedJob = [...freshJobs, ...workspace.results, ...workspace.saved].find(({ id }) => id === selectedId);
  const sequence = freshIds.has(selectedId) ? freshJobs : jobs;
  const position = sequence.findIndex(({ id }) => id === selectedId);

  function search(query) {
    setTab('results');
    workspace.search(query);
  }

  function closeSheet() {
    setSelected(null);
    if (query.has('job')) setQuery((current) => { current.delete('job'); return current; }, { replace: true });
  }

  async function update(job, action) {
    if (work.current.has(job.id)) return;
    work.current.add(job.id);
    setBusy(new Set(work.current));
    try {
      await workspace.update(job, action);
      if (action === 'dismiss') {
        setSelected((current) => current === job.id ? null : current);
        if (freshIds.has(job.id)) feed.reload();
      }
    } catch (cause) {
      toast.error(apiErrorMessage(cause, 'Could not update this posting.'));
    } finally {
      work.current.delete(job.id);
      setBusy(new Set(work.current));
    }
  }

  async function add(payload) {
    await workspace.add(payload);
    setTab('saved');
    setFilter('all');
    toast.success('Job saved.');
  }

  return (
    <div className="grid min-w-0 gap-6">
      <PageHeader title="Find jobs" actions={<Button variant="secondary" onClick={() => setAdding(true)}>Add a job</Button>} />
      <SearchBar key={`${linkedRole}|${linkedLocation}|${linkedType}`} searching={workspace.searching} onSearch={search}
        initialRole={linkedRole} initialLocation={linkedLocation} initialType={linkedType} />
      {workspace.error && <InlineNotice tone="danger" action={<Button variant="secondary" size="sm" onClick={workspace.retry}>Reload workspace</Button>}>{workspace.error}</InlineNotice>}
      {workspace.unavailable && <InlineNotice>Some sources were unavailable. Results from the remaining sources are shown below.</InlineNotice>}
      {showFeed && feed.error && <InlineNotice tone="danger" action={<Button variant="secondary" size="sm" onClick={feed.reload}>Retry feed</Button>}>Could not load fresh postings.</InlineNotice>}
      {showFeed && freshJobs.length > 0 && (
        <Section title="Fresh for you">
          <JobList jobs={freshJobs} savedIds={savedIds} busy={busy} onAction={update} onOpen={(job) => setSelected(job.id)} />
        </Section>
      )}
      <LayoutTabs
        aria-label="Job views"
        items={[
          { value: 'results', label: 'Results', count: results.length },
          { value: 'saved', label: 'Saved', count: workspace.saved.length },
        ]}
        value={tab}
        onValueChange={setTab}
        actions={(
          <DropdownMenu
            trigger={<Button variant="ghost" size="sm" leadingIcon={ListFilter}>{filter === 'all' ? 'Filter' : 'Needs clarification'}</Button>}
            items={[
              { label: 'All postings', onSelect: () => setFilter('all') },
              { label: 'Has details to clarify', onSelect: () => setFilter('caution') },
            ]}
          />
        )}
      >
        <div className="pt-4">
          {workspace.loading ? <div role="status" aria-label="Loading jobs"><Skeleton /></div>
            : jobs.length > 0 ? (
              <JobList jobs={jobs} savedIds={savedIds} busy={busy} onAction={update} onOpen={(job) => setSelected(job.id)} />
            ) : !workspace.error && (
              <EmptyState
                icon={Search}
                title={filter !== 'all' ? 'No postings in this filter' : tab === 'saved' ? 'No saved jobs' : workspace.loadedSearch ? 'No matching jobs' : 'Find a role'}
                description={tab === 'saved' ? 'Save a posting to compare or return to it later.' : 'Search by a specific role and add a location if it matters.'}
              />
            )}
        </div>
      </LayoutTabs>
      {selectedJob && (
        <JobSheet
          key={selectedJob.id} job={selectedJob} saved={savedIds.has(selectedJob.id)} busy={busy.has(selectedJob.id)}
          update={update} onClose={closeSheet}
          onPrevious={position > 0 ? () => setSelected(sequence[position - 1].id) : undefined}
          onNext={position >= 0 && position + 1 < sequence.length ? () => setSelected(sequence[position + 1].id) : undefined}
        />
      )}
      {adding && <AddJobDialog onAdd={add} onClose={() => setAdding(false)} />}
    </div>
  );
}
